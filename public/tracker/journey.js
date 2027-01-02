"use strict";
// Only use reported distances or reached halts. Elapsed time is not a position.
function journeyProgress(trip, stops) {
  if (stops.length < 2 || !["running", "completed"].includes(trip.status))
    return null;
  const last = stops.length - 1;
  const reached =
    trip.status === "completed"
      ? last
      : stops.findLastIndex(
          (s) => s.status === "departed" || s.status === "at-station",
        );
  const origin = stops[0].distance;
  const end = stops[last].distance;
  const measured =
    stops.every(
      (s, i) =>
        Number.isFinite(s.distance) &&
        (i === 0 || s.distance >= stops[i - 1].distance),
    ) && end > origin;
  const distance = trip.currentLocation?.distanceFromOriginKm;
  const reported =
    trip.status === "running" &&
    measured &&
    Number.isFinite(distance) &&
    distance >= (stops[reached]?.distance ?? origin) &&
    distance <= end;
  if (!reported && reached < 0) return null;
  const km = reported ? distance : stops[reached].distance;
  const fraction = measured ? (km - origin) / (end - origin) : reached / last;
  const label = measured
    ? (reported ? "Reported" : stops[reached].stationCode) +
      " · " +
      Math.round(km - origin) +
      " / " +
      Math.round(end - origin) +
      " km"
    : "Halt " + (reached + 1) + " of " + stops.length;
  return {
    fraction,
    atKm: measured ? km : null,
    remaining: measured ? Math.round(end - km) : null,
    anchor: reported ? null : stops[reached]?.stationCode,
    label,
    positions: stops.map((s, i) =>
      measured ? (s.distance - origin) / (end - origin) : i / last,
    ),
  };
}

