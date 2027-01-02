"use strict";
(() => {
  const cache = (key, value) => {
    try {
      if (value === null) localStorage.removeItem("rx7-" + key);
      else if (value !== undefined) {
        localStorage.setItem("rx7-" + key, JSON.stringify(value));
        return value;
      }
      return JSON.parse(localStorage.getItem("rx7-" + key) || "null");
    } catch {
      return null;
    }
  };
  let searchSeq = 0,
    historySeq = 0,
    searchRequest,
    recordsRequest,
    current,
    previousTrip,
    previousSample,
    install,
    debounce;
  const connection = () => {
    $("offline").hidden = navigator.onLine;
  };
  connection();
  window.addEventListener("offline", connection);
  window.addEventListener("online", () => {
    connection();
    tick();
    if (current) loadHistory(current.train, $("stationChoice").value);
    else if (board)
      loadHistory(
        board.trip.trainNumber,
        railFacts.analyze(board.trip).next?.stationCode,
      );
  });
  function applyTheme(dark) {
    document.body.classList.toggle("dark", dark);
    $("theme")
      .querySelector("use")
      .setAttribute("href", dark ? "#sun" : "#moon");
    $("theme").setAttribute("aria-pressed", String(dark));
    $("theme").title = dark ? "Use light mode" : "Use dark mode";
    document.querySelector('meta[name="theme-color"]').content = dark
      ? "#091c2a"
      : "#063d42";
  }
  $("theme").onclick = () => {
    const dark = !document.body.classList.contains("dark");
    applyTheme(dark);
    cache("dark", dark);
  };
  applyTheme(!!cache("dark"));
  const links = [...document.querySelectorAll("nav a")];
  let activeLink,
    pendingFrame = false;
  function highlight() {
    pendingFrame = false;
    const edge = document.querySelector("header").offsetHeight + 90;
    const link =
      links.findLast((a) => {
        const target = document.getElementById(a.hash.slice(1));
        return (
          target?.offsetHeight && target.getBoundingClientRect().top <= edge
        );
      }) || links[0];
    if (link === activeLink) return;
    for (const a of links) {
      if (a === link) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
    }
    activeLink = link;
  }
  function queueHighlight() {
    if (!pendingFrame) {
      pendingFrame = true;
      requestAnimationFrame(highlight);
    }
  }
  window.addEventListener("scroll", queueHighlight, { passive: true });
  window.addEventListener("resize", queueHighlight);
  queueHighlight();
  const language = (hi) => {
    document.documentElement.lang = hi ? "hi" : "en";
    document.querySelectorAll("[data-hi]").forEach((el) => {
      el.dataset.en ??= el.textContent;
      const label = hi ? el.dataset.hi : el.dataset.en;
      if (el.tagName === "H1") {
        el.replaceChildren(label.replace(/\.$/, ""), elt("span", "."));
      } else el.textContent = label;
    });
    text("language", hi ? "EN" : "हिन्दी");
    window.tripTools?.translate();
    window.railAsk?.translate();
    if (board) {
      if (window.archiveFor) platformSummary();
      window.railJourney.factsPanel();
      text(
        "changes",
        window.railJourney.delayText(railFacts.analyze(board.trip)),
      );
    }
    if (
      board?.trip.status === "completed" &&
      board.trip.route.at(-1)?.actualArrival
    )
      text("next", hi ? "पूरी हुई" : "Complete");
    if ($("findStop").options.length)
      $("findStop").options[0].text = hi ? "स्टेशन चुनें" : "Find a stop";
  };
  language(cache("hi") === true);
  $("language").onclick = () =>
    language(cache("hi", document.documentElement.lang !== "hi"));
  const { readJSON } = window.railClient;
  const input = $("number");
  const matches = $("matches");
  const suggest = $("suggest");
  let highlighted = -1;
  const closeList = () => {
    highlighted = -1;
    input.removeAttribute("aria-activedescendant");
    input.setAttribute("aria-expanded", "false");
    suggest.hidden = true;
    matches.replaceChildren();
  };
  window.cancelSuggestions = () => {
    clearTimeout(debounce);
    debounce = undefined;
    searchSeq++;
    searchRequest?.abort();
    searchRequest = null;
    closeList();
  };
  const languageText = (en, hi) =>
    document.documentElement.lang === "hi" ? hi : en;
  function showTrains(trains, title) {
    closeList();
    text("suggestHint", title);
    const items = document.createDocumentFragment();
    trains.forEach((train, i) => {
      const b = elt("button", "");
      b.type = "button";
      b.tabIndex = -1;
      b.setAttribute("role", "option");
      b.setAttribute("aria-selected", "false");
      b.id = "result-" + i;
      const details = elt("span", train.name);
      if (train.from_name && train.to_name)
        details.append(elt("small", train.from_name + " → " + train.to_name));
      b.append(elt("b", train.number), details);
      if (train.segment)
        b.append(elt("span", train.segment.join(" → "), "segment"));
      b.onclick = () => {
        input.value = train.number;
        window.cancelSuggestions();
        $("track").focus();
      };
      items.append(b);
    });
    matches.append(items);
    suggest.hidden = false;
    input.setAttribute("aria-expanded", "true");
    suggest.scrollTop = 0;
  }
  window.findService = async (explicit) => {
    if (explicit && !suggest.hidden && matches.childElementCount) {
      input.focus();
      return;
    }
    window.cancelSuggestions();
    const id = searchSeq;
    const [q, destination = ""] = input.value
      .trim()
      .split(/\s+(?:to|से)\s+|\s*(?:→|->|–|—)\s*|\s+-\s+/i, 2);
    if (!q) return;
    const params = new URLSearchParams({ q, destination });
    if (destination) params.set("route_only", "true");
    searchRequest = new AbortController();
    try {
      const r = await readJSON(
        "/api/v7/search?" + params,
        searchRequest.signal,
      );
      if (id !== searchSeq) return;
      if (!r.matches.length && !explicit) return;
      if (
        explicit &&
        !destination &&
        !r.matches.length &&
        q.length >= 3 &&
        !/^\d+$/.test(q) &&
        window.railAsk
      ) {
        window.railAsk.ask(q);
        return;
      }
      showTrains(
        r.matches,
        r.matches.length
          ? languageText(
              "Archive matches · Choose a train, then check its current run.",
              "पुराने रिकॉर्ड · ट्रेन चुनकर मौजूदा यात्रा देखें।",
            )
          : languageText(
              "No match in this archive. Try a train number or NDLS to BPL.",
              "रिकॉर्ड नहीं मिला। ट्रेन नंबर या NDLS to BPL आज़माएँ।",
            ),
      );
    } catch {
      if (explicit && id === searchSeq)
        notice("Suggestions unavailable. Enter a train number.");
    } finally {
      if (id === searchSeq) searchRequest = null;
    }
  };
  input.addEventListener("input", () => {
    window.cancelSuggestions();
    const value = input.value.trim();
    if (value.length < 2 || /^\d{5,6}$/.test(value)) return;
    debounce = setTimeout(() => window.findService(false), 300);
  });
  input.addEventListener("focus", () => {
    if (input.value) return;
    const recent = cache("recent") || [];
    if (recent.length)
      showTrains(
        recent.map((number) => ({
          number,
          name: languageText("Recent train", "हाल की ट्रेन"),
        })),
        languageText("Recent on this device", "इस डिवाइस पर हाल की खोजें"),
      );
  });
  input.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    if (e.key === "Escape") {
      e.preventDefault();
      window.cancelSuggestions();
      return;
    }
    const items = matches.children;
    if (!items.length || suggest.hidden) return;
    if (e.key === "Enter" && highlighted !== -1) {
      e.preventDefault();
      items[highlighted].click();
    } else if (["ArrowDown", "ArrowUp"].includes(e.key)) {
      e.preventDefault();
      items[highlighted]?.setAttribute("aria-selected", "false");
      const inc = e.key === "ArrowDown" ? 1 : -1;
      highlighted =
        highlighted === -1
          ? inc > 0
            ? 0
            : items.length - 1
          : (highlighted + inc + items.length) % items.length;
      const option = items[highlighted];
      option.setAttribute("aria-selected", "true");
      input.setAttribute("aria-activedescendant", option.id);
      option.scrollIntoView({ block: "nearest", behavior: "instant" });
    }
  });
  function dismiss(event) {
    if (suggest.hidden && !debounce && !searchRequest) return;
    if (
      event.target !== input &&
      !suggest.contains(event.target) &&
      !$("track").contains(event.target)
    )
      window.cancelSuggestions();
  }
  document.addEventListener("pointerdown", dismiss);
  document.addEventListener("focusin", dismiss);
  $("track").addEventListener("keydown", (event) => {
    if (event.key === "Tab") window.cancelSuggestions();
  });
  const mins = (n) =>
    n === null
      ? "—"
      : String(Math.floor(((n + 1440) % 1440) / 60)).padStart(2, "0") +
        ":" +
        String((n + 1440) % 60).padStart(2, "0") +
        (n >= 1440 ? " +" + Math.floor(n / 1440) : n < 0 ? " −1" : "");
  function table(labels, rows) {
    const grid = elt("div", "", "tablewrap"),
      t = document.createElement("table");
    const header = t.createTHead().insertRow();
    for (const l of labels) header.append(elt("th", l));
    const body = t.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      for (const v of row) tr.append(elt("td", v ?? "—"));
    }
    grid.append(t);
    return grid;
  }
  function clearRecords() {
    recordsRequest?.abort();
    recordsRequest = null;
    $("customRows").replaceChildren();
  }
  $("fromDate").oninput = $("toDate").oninput = () => {
    clearRecords();
    text("customNote", "Select the date range and run the search again.");
  };
  function summarize() {
    clearRecords();
    if (!current) return;
    const code = $("stationChoice").value;
    const stop = current.stops[code],
      windowSize = $("windowChoice").value;
    if (!stop) return;
    const area = $("historyBody"),
      summary = stop.windows[windowSize];
    area.replaceChildren();
    text(
      "archiveInfo",
      current.train +
        " · " +
        current.name +
        " · " +
        current.start +
        " to " +
        current.end +
        ". Windows end on the last archived journey.",
    );
    if (summary) {
      const strip = elt("div", "", "strip");
      const labels = [
        "Reports",
        "Average delay",
        "Median delay",
        "≤ 5 min late",
      ];
      [
        summary[0],
        summary[1] + " min",
        summary[2] + " min",
        summary[4] + "%",
      ].forEach((v, i) => {
        const item = elt("div", "");
        item.append(elt("small", labels[i]), elt("b", v));
        strip.append(item);
      });
      area.append(
        strip,
        elt(
          "small",
          "Longest delay " +
            summary[3] +
            " min · 90th percentile " +
            summary[5] +
            " min. Negative values mean early.",
        ),
      );
    } else area.append(elt("p", "No reports in this period. Try all dates."));
    const history = stop.records.slice().reverse();
    area.append(
      elt("h4", "Most recent archived visits · IST"),
      table(
        ["Start date", "Due", "Arrived", "Left", "Delay", "Stop", "PF"],
        history.map((r) => [
          r[0],
          mins(r[1]),
          mins(r[2]),
          mins(r[4]),
          r[5] + " min",
          r[6] == null ? "—" : r[6] + " min",
          r[7],
        ]),
      ),
    );
    const pf = Object.entries(stop.platforms).sort((a, b) => b[1] - a[1]);
    const shares = pf
      .map(
        ([p, n]) =>
          "PF " + p + " · " + Math.round((100 * n) / stop.pf_count) + "%",
      )
      .join(", ");
    const desc =
      stop.pf_count >= 20
        ? shares + " across " + stop.pf_count + " assignments."
        : "Too few recorded platforms for a ranking.";
    area.append(
      elt("h4", "What happened here before?"),
      elt(
        "p",
        desc +
          " Historical frequencies only. No verified incident report is linked to this location.",
      ),
    );
    if (stop.segment)
      area.append(
        elt(
          "p",
          "At " +
            code +
            ", delay changed by " +
            stop.segment[1] +
            " min on average across " +
            stop.segment[0] +
            " recorded inbound legs.",
        ),
      );
    const stationButton = elt(
      "button",
      "Compare other services at " + code,
      "action",
    );
    stationButton.onclick = async () => {
      stationButton.disabled = true;
      try {
        const result = await readJSON(
          "/api/v7/station?station=" + encodeURIComponent(code),
        );
        stationButton.replaceWith(
          table(
            ["Train", "Reports", "Mean delay", "Through"],
            result.trains.map((t) => [
              t.train,
              t.window[0],
              t.window[1] + " min",
              t.end,
            ]),
          ),
        );
      } catch {
        stationButton.disabled = false;
        notice("Station comparison unavailable.");
      }
    };
    const ref = elt("a", "Data source · Indian Railways runs ↗");
    ref.href = current.source;
    ref.target = "_blank";
    ref.rel = "noopener";
    area.append(stationButton, ref);
    $("toDate").value = stop.last;
    $("fromDate").value = new Date(Date.parse(stop.last) - 29 * 86400000)
      .toISOString()
      .slice(0, 10);
    text(
      "customNote",
      "Custom dates use the pinned public archive. Select up to one year.",
    );
  }
  function platformSummary() {
    const next =
      board?.trip.status === "running" && railFacts.analyze(board.trip).next;
    const archive = next && window.archiveFor(board.trip.trainNumber);
    const s = archive?.stops?.[next?.stationCode];
    const panel = $("nextArchive");
    panel.hidden = !s?.windows?.["30"];
    if (!panel.hidden) {
      const w = s.windows["30"];
      const dwell = railFacts.dwellStats(s.dwell);
      text(
        "pastLabel",
        next.stationCode +
          " · " +
          languageText("30 days through ", "30 दिन, अंतिम दिन ") +
          archive.end +
          " · " +
          w[0] +
          languageText(" reports", " रिपोर्ट"),
      );
      const row = $("pastStats");
      row.replaceChildren(
        ...[
          [languageText("Median delay", "मध्य देरी"), w[2]],
          [languageText("90th percentile", "90वाँ प्रतिशतक"), w[5]],
          [languageText("Worst delay", "सबसे अधिक देरी"), w[3]],
        ].map(([label, value]) => {
          const v = elt("div", "");
          v.append(
            elt("small", label),
            elt("b", value + languageText(" min", " मिनट")),
          );
          return v;
        }),
      );
      text(
        "pastHalt",
        dwell
          ? languageText("All dates · Median halt ", "सभी दिन · मध्य ठहराव ") +
              dwell.median +
              languageText(" min across ", " मिनट · ") +
              dwell.count +
              languageText(" visits.", " पड़ाव।")
          : "",
      );
    }
    const favorite = s?.platform_signal?.favorite;
    const pf = favorite ? [favorite, s.platforms[favorite]] : null;
    text(
      "platformHint",
      (pf && s.pf_count >= 20
        ? "Historical favorite · PF " +
          pf[0] +
          " on " +
          pf[1] +
          " of " +
          s.pf_count +
          " reports through " +
          s.last +
          ". "
        : s?.platform_signal?.status === "mixed"
          ? "Historical platforms vary. "
          : "") + "Check station boards for confirmation.",
    );
  }
  window.archiveFor = (n) =>
    current?.train === n ? current : window.railClient.cachedHistory(n);
  async function loadHistory(n, code) {
    const id = ++historySeq;
    $("historyBody").replaceChildren();
    $("stationChoice").replaceChildren();
    $("historyBody").setAttribute("aria-busy", "true");
    $("goalHistory").hidden = true;
    clearRecords();
    $("custom").hidden = true;
    $("pastNo").value = n;
    $("archiveInfo").setAttribute("role", "status");
    text("archiveInfo", "Checking the archive…");
    let data;
    try {
      data = await readJSON("/api/v7/history?train=" + encodeURIComponent(n));
    } catch {
      const local = cache("history");
      if (local?.train === n) data = local;
      else if (id === historySeq) {
        current = null;
        $("historyBody").removeAttribute("aria-busy");
        platformSummary();
        text(
          "archiveInfo",
          "No saved summary for " +
            n +
            ". Search the indexed services or try 12002.",
        );
        ["historyBody", "stationChoice", "customRows"].forEach((k) =>
          $(k).replaceChildren(),
        );
        $("custom").hidden = true;
        return;
      } else return;
    }
    if (id !== historySeq) return;
    $("historyBody").removeAttribute("aria-busy");
    current = data;
    window.tripTools?.updateDestination();
    const keys = Object.keys(data.stops).sort(
      (a, b) => data.stops[a].seq - data.stops[b].seq,
    );
    $("stationChoice").replaceChildren(
      ...keys.map((k) => new Option(k + " · " + data.stops[k].name, k)),
    );
    $("stationChoice").value = data.stops[code] ? code : keys[0];
    $("custom").hidden = false;
    summarize();
    platformSummary();
  }
  window.stopHistory = (code, open) => {
    const available =
      current?.train === board?.trip.trainNumber &&
      !!current?.stops[code] &&
      !$("historyBody").hasAttribute("aria-busy");
    if (available && open) {
      $("stationChoice").value = code;
      summarize();
      $("stationChoice").focus({ preventScroll: true });
      $("past").scrollIntoView({ block: "start" });
    }
    return available;
  };
  $("showHistory").onclick = () => loadHistory($("pastNo").value.trim());
  $("windowChoice").onchange = $("stationChoice").onchange = summarize;
  async function records(page) {
    if (!current || $("custom").hidden) return;
    clearRecords();
    const start = $("fromDate").value,
      end = $("toDate").value;
    const days = (Date.parse(end) - Date.parse(start)) / 86400000;
    if (!Number.isFinite(days) || days < 0 || days > 366) {
      text("customNote", "Choose dates in order, up to 366 days apart.");
      return;
    }
    const request = new AbortController();
    recordsRequest = request;
    const args = new URLSearchParams({
      train: current.train,
      station: $("stationChoice").value,
      start,
      end,
      page,
    });
    const target = $("customRows");
    text("customNote", "Reading dated records…");
    try {
      const data = await readJSON("/api/v7/records?" + args, request.signal);
      // Some browsers cannot combine signals. Guard late responses either way.
      if (request !== recordsRequest) return;
      text(
        "customNote",
        data.total +
          " observed arrivals" +
          (data.total ? " · median delay " + data.median + " min" : ""),
      );
      if (data.total)
        target.append(
          table(
            ["Start date", "Scheduled", "Reported", "Delay", "PF"],
            data.items.map((r) => [
              r.day,
              r.scheduled,
              r.actual,
              r.delay + " min",
              r.platform,
            ]),
          ),
        );
      for (const dir of [-1, 1])
        if (page + dir >= 1 && (page + dir - 1) * 20 < data.total) {
          const b = elt(
            "button",
            dir < 0 ? "Previous" : "More records",
            "action",
          );
          b.onclick = () => records(page + dir);
          target.append(b);
        }
    } catch (err) {
      if (request === recordsRequest) text("customNote", err.message);
    } finally {
      if (request === recordsRequest) recordsRequest = null;
    }
  }
  $("queryDates").onclick = () => records(1);

  function updateButtons() {
    try {
      const saved = localStorage.getItem("rx7-trip") !== null;
      $("recall").hidden = !saved;
      $("forget").hidden =
        !saved &&
        !localStorage.getItem("rx7-history") &&
        !localStorage.getItem("rx7-recent");
    } catch {
      $("recall").hidden = $("forget").hidden = true;
    }
  }
  $("keep").onclick = () => {
    const ok = cache("trip", board);
    if (current?.train === board.trip.trainNumber) cache("history", current);
    updateButtons();
    text("updates", ok ? "Trip saved on this device." : "Storage unavailable.");
  };
  $("recall").onclick = () => {
    if (busy) return;
    const saved = cache("trip");
    if (!saved) return;
    saved.offline = true;
    saved.learning.fresh = false;
    saved.cached = true;
    board = saved;
    query = { number: saved.trip.trainNumber, start: saved.trip.startDate };
    $("auto").checked = false;
    render();
  };
  $("forget").onclick = () => {
    window.railClient.clearDirectory();
    ["trip", "history", "recent"].forEach((k) => cache(k, null));
    window.cancelSuggestions();
    updateButtons();
    text("updates", "Saved report, archive copy and recent searches cleared.");
  };
  window.journeyChanged = (data) => {
    const t = data.trip;
    const facts = railFacts.analyze(t);
    const upcoming = t.status === "running" ? facts.next : null;
    const platform = platformAt(upcoming);
    window.railJourney.factsPanel();
    const old =
      previousSample === !!data.sample &&
      previousTrip?.trainNumber === t.trainNumber &&
      previousTrip.startDate === t.startDate
        ? previousTrip
        : null;
    const oldPF = old?.route.find(
      (s) => s.sequence === upcoming?.sequence,
    )?.platform;
    text(
      "updates",
      oldPF && platform && oldPF !== platform && !data.offline
        ? "RailRadar changed " +
            upcoming.stationName +
            " from PF " +
            oldPF +
            " to PF " +
            platform +
            " · " +
            hhmm(t.lastUpdatedAt) +
            " IST. Check station announcements."
        : "",
    );
    previousTrip = t;
    previousSample = !!data.sample;
    if (!old && !data.sample && !data.offline)
      cache(
        "recent",
        [
          t.trainNumber,
          ...(cache("recent") || []).filter((n) => n !== t.trainNumber),
        ].slice(0, 5),
      );
    $("keep").hidden = !!(data.offline || data.sample);
    updateButtons();
    const model = data.arrival_model;
    const compareModel =
      model &&
      valid() &&
      model.next === upcoming?.stationCode &&
      Date.parse(model.eta) > Date.now();
    $("modelDetails").hidden = !compareModel;
    text(
      "range",
      compareModel
        ? "At departure from " +
            model.previous +
            ", RailAI estimated " +
            model.next +
            " at " +
            localTime(model.eta) +
            ". Historical 80% interval " +
            localTime(model.earliest) +
            " – " +
            localTime(model.latest) +
            ". This estimate uses the earlier departure. See the current report above for updates."
        : "",
    );
    const { observations } = facts;
    window.railJourney.trend(observations);
    text(
      "delta",
      data.sample
        ? "Sample arrival delays in minutes. Positive numbers mean late."
        : "Arrival delay in minutes at reported stops. Negative numbers mean early.",
    );
    text("changes", window.railJourney.delayText(facts));
    text(
      "cause",
      "Cause unknown. Stop times alone cannot establish an operational cause.",
    );
    text(
      "platformLive",
      upcoming
        ? (data.sample
            ? "Sample · "
            : data.offline
              ? "Saved · "
              : "RailRadar · ") +
            upcoming.stationName +
            " · " +
            (platform ? "PF " + platform : "No assignment reported")
        : "No upcoming halt.",
    );
    platformSummary();
    if (!old) {
      loadHistory(t.trainNumber, upcoming?.stationCode);
    }
    queueHighlight();
  };
  if (board) window.journeyChanged(board);
  if (!navigator.onLine && cache("trip")) $("recall").click();
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    install = e;
  });
  $("pwa").onclick = async () => {
    if (install) {
      await install.prompt();
      install = null;
    } else
      text(
        "installHelp",
        "In your browser menu, choose Install app or Add to Home Screen. On iPhone use Share → Add to Home Screen.",
      );
  };
  if ("serviceWorker" in navigator)
    navigator.serviceWorker
      .register("/sw.js")
      .catch(() =>
        text(
          "installHelp",
          "Offline installation unavailable in this browser.",
        ),
      );
})();
