/* Only accept typed station observations. Never serialize a geolocation event. */
(() => {
  const api = "/api/v7/research/";
  const id = (k) => document.getElementById(k);
  const node = (tag, label) => {
    const e = document.createElement(tag);
    e.textContent = label;
    return e;
  };
  async function call(path, key, body, method = "POST") {
    const headers = {};
    if (key) headers.Authorization = "Bearer " + key;
    if (body) headers["Content-Type"] = "application/json";
    const response = await fetch(api + path, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) {
      const detail = (await response.json().catch(() => ({}))).detail;
      throw new Error(
        typeof detail === "string" ? detail : "Report could not be processed.",
      );
    }
    return response.json();
  }
  if (id("researchAdmin")) {
    window.addEventListener("pagehide", () => {
      id("metrics").replaceChildren();
      id("adminStatus").textContent = "";
      id("adminSecret").value = "";
    });
    id("researchAdmin").onsubmit = async (e) => {
      e.preventDefault();
      const key = id("adminSecret").value;
      id("adminSecret").value = "";
      const box = id("metrics");
      box.replaceChildren();
      id("adminStatus").textContent = "Checking access…";
      try {
        const report = await call("admin", key, null, "GET");
        const model = await fetch("/api/v7/model")
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null);
        const p = report.passengers;
        function section(title, values) {
          box.append(node("h2", title));
          const dl = node("dl", "");
          for (const [key, value] of Object.entries(values)) {
            const number =
              typeof value === "number" ? Number(value.toFixed(3)) : value;
            const pair = node("div", "");
            pair.append(node("dt", key), node("dd", number ?? "Unavailable"));
            dl.append(pair);
          }
          box.append(dl);
        }
        section("Retained passenger observations", {
          Reports: p.observations,
          "Distinct train runs": p.journeys,
          Trains: p.trains,
          Stations: p.stations,
          "Incoming segments": p.incoming_segments,
          "Duplicates filtered": p.duplicates,
          "Reports grouped by event": p.groups,
          "Single session": p.single_session,
          "Multiple sessions agree": p.agreements,
          "Conflicting groups": p.conflicts,
        });
        section("Platforms & SHIELD", {
          "Platform reports": p.types.platform || 0,
          "Delay reports": p.types.delay || 0,
          "Completed halt reports": p.types.halt || 0,
          "Median agreed halt (s)": p.median_agreed_halt_seconds,
        });
        if (Object.keys(p.days).length)
          section("Reported by observation day · IST", p.days);
        section("Live corrections", {
          "Arrivals checked": report.arrival_checks,
          "Baseline MAE (min)": report.baseline_mae,
          "Candidate MAE (min)": report.candidate_mae,
        });
        if (model)
          section("Offline evaluation", {
            Model: model.name,
            Version: model.version,
            "Test rows": model.size,
            "Arrival MAE (min)": model.test?.mae,
            "Interval coverage": model.coverage,
            "Top platform accuracy": model.platform_accuracy,
            "Halt MAE (min)": model.halt_mae,
          });
        id("adminStatus").textContent =
          "Storage · " +
          report.storage +
          " / Intake " +
          (report.intake ? "open" : "off");
      } catch (error) {
        id("adminStatus").textContent = error.message;
      }
    };
    return;
  }
  const panel = id("contributions");
  if (!panel) return;
  panel.innerHTML = `<details class="journal panel">
    <summary>Contribute your journey <small id="jrFlag">Optional</small></summary>
    <div class="jrContent">
    <p id="jrRoute"></p>
    <div id="jrSetup" hidden>
      <p>Keep a journal of platform and delay observations for this train, station and time. Reports stay on this device unless you choose sharing. They expire after seven days.</p>
      <label><input type="checkbox" id="jrAuto"> Include completed halt durations from the onboard tracker. Only station codes and halt details are saved.</label>
      <label id="jrShareOpt" hidden><input type="checkbox" id="jrShare"> Also send reports to RailAI for research, including queued reports when reconnected during this session. Reports are unverified.</label>
      <p id="jrMode">On-device journal only. You can export your reports.</p>
      <button id="jrStart" type="button">Start journal</button>
    </div>
    <div id="jrActive" hidden>
     <p id="jrCounts"></p>
     <div id="jrEntry" class="jrGrid">
       <label>Station<select id="jrStation"></select></label>
       <label>Observation<select id="jrKind">
         <option value="arrival">Arrived on platform</option><option value="departure">Departed from platform</option>
         <option value="board">Station display</option><option value="announcement">Announced platform</option>
         <option value="change">Changed platform</option><option value="delay">Delay in minutes</option>
       </select></label>
       <label><span id="jrUnit">Platform</span><input id="jrValue" placeholder="e.g. 2A" maxlength="3" autocomplete="off"></label>
       <button id="jrAdd" type="button">Record now</button>
     </div>
     <div class="jrControls">
       <button id="jrPause" type="button">Pause</button>
       <button id="jrRetry" type="button" hidden>Retry upload</button>
       <button id="jrStop" type="button">Stop</button>
     </div>
     <p>Pause or stop to suspend recording and uploads. Use Delete to withdraw shared reports. Precise coordinates are never included in journal entries.</p>
    </div>
    <p id="jrMessage" role="status"></p>
    <div id="jrHistory"></div></div></details>`;
  const prefix = "railai-journal-v1:";
  const day = 86400000;
  let selected,
    session,
    lastResumed = 0,
    paused = false,
    sharing = false;
  const say = (s) => (id("jrMessage").textContent = s);
  const routeMatches = (s) =>
    s && s.train === selected?.trainNumber && s.start === selected?.startDate;
  const storable = (s) => {
    try {
      localStorage.setItem(prefix + s.key, JSON.stringify(s));
      return true;
    } catch {
      say("Browser storage unavailable. No new reports saved.");
      return false;
    }
  };
  function journals() {
    try {
      const result = [];
      for (const k of Object.keys(localStorage)) {
        if (!k.startsWith(prefix)) continue;
        let s;
        try {
          s = JSON.parse(localStorage.getItem(k));
        } catch {
          continue;
        }
        if (!s || prefix + s.key !== k || !Array.isArray(s.reports)) continue;
        if (s.expires <= Date.now()) localStorage.removeItem(k);
        else result.push(s);
      }
      return result;
    } catch {
      return [];
    }
  }
  function exportJournal(s) {
    const clean = { train: s.train, start: s.start, reports: s.reports };
    const link = node("a", "");
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(clean, null, 2)], { type: "application/json" }),
    );
    link.download = "RailAI-" + s.train + "-" + s.start + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  async function remove(s) {
    if (session?.key === s.key) stop();
    if (s.shared) {
      // Keep only the withdrawal receipt if the device is offline.
      if (
        !storable({
          key: s.key,
          shared: true,
          erase: true,
          reports: [],
          expires: s.expires,
        })
      )
        return;
      show();
      try {
        await call("withdraw", s.key, null, "DELETE");
      } catch {
        say(
          "Local reports removed. Reconnect to finish deleting the server copy.",
        );
        return;
      }
    }
    localStorage.removeItem(prefix + s.key);
    say("Journal deleted.");
    show();
  }
  function show() {
    id("jrSetup").hidden = !selected || !!session;
    id("jrActive").hidden = !session;
    id("jrRoute").textContent = selected
      ? "Train " + selected.trainNumber + " · " + selected.startDate
      : "Track a running train to start a journal.";
    id("jrFlag").textContent = !session
      ? "Optional"
      : paused
        ? "Paused"
        : session.shared
          ? "Sharing on"
          : "On device";
    id("jrEntry").hidden = paused;
    id("jrRetry").hidden =
      paused || !session?.shared || session.cursor >= session.reports.length;
    id("jrPause").textContent = paused ? "Resume" : "Pause";
    const counts = (s) =>
      s.reports.length +
      " recorded" +
      (s.shared ? " · " + s.sent + " received by RailAI" : " · on device");
    if (session)
      id("jrCounts").textContent =
        counts(session) + (session.automatic ? " · halt journal on" : "");
    const history = id("jrHistory");
    history.replaceChildren();
    for (const s of journals().reverse()) {
      const row = node("div", "");
      row.className = "jrControls";
      row.append(
        node(
          "span",
          s.erase
            ? "Waiting to delete"
            : s.train + " · " + s.start + " · " + counts(s),
        ),
      );
      if (!s.erase) {
        const link = node("button", "Export");
        link.onclick = () => exportJournal(s);
        row.append(link);
      }
      const erase = node("button", s.erase ? "Retry deletion" : "Delete");
      erase.onclick = () => {
        if (
          s.erase ||
          confirm("Delete this journal and withdraw all its shared reports?")
        )
          remove(s);
      };
      row.append(erase);
      history.append(row);
    }
  }
  function stop() {
    session = null;
    paused = false;
    for (const k of ["jrAuto", "jrShare"]) id(k).checked = false;
    id("jrValue").value = "";
    say(
      "Recording stopped. Saved journals remain available for export or deletion.",
    );
    show();
  }
  function expired() {
    if (
      session &&
      (Date.now() - session.created >= day || !routeMatches(session))
    )
      stop();
    return !session || paused;
  }
  const inflight = new Set();
  async function sync() {
    if (
      expired() ||
      !session.shared ||
      inflight.has(session.key) ||
      !navigator.onLine
    )
      return;
    const s = session;
    inflight.add(s.key);
    try {
      while (session === s && !expired() && s.cursor < s.reports.length) {
        const reports = s.reports.slice(s.cursor, s.cursor + 20);
        const response = await call("report", s.key, { reports });
        if (session !== s || !localStorage.getItem(prefix + s.key)) break;
        s.cursor += reports.length;
        s.sent = response.total;
        storable(s);
        say("Received for research. These reports are unverified.");
        show();
      }
    } catch (error) {
      if (session === s)
        say("Saved on device. Upload paused. " + error.message);
    } finally {
      inflight.delete(s.key);
    }
  }
  function add(entry) {
    if (expired()) return;
    if (session.reports.length >= 120) {
      say("Journal full. Stop and export your reports.");
      return;
    }
    if (!session.stations.includes(entry.station)) return;
    const next = { ...entry, at: new Date(entry.at).toISOString() };
    if (
      session.reports.some(
        (row) =>
          row.station === entry.station &&
          row.kind === entry.kind &&
          row.value === entry.value &&
          row.source === entry.source &&
          Math.abs(Date.parse(row.at) - Date.parse(next.at)) < 120000,
      )
    ) {
      say("This report was already recorded.");
      return;
    }
    session.reports.push(next);
    if (!storable(session)) {
      session.reports.pop();
      return;
    }
    show();
    say(
      session.shared ? "Report queued for sharing." : "Saved on this device.",
    );
    sync();
  }
  window.researchTrip = (data) => {
    const trip = data?.trip;
    if (
      selected &&
      (selected.trainNumber !== trip?.trainNumber ||
        selected.startDate !== trip?.startDate)
    ) {
      id("jrAuto").checked = false;
      id("jrShare").checked = false;
    }
    selected =
      trip &&
      !data.sample &&
      !data.offline &&
      trip.status === "running" &&
      trip.isLive &&
      trip.trackingMode === "real-time"
        ? trip
        : null;
    if (session && !routeMatches(session)) stop();
    if (!session && !selected) {
      id("jrAuto").checked = false;
      id("jrShare").checked = false;
    }
    show();
  };
  id("jrStart").onclick = async () => {
    if (session || !selected) return;
    if (!window.isSecureContext) {
      say("A secure connection is required.");
      return;
    }
    const trip = selected;
    const stops = trip.route.filter(
      (r) => r.isHalt && !["cancelled", "diverted"].includes(r.status),
    );
    if (!stops.length) {
      say("No eligible stations.");
      return;
    }
    const key = Array.from(crypto.getRandomValues(new Uint8Array(32)), (v) =>
      v.toString(16).padStart(2, "0"),
    ).join("");
    const created = Date.now();
    const scope = {
      train: trip.trainNumber,
      start: trip.startDate,
      consent: true,
      automatic: id("jrAuto").checked,
    };
    const s = {
      ...scope,
      key,
      created,
      expires: created + 7 * day,
      reports: [],
      cursor: 0,
      sent: 0,
      shared: sharing && id("jrShare").checked,
      stations: stops.map((r) => r.stationCode),
    };
    id("jrStart").disabled = true;
    try {
      if (s.shared) {
        const result = await call("start", key, scope);
        s.expires = result.expires * 1000;
      }
      if (!routeMatches(s) || !storable(s)) {
        if (s.shared) await call("withdraw", key, null, "DELETE");
        return;
      }
      lastResumed = Date.now();
      session = s;
      paused = false;
      id("jrStation").replaceChildren(
        ...stops.map(
          (r) =>
            new Option(r.stationName + " · " + r.stationCode, r.stationCode),
        ),
      );
      const suggested =
        stops.find((r) => r.status === "at-station") ||
        stops.find((r) => r.status === "upcoming");
      if (suggested) id("jrStation").value = suggested.stationCode;
      say(
        "Recording this journey for up to 24 hours. Changing trains or leaving the page stops recording.",
      );
      show();
    } catch (error) {
      say("Could not start. " + error.message);
    } finally {
      id("jrStart").disabled = false;
    }
  };
  id("jrPause").onclick = () => {
    paused = !paused;
    if (!paused) lastResumed = Date.now();
    say(paused ? "Paused." : "Recording resumed.");
    show();
    sync();
  };
  id("jrStop").onclick = stop;
  id("jrRetry").onclick = sync;
  id("jrKind").onchange = () => {
    const delay = id("jrKind").value === "delay";
    id("jrUnit").textContent = delay ? "Minutes late" : "Platform";
    id("jrValue").placeholder = delay ? "e.g. 15" : "e.g. 2A";
    id("jrValue").value = "";
  };
  id("jrAdd").onclick = () => {
    const source = id("jrKind").value,
      value = id("jrValue").value.trim().toUpperCase();
    const delay = source === "delay";
    if (
      delay
        ? !/^-?\d{1,3}$/.test(value) ||
          Number(value) < -60 ||
          Number(value) > 600
        : !/^([1-9]\d?[A-Z]?|[A-Z][1-9]\d?)$/.test(value)
    ) {
      say(
        delay
          ? "Use whole minutes between −60 and 600."
          : "Enter a platform such as 1 or 2A.",
      );
      return;
    }
    add({
      station: id("jrStation").value,
      kind: delay ? "delay" : "platform",
      source: delay ? "passenger" : source,
      value: delay ? Number(value) : value,
      at: Date.now(),
    });
    id("jrValue").value = "";
  };
  window.addEventListener("railai-halt", (e) => {
    if (expired() || !session.automatic) return;
    const { station, duration, at, kind } = e.detail || {},
      when = Date.parse(at);
    if (
      !Number.isFinite(when) ||
      when < lastResumed ||
      when + duration * 1000 > Date.now() + 1000 ||
      !Number.isFinite(duration) ||
      duration < 30 ||
      duration > 21600
    )
      return;
    if (!["scheduled", "extended", "unscheduled", "unknown"].includes(kind))
      return;
    add({
      station,
      kind: "halt",
      source: kind,
      value: Math.round(duration),
      at: when,
    });
  });
  window.addEventListener("storage", (e) => {
    if (session && (!e.key || e.key === prefix + session.key)) stop();
    show();
  });
  window.addEventListener("pagehide", () => {
    if (session) stop();
  });
  function online() {
    for (const s of journals()) if (s.erase) remove(s);
    sync();
  }
  window.addEventListener("online", online);
  setInterval(() => {
    if (session) expired();
  }, 30000);
  // Existing journal sync and withdrawals still run at startup. Only the
  // optional sharing controls need a capability check on first expansion.
  const journal = panel.querySelector("details");
  let checked = false;
  async function loadOptions() {
    if (!journal.open || checked || !navigator.onLine) return;
    checked = true;
    try {
      const config = await call("config", null, null, "GET");
      sharing = config.sharing === true;
      id("jrShareOpt").hidden = !sharing;
      if (sharing)
        id("jrMode").textContent =
          "Sharing is optional. Keep this browser’s journal to withdraw shared reports. Exported copies are yours to delete.";
    } catch {
      checked = false;
    }
  }
  journal.addEventListener("toggle", loadOptions);
  window.addEventListener("online", loadOptions);
  show();
  if (navigator.onLine) online();
})();