// The timeline, comparison and assistant share a single analysis of each report.
const railFacts = (() => {
  const cache = new WeakMap();
  const skipped = (s) => s.status === "diverted" || s.status === "cancelled";
  const observed = (s) =>
    s.provenance === "observed" &&
    !skipped(s) &&
    ["at-station", "departed", "arrived"].includes(s.status);
  const minutes = (start, end) => {
    const value = Math.round((Date.parse(end) - Date.parse(start)) / 60000);
    return Number.isFinite(value) ? value : null;
  };
  const dwell = (s) => {
    const n = minutes(s?.scheduledArrival, s?.scheduledDeparture);
    return n !== null && n >= 0 ? n : null;
  };
  function section(stops, from, to) {
    const i = stops.indexOf(from),
      j = stops.indexOf(to);
    if (i < 0 || i >= j || skipped(from) || skipped(to)) return null;
    const km =
      Number.isFinite(from.distance) &&
      Number.isFinite(to.distance) &&
      to.distance > from.distance
        ? Math.round(to.distance - from.distance)
        : null;
    const duration = minutes(from.scheduledDeparture, to.scheduledArrival);
    const elapsed =
      observed(from) && observed(to)
        ? minutes(from.actualDeparture, to.actualArrival)
        : null;
    const stopsBetween = stops
      .slice(i + 1, j)
      .filter((s) => !skipped(s)).length;
    return {
      km,
      stopsBetween,
      planned: duration > 0 ? duration : null,
      elapsed: elapsed > 0 ? elapsed : null,
      speed: km && duration > 0 ? Math.round((km * 60) / duration) : null,
    };
  }
  function analyze(t) {
    if (cache.has(t)) return cache.get(t);
    const stops = t.route.filter((s) => s.isHalt);
    const observations = [];
    let peak,
      worst,
      gain,
      previous,
      upcoming = 0,
      missed = 0;
    for (const s of stops) {
      if (skipped(s)) {
        missed++;
        continue;
      }
      if (s.status === "upcoming") upcoming++;
      if (!observed(s)) continue;
      const delay = minutes(s.scheduledArrival, s.actualArrival);
      if (
        delay === null ||
        (t.lastUpdatedAt &&
          Date.parse(s.actualArrival) > Date.parse(t.lastUpdatedAt))
      )
        continue;
      const item = { name: s.stationName, code: s.stationCode, delay };
      observations.push(item);
      if (!peak || delay > peak.delay) peak = item;
      if (previous) {
        const change = delay - previous.delay;
        if (change > (worst?.change ?? 0))
          worst = { from: previous, to: item, change };
        if (change < (gain?.change ?? 0))
          gain = { from: previous, to: item, change };
      }
      previous = item;
    }
    const latest = observations.at(-1);
    const recovered =
      observations.length > 1
        ? Math.max(0, peak.delay) - Math.max(0, latest.delay)
        : null;
    const result = {
      stops,
      observations,
      peak,
      worst,
      gain,
      latest,
      recovered,
      missed,
      upcoming:
        t.status === "completed" || t.status === "cancelled" ? 0 : upcoming,
      progress: journeyProgress(t, stops),
      next: stops.find((s) => s.status === "upcoming"),
      first: stops[0],
      last: stops.at(-1),
      full: section(stops, stops[0], stops.at(-1)),
    };
    cache.set(t, result);
    return result;
  }
  function estimate(stop, data, live, now = Date.now()) {
    if (data.trip.status === "cancelled" || skipped(stop))
      return [null, "Skipped"];
    const actual =
      !stop.scheduledArrival && stop.scheduledDeparture
        ? stop.actualDeparture
        : stop.actualArrival;
    if (observed(stop) && actual)
      return [actual, data.sample ? "Sample" : "Reported"];
    if (stop.status !== "upcoming" || data.trip.status !== "running")
      return [null, ""];
    if (data.sample) return [actual || null, actual ? "Estimate" : ""];
    if (!live) return [null, ""];
    const f = stop.forecast;
    if (f)
      return Date.parse(f.eta) > now
        ? [
            f.eta,
            f.adjusted
              ? "RailAI"
              : f.method === "RailRadar"
                ? "Provider"
                : "Estimate",
          ]
        : [null, "Pending"];
    if (stop.provenance === "predicted" && actual)
      return Date.parse(actual) > now
        ? [actual, "Provider"]
        : [null, "Pending"];
    return [null, ""];
  }
  function platform(s, data, live) {
    if (!s || data.trip.status === "cancelled" || skipped(s)) return null;
    return data.sample || observed(s) || (live && s.status === "upcoming")
      ? s.platform || null
      : null;
  }
  // Exact median from archived whole-minute bins, without expanding the observations.
  function dwellStats(histogram) {
    const bins = Object.entries(histogram || {})
      .map(([n, count]) => [Number(n), count])
      .filter(
        ([n, count]) =>
          Number.isInteger(n) &&
          n >= 0 &&
          Number.isSafeInteger(count) &&
          count > 0,
      )
      .sort((a, b) => a[0] - b[0]);
    const count = bins.reduce((v, b) => v + b[1], 0);
    if (!count) return null;
    let through = 0,
      left;
    for (const [mins, n] of bins) {
      through += n;
      if (through * 2 >= count) left ??= mins;
      if (through * 2 > count) return { count, median: (left + mins) / 2 };
    }
  }
  return Object.freeze({
    analyze,
    estimate,
    platform,
    minutes,
    dwell,
    section,
    skipped,
    observed,
    dwellStats,
  });
})();

