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
    label,
    positions: stops.map((s, i) =>
      measured ? (s.distance - origin) / (end - origin) : i / last,
    ),
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { journeyProgress };
} else {
  window.railJourney = (() => {
    const get = (id) => document.getElementById(id);
    const strip = get("routeStrip");
    let previous, copyTimer;
    function update(trip, stops, run) {
      const progress = journeyProgress(trip, stops);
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
    return Object.freeze({ update, trend, copy, diagram });
  })();
}