if (typeof module !== "undefined" && module.exports) {
  module.exports = { journeyProgress, railFacts };
} else {
  window.railJourney = (() => {
    const get = (id) => document.getElementById(id);
    const strip = get("routeStrip");
    let previous, copyTimer;
    function update(trip, stops, run) {
      const progress = railFacts.analyze(trip).progress;
      strip.hidden = !progress;
      strip.classList.toggle("same-run", previous === run);
      if (progress) {
        get("fromCode").textContent = stops[0].stationCode;
        get("toCode").textContent = stops.at(-1).stationCode;
        get("routeDetails").textContent = progress.label;
        const ticks = document.createDocumentFragment();
        // Limit the density on long routes, keeping both terminals.
        let prior = -1;
        for (const value of progress.positions) {
          if (value !== 1 && (value - prior < 0.045 || value > 0.955)) continue;
          if (value === prior) continue;
          const tick = document.createElement("i");
          if (value <= progress.fraction) tick.className = "reached";
          tick.style.left = value * 100 + "%";
          ticks.append(tick);
          prior = value;
        }
        get("railStops").replaceChildren(ticks);
        strip.style.setProperty("--progress", progress.fraction);
        // Never animate the marker between two unrelated trains.
        if (
          run !== previous &&
          !matchMedia("(prefers-reduced-motion: reduce)").matches
        ) {
          strip.querySelector(".rail").animate(
            [
              { opacity: 0, transform: "translateY(4px)" },
              { opacity: 1, transform: "none" },
            ],
            { duration: 360, easing: "ease-out" },
          );
        }
      }
      previous = run;
      return progress;
    }
    function trend(observations) {
      const box = get("trend");
      const recent = observations.slice(-6);
      box.hidden = recent.length < 2;
      box.replaceChildren();
      if (box.hidden) return;
      const max = Math.max(1, ...recent.map((s) => Math.abs(s.delay)));
      for (const { name, code, delay } of recent) {
        const item = document.createElement("div");
        const bar = document.createElement("span");
        const value = document.createElement("b");
        value.textContent = (delay > 0 ? "+" : "") + delay;
        const station = document.createElement("small");
        station.textContent = code;
        item.title =
          name +
          " · " +
          (delay === 0
            ? "On time"
            : Math.abs(delay) + " min " + (delay > 0 ? "late" : "early"));
        item.setAttribute("aria-label", item.title);
        item.setAttribute("role", "img");
        bar.style.height =
          Math.max(2, Math.round((Math.abs(delay) * 40) / max)) + "px";
        if (delay > 0) bar.className = "behind";
        item.append(value, bar, station);
        box.append(item);
      }
    }
    async function copy(lines) {
      clearTimeout(copyTimer);
      const label = get("copyStatus");
      try {
        await navigator.clipboard.writeText(lines.filter(Boolean).join("\n"));
        label.textContent = "Journey summary copied";
      } catch {
        label.textContent =
          "Copy unavailable. Allow clipboard access and try again.";
      }
      copyTimer = setTimeout(() => (label.textContent = ""), 3600);
    }
    // A small north-up sketch of reported stop coordinates. No map tile requests.
    function diagram(box, stops, position, choose) {
      const svg = (tag, attrs, parent) => {
        const node = document.createElementNS(
          "http://www.w3.org/2000/svg",
          tag,
        );
        for (const [key, value] of Object.entries(attrs))
          node.setAttribute(key, value);
        if (parent) parent.append(node);
        return node;
      };
      const drawing = svg("svg", {
        viewBox: "0 0 420 300",
        role: "group",
        "aria-label": "Stop diagram. Lines connect reported halts.",
      });
      const coords = stops.map((s) => [s.lat, s.lng]);
      if (position) coords.push(position);
      const lat = coords.map((p) => p[0]),
        lng = coords.map((p) => p[1]);
      const west = Math.min(...lng),
        east = Math.max(...lng),
        south = Math.min(...lat),
        north = Math.max(...lat);
      const factor = Math.cos(((north + south) * Math.PI) / 360);
      const scale = Math.min(
        278 / Math.max(0.001, (east - west) * factor),
        230 / Math.max(0.001, north - south),
      );
      const project = ([a, b]) => [
        210 + (b - (west + east) / 2) * factor * scale,
        150 - (a - (north + south) / 2) * scale,
      ];
      const points = coords.map(project);
      const train = position ? points.pop() : null;
      const route = points
        .map(([x, y]) => x.toFixed(2) + "," + y.toFixed(2))
        .join(" ");
      for (const [stroke, width] of [
        ["#fff", 9],
        ["#077b72", 5],
      ]) {
        svg(
          "polyline",
          {
            points: route,
            fill: "none",
            stroke,
            "stroke-width": width,
            "stroke-linejoin": "round",
            pathLength: 1,
          },
          drawing,
        );
      }
      const labels = [];
      const next = stops.findIndex((s) => s.status === "upcoming");
      // Give the termini and next halt priority when neighbouring names would overlap.
      const order = new Set([
        0,
        stops.length - 1,
        next,
        ...stops
          .map((_, i) => i)
          .filter((i) => i % Math.ceil(stops.length / 100) === 0),
      ]);
      const dots = svg("g", {}, drawing);
      for (const i of order) {
        if (i < 0) continue;
        const [x, y] = points[i],
          s = stops[i];
        const group = svg(
          "g",
          {
            role: "button",
            tabindex: 0,
            "aria-label": s.stationName,
            transform: "translate(" + x + " " + y + ")",
          },
          dots,
        );
        const select = () => choose(s);
        group.addEventListener("click", select);
        group.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            select();
          }
        });
        svg("title", {}, group).textContent = s.stationName;
        svg("circle", { r: 11, fill: "transparent" }, group);
        svg(
          "circle",
          {
            r: i === next ? 7 : 5,
            fill: i === next ? "#ffbe55" : "#fff",
            stroke: "#056d68",
            "stroke-width": 3,
          },
          group,
        );
        const name = s.stationName.length <= 18 ? s.stationName : s.stationCode;
        const width = Math.min(160, name.length * 7.5 + 18);
        const left = x > 210;
        const edge = left ? x - 20 - width : x + 20;
        if (
          labels.some(
            ([a, b, w]) =>
              edge < a + w + 4 && edge + width + 4 > a && Math.abs(b - y) < 26,
          )
        )
          continue;
        labels.push([edge, y, width]);
        const label = svg(
          "g",
          { transform: "translate(" + (left ? -width - 20 : 20) + " -12)" },
          group,
        );
        svg(
          "rect",
          { width, height: 24, rx: 6, fill: i === next ? "#ffcf76" : "#fff" },
          label,
        );
        svg(
          "text",
          {
            x: width / 2,
            y: 16,
            fill: "#123640",
            "text-anchor": "middle",
            "font-size": 12,
            "font-weight": 650,
          },
          label,
        ).textContent = name;
      }
      if (train) {
        const marker = svg(
          "g",
          {
            transform: "translate(" + train.join(" ") + ")",
            "pointer-events": "none",
          },
          drawing,
        );
        svg("circle", { r: 20, fill: "#0caa9550" }, marker);
        svg(
          "circle",
          { r: 14, fill: "#064e50", stroke: "#fff", "stroke-width": 2 },
          marker,
        );
        svg(
          "use",
          {
            href: "#train",
            x: -9,
            y: -9,
            width: 18,
            height: 18,
            fill: "none",
            stroke: "#fff",
            "stroke-width": 2,
          },
          marker,
        );
      }
      box.replaceChildren(drawing);
    }
    const say = (en, hi) => (document.documentElement.lang === "hi" ? hi : en);
    const km = (n) => n + say(" km", " किमी");
    const mins = (n) => n + say(" min", " मिनट");
    function duration(n) {
      if (n == null) return "";
      return n < 60
        ? mins(n)
        : Math.floor(n / 60) +
            say(" h", " घंटे") +
            (n % 60 ? " " + mins(n % 60) : "");
    }
    function segmentText(stops, from, to) {
      const leg = railFacts.section(stops, from, to);
      if (!leg)
        return [
          say("Choose two stops in travel order.", "यात्रा के क्रम में दो स्टेशन चुनें।"),
        ];
      return [
        [leg.km !== null ? km(leg.km) : "", duration(leg.planned)]
          .filter(Boolean)
          .join(" · "),
        [
          from.scheduledDeparture ? localTime(from.scheduledDeparture) : "—",
          to.scheduledArrival ? localTime(to.scheduledArrival) : "—",
        ].join(" → "),
        leg.stopsBetween +
          say(
            leg.stopsBetween === 1 ? " stop in between" : " stops in between",
            " बीच के स्टेशन",
          ),
        leg.speed
          ? leg.speed + say(" km/h planned average", " किमी/घंटा निर्धारित औसत")
          : "",
        leg.elapsed
          ? say("Recorded travel time · ", "दर्ज समय · ") + duration(leg.elapsed)
          : "",
      ].filter(Boolean);
    }
    function delayText(f) {
      const { observations, peak, latest, recovered, gain, worst } = f;
      if (!latest)
        return say("No recorded arrivals yet.", "अभी आगमन दर्ज नहीं हैं।");
      const parts = [
        observations.length +
          say(
            observations.length === 1
              ? " recorded arrival"
              : " recorded arrivals",
            " दर्ज आगमन",
          ),
        peak.delay > 0
          ? say("Peak delay at ", "सबसे अधिक देरी ") +
            peak.name +
            " · " +
            mins(peak.delay)
          : say("No late arrivals recorded", "कोई देरी दर्ज नहीं है"),
        recovered !== null && peak.delay > 0
          ? recovered
            ? say("Recovered by ", "समय की भरपाई ") +
              latest.name +
              " · " +
              mins(recovered)
            : say(
                "No time recovered since the peak",
                "अभी तक अधिकतम देरी कम नहीं हुई",
              )
          : "",
        worst
          ? say("Largest increase · ", "सबसे अधिक बढ़ोतरी · ") +
            worst.from.code +
            " → " +
            worst.to.code +
            " +" +
            mins(worst.change)
          : "",
        gain
          ? say("Largest improvement · ", "सबसे अधिक सुधार · ") +
            gain.from.code +
            " → " +
            gain.to.code +
            " −" +
            mins(-gain.change)
          : "",
      ];
      return parts.filter(Boolean).join(". ") + ".";
    }
    function remainingText(f, target) {
      const p = f.progress;
      if (target) {
        if (railFacts.skipped(target))
          return say("Stop skipped · ", "छोड़ा गया · ") + target.stationName;
        if (target.status === "departed")
          return say("Already passed · ", "पार किया · ") + target.stationName;
        if (target.status === "at-station")
          return say("At ", "अभी यहाँ · ") + target.stationName;
        if (
          target.status !== "upcoming" ||
          p?.atKm == null ||
          !Number.isFinite(target.distance) ||
          target.distance < p.atKm
        )
          return (
            say("No reliable distance to ", "दूरी उपलब्ध नहीं · ") +
            target.stationName
          );
        const before = f.stops
          .slice(0, f.stops.indexOf(target))
          .filter((s) => s.status === "upcoming").length;
        return (
          km(Math.round(target.distance - p.atKm)) +
          say(" to ", " बाकी · ") +
          target.stationName +
          (p.anchor ? say(" from ", " · ") + p.anchor : "") +
          " · " +
          before +
          say(
            before === 1 ? " stop before arrival" : " stops before arrival",
            " स्टेशन पहले",
          )
        );
      }
      return [
        p?.remaining != null
          ? km(p.remaining) +
            say(" left", " बाकी") +
            (p.anchor ? say(" from ", " से · ") + p.anchor : "")
          : "",
        f.upcoming + say(" stops ahead", " स्टेशन बाकी"),
        f.missed ? f.missed + say(" skipped", " छोड़े गए") : "",
      ]
        .filter(Boolean)
        .join(" · ");
    }
    const start = get("legStart"),
      end = get("legEnd");
    let selectionRun;
    function compare() {
      if (!board) return;
      const { stops } = railFacts.analyze(board.trip);
      const from = stops[start.value],
        to = stops[end.value];
      get("legResult").replaceChildren(
        ...segmentText(stops, from, to).map((v, i) => elt(i ? "span" : "b", v)),
      );
    }
    function destination() {
      for (const o of end.options) o.disabled = +o.value <= +start.value;
      if (+end.value <= +start.value)
        end.value = [...end.options].find((o) => !o.disabled)?.value || "";
      compare();
    }
    start.onchange = destination;
    end.onchange = compare;
    function factsPanel() {
      if (!board) return;
      const t = board.trip,
        f = railFacts.analyze(t);
      const { stops, progress: p, latest, peak, recovered } = f;
      const keys = stops.flatMap((s, i) => (railFacts.skipped(s) ? [] : [i]));
      const panel = get("journeyFacts");
      panel.hidden = keys.length < 2 || t.status === "cancelled";
      if (panel.hidden) return;
      const showPosition = board.sample || valid() || t.status === "completed";
      const source = board.sample
        ? say("Sample journey", "उदाहरण")
        : board.offline
          ? say("Saved report", "सहेजी रिपोर्ट")
          : valid()
            ? say("Live report", "लाइव रिपोर्ट")
            : t.status === "completed"
              ? say("Completed", "यात्रा पूरी")
              : t.status === "not-started"
                ? say("Timetable", "समय सारिणी")
                : say("Last report", "पिछली रिपोर्ट");
      text("factsSource", source + " · " + t.trainNumber);
      const tiles = [
        [
          say("Distance left", "दूरी बाकी"),
          showPosition && p?.remaining != null ? km(p.remaining) : "—",
          showPosition && p?.remaining != null
            ? p.anchor
              ? say("From ", "से · ") + p.anchor
              : say("Reported position", "दर्ज स्थान")
            : say("No position", "स्थान उपलब्ध नहीं"),
        ],
        [
          say("Stops ahead", "स्टेशन बाकी"),
          showPosition ? f.upcoming : "—",
          f.missed
            ? f.missed + say(" skipped", " छोड़े गए")
            : stops.length + say(" total stops", " कुल स्टेशन"),
        ],
        [
          say("Peak delay", "सबसे अधिक देरी"),
          peak ? mins(Math.max(0, peak.delay)) : "—",
          peak?.delay > 0 ? peak.name : say("Recorded arrivals", "दर्ज आगमन"),
        ],
        [
          say("Time recovered", "समय की भरपाई"),
          recovered !== null ? mins(recovered) : "—",
          latest && recovered !== null
            ? say("Since peak · ", "अधिकतम देरी से · ") + latest.code
            : say("Needs two arrivals", "दो आगमन ज़रूरी"),
        ],
      ];
      get("factTiles").replaceChildren(
        ...tiles.map(([label, value, hint]) => {
          const box = elt("div", "");
          box.append(elt("span", label), elt("b", value), elt("small", hint));
          return box;
        }),
      );
      const signature = [
        t.trainNumber,
        t.startDate,
        !!board.sample,
        ...keys.map((i) => i + "/" + stops[i].stationCode),
      ].join("|");
      if (selectionRun !== signature) {
        selectionRun = signature;
        const option = (i) =>
          new Option(
            stops[i].stationName + " · " + stops[i].stationCode,
            String(i),
          );
        start.replaceChildren(...keys.slice(0, -1).map(option));
        end.replaceChildren(...keys.slice(1).map(option));
        end.value = String(keys.at(-1));
      }
      destination();
    }
    return Object.freeze({
      update,
      trend,
      copy,
      diagram,
      factsPanel,
      segmentText,
      delayText,
      remainingText,
      duration,
    });
  })();
}
