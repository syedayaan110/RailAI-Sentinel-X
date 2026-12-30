"use strict";
const $ = (id) => document.getElementById(id);
const text = (id, value) => ($(id).textContent = value);
const elt = (tag, value, cls = "") => {
  const e = document.createElement(tag);
  e.textContent = value;
  e.className = cls;
  return e;
};
const zone = "Asia/Kolkata";
const clock = new Intl.DateTimeFormat("en-GB", {
  timeZone: zone,
  hour: "2-digit",
  minute: "2-digit",
});
const date = new Intl.DateTimeFormat("en-GB", {
  timeZone: zone,
  day: "numeric",
  month: "short",
});
const hhmm = (t) => (t ? clock.format(new Date(t)) : "—");
const day = (t) => date.format(new Date(t));
let board,
  query,
  busy = false,
  refreshAt = 0,
  storage;
let map,
  points,
  markers = new Map(),
  selected;
const mobile = matchMedia("(max-width:760px)");
const active = () => board && !board.sample && board.trip.status === "running";
const valid = () =>
  active() &&
  !board.offline &&
  board.learning.fresh &&
  Date.now() - Date.parse(board.trip.lastUpdatedAt) <= 900000;
const notice = (value) => {
  text("message", value);
  $("message").hidden = !value;
};

function tick() {
  if (document.hidden) return;
  text("clock", hhmm(Date.now()) + " IST");
  if (!board || board.sample) return;
  const t = board.trip;
  const live = valid();
  const status = {
    completed: "Completed",
    cancelled: "Cancelled",
    "not-started": "Not started",
  };
  text(
    "mode",
    board.offline
      ? "Saved trip"
      : status[t.status] ||
          (live
            ? "Live report"
            : t.trackingMode === "simulated"
              ? "Simulated"
              : t.isLive
                ? "Last report"
                : "Schedule only"),
  );
  $("mode").classList.toggle("live", live);
  const when = t.lastUpdatedAt;
  text(
    "stamp",
    (board.cached ? "Cached · " : "") +
      (when
        ? "Reported " + day(when) + " " + hhmm(when) + " IST"
        : "Checked " + hhmm(board.fetched) + " IST"),
  );
  if (active() && board.learning.fresh && !live) {
    board.learning.fresh = false;
    render();
  }
  if (
    $("auto").checked &&
    active() &&
    !busy &&
    !document.hidden &&
    Date.now() >= refreshAt
  )
    lookup(query, true);
}
setInterval(tick, 10000);
document.addEventListener("visibilitychange", tick);
tick();

function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem("railai-trains") || "{}") || {};
  } catch {
    return {};
  }
}
function updateSaved() {
  const yes = !!loadSaved()[board.trip.trainNumber];
  $("save").setAttribute("aria-pressed", yes);
  $("save").setAttribute(
    "aria-label",
    yes ? "Remove saved train" : "Save train",
  );
}
$("save").onclick = () => {
  const saved = loadSaved(),
    t = board.trip;
  if (saved[t.trainNumber]) delete saved[t.trainNumber];
  else saved[t.trainNumber] = t.trainName;
  try {
    localStorage.setItem("railai-trains", JSON.stringify(saved));
    updateSaved();
  } catch {
    notice("Could not save. Check your browser storage settings.");
  }
};
$("saved").onclick = () => {
  const list = $("savedList");
  list.replaceChildren();
  for (const [number, name] of Object.entries(loadSaved())) {
    const b = elt("button", number + " · " + name);
    b.onclick = () => {
      $("number").value = number;
      $("start").value = "";
      $("savedDialog").close();
      $("number").focus();
    };
    list.append(b);
  }
  if (!list.childElementCount)
    list.append(
      elt("p", "Tap the bookmark beside a train name to save it here."),
    );
  $("savedDialog").showModal();
};
$("close").onclick = () => $("savedDialog").close();

async function lookup(request, repeat = false) {
  if (busy) return;
  busy = true;
  $("lookup").setAttribute("aria-busy", "true");
  if (!repeat) $("auto").checked = false;
  notice("");
  $("track").disabled = $("refresh").disabled = true;
  $("trackLabel").textContent = "Checking…";
  try {
    const response = await fetch("/api/v7/live/track", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal: AbortSignal.timeout(25000),
    });
    const data = await response.json();
    if (!response.ok) {
      const msg =
        typeof data.detail === "string"
          ? data.detail
          : "Check the number and start date.";
      throw new Error(msg + " The previous view is unchanged.");
    }
    board = data;
    // Pin subsequent refreshes to this specific run, including after midnight.
    query = { number: data.trip.trainNumber, start: data.trip.startDate };
    refreshAt = Date.now() + 300000;
    if (!active()) $("auto").checked = false;
    render();
  } catch (err) {
    $("auto").checked = false;
    notice(
      err.message.includes("previous view")
        ? err.message
        : "Could not refresh. Check your connection and retry.",
    );
  } finally {
    busy = false;
    $("lookup").removeAttribute("aria-busy");
    $("track").disabled = $("refresh").disabled = false;
    $("trackLabel").textContent =
      document.documentElement.lang === "hi" ? "खोजें" : "Track train";
  }
}
$("lookup").onsubmit = (e) => {
  e.preventDefault();
  const n = $("number").value.trim().split(" ")[0];
  if (!/^[0-9]{5,6}$/.test(n)) {
    window.findService?.(true);
    return;
  }
  window.cancelSuggestions?.();
  $("suggest").hidden = true;
  lookup({ number: n, start: $("start").value || null });
};
$("refresh").onclick = () => lookup(query, true);

function switchTab(showMap) {
  $("board").classList.toggle("mapping", showMap);
  $("mapTab").setAttribute("aria-pressed", showMap);
  $("stopsTab").setAttribute("aria-pressed", !showMap);
  if (showMap) {
    ensureMap();
    fit();
  }
}
$("mapTab").onclick = () => switchTab(true);
$("stopsTab").onclick = () => switchTab(false);
mobile.addEventListener("change", () => {
  ensureMap();
  fit();
});

function arrival(stop) {
  const dep = !stop.scheduledArrival && stop.scheduledDeparture;
  const actual = dep ? stop.actualDeparture : stop.actualArrival;
  if (
    stop.status === "cancelled" ||
    stop.status === "diverted" ||
    board.trip.status === "cancelled"
  )
    return [null, "Skipped"];
  if (stop.provenance === "observed" && actual)
    return [actual, board.sample ? "Sample" : "Reported"];
  if (valid() && stop.forecast && Date.parse(stop.forecast.eta) > Date.now())
    return [stop.forecast.eta, stop.forecast.adjusted ? "RailAI" : "Estimate"];
  if (
    stop.status === "upcoming" &&
    !board.sample &&
    Date.parse(actual) <= Date.now()
  )
    return [null, "Pending"];
  if (stop.provenance === "predicted" && actual)
    return [
      actual,
      board.sample ? "Estimate" : valid() ? "Provider" : "Prior est.",
    ];
  return [null, ""];
}
function timeCell(time, kind) {
  const box = elt("span", hhmm(time));
  if (time && day(time) !== day(board.trip.startDate))
    box.append(elt("small", day(time)));
  if (kind) box.append(elt("small", kind));
  return box;
}
function coordinates(s) {
  return s &&
    Number.isFinite(s.lat) &&
    Number.isFinite(s.lng) &&
    Math.abs(s.lat) <= 90 &&
    Math.abs(s.lng) <= 180
    ? [s.lat, s.lng]
    : null;
}
function render() {
  const { trip: t, sample, learning: m } = board;
  const stops = t.route.filter((s) => s.isHalt);
  const next =
    t.status === "running" ? stops.find((s) => s.status === "upcoming") : null;
  const here = t.currentLocation;
  const loc = here?.stationName || here?.stationCode;
  const delay = t.delayMinutes ?? here?.delayMinutes;
  $("board").hidden = false;
  $("refresh").hidden = !!sample;
  $("autoBox").hidden = !active();
  text("badge", t.trainNumber);
  text("name", t.trainName);
  text(
    "endpoints",
    [
      stops.length
        ? stops[0].stationName + " → " + stops.at(-1).stationName
        : "Route unavailable",
      sample
        ? "Sample journey"
        : day(t.startDate) + " " + t.startDate.slice(0, 4),
    ].join("  ·  "),
  );
  if (sample) {
    $("mode").classList.remove("live");
    text("mode", "Sample data");
    text("stamp", "Search above for a live trip");
  } else tick();
  updateSaved();
  text(
    "where",
    t.status === "running" && loc
      ? (here.status === "departed" ? "Past " : "") + loc
      : "—",
  );
  text(
    "late",
    delay == null || t.status !== "running"
      ? "—"
      : delay === 0
        ? "On time"
        : Math.abs(delay) + " min " + (delay > 0 ? "late" : "early"),
  );
  $("late").className = delay > 0 ? "late" : "good";
  text("next", next?.stationName || "—");
  const eta = next && (sample || valid()) && arrival(next)[0];
  text(
    "eta",
    eta
      ? hhmm(eta) + (day(eta) === day(t.startDate) ? " IST" : " · " + day(eta))
      : "—",
  );
  const alerts = (t.exceptions || []).map((e) => e.message);
  if (active() && !valid())
    alerts.unshift(
      "No fresh real-time signal. Times and position may be estimated or outdated.",
    );
  text("alerts", alerts.join(" "));
  text("count", stops.length + " halts");
  const list = $("stations");
  const rows = document.createDocumentFragment();
  const end = stops.at(-1)?.distance;
  stops.forEach((s) => {
    const past = ["at-station", "departed"].includes(s.status);
    const row = elt(
      "button",
      "",
      "stop " + (s === next ? "next" : past ? "past" : ""),
    );
    const station = elt("span", "");
    station.append(
      elt("strong", s.stationName),
      elt(
        "small",
        [
          s.stationCode,
          s.distance != null ? Math.round(s.distance) + " km" : "",
          s === next ? "Next halt" : "",
        ]
          .filter(Boolean)
          .join(" · "),
        s === next ? "good" : "",
      ),
    );
    const prediction = arrival(s);
    row.append(
      station,
      timeCell(s.scheduledArrival || s.scheduledDeparture),
      timeCell(...prediction),
      elt("span", s.platform || "—"),
    );
    const scheduled = s.scheduledArrival || s.scheduledDeparture;
    const when = prediction[0];
    const more = [];
    if (when && scheduled) {
      const minutes = Math.round(
        (Date.parse(when) - Date.parse(scheduled)) / 60000,
      );
      more.push(
        minutes === 0
          ? "On time"
          : Math.abs(minutes) + " min " + (minutes > 0 ? "late" : "early"),
      );
    }
    if (s.scheduledArrival && s.scheduledDeparture)
      more.push(
        Math.round(
          (Date.parse(s.scheduledDeparture) - Date.parse(s.scheduledArrival)) /
            60000,
        ) + " min stop",
      );
    if (end != null && s.distance != null)
      more.push(Math.round(end - s.distance) + " km left");
    if (more.length) station.append(elt("small", more.join(" · ")));
    row.onclick = () => select(s, row);
    rows.append(row);
  });
  list.replaceChildren(rows);
  if (!stops.length)
    list.append(elt("p", "No station timeline supplied.", "note"));
  const first = list.children[Math.max(0, stops.indexOf(next) - 1)];
  list.scrollTop = first
    ? first.offsetTop - list.firstElementChild.offsetTop
    : 0;
  const f = next?.forecast;
  text(
    "forecast",
    sample
      ? "This sample illustrates estimated arrivals. Track a train to see its latest forecast."
      : !valid() || !f || Date.parse(f.eta) <= Date.now()
        ? "Waiting for a fresh report and an upcoming arrival time."
        : next.stationName +
          " · " +
          hhmm(f.eta) +
          " IST. " +
          (f.adjusted
            ? "Learned correction applied to " +
              f.method +
              " baseline (" +
              hhmm(f.baseline) +
              ")."
            : f.method + " baseline. Learning in the background."),
  );
  const stats = m
    ? m.count +
      " arrivals checked. " +
      (m.count
        ? "Mean absolute error before correction " +
          m.baseline_mae +
          " min, candidate " +
          m.candidate_mae +
          " min. "
        : "")
    : "";
  text(
    "learning",
    stats +
      (m?.recent_count
        ? "Last " +
          m.recent_count +
          " observed stops · baseline " +
          m.recent_baseline_mae +
          " min, candidate " +
          m.recent_candidate_mae +
          " min. "
        : "") +
      "A correction needs at least 20 recent checks and lower average error both overall and over the latest 50 checks. " +
      (storage === "temporary"
        ? "Learning on this instance can reset when the server restarts."
        : ""),
  );
  ensureMap();
  window.onboardTrip?.(board);
  window.researchTrip?.(board);
  window.journeyChanged?.(board);
}
let mapDraw = 0;
async function ensureMap() {
  if (!board || (mobile.matches && !$("board").classList.contains("mapping")))
    return;
  const drawId = ++mapDraw;
  if (!window.L) {
    text("map", "Loading route map…");
    await window.railClient.loadMaps();
  }
  if (drawId !== mapDraw || !board) return;
  const t = board.trip;
  draw(
    t.route.filter((s) => s.isHalt),
    t.status === "running" ? t.currentLocation : null,
  );
}
function fit() {
  if (map && points.length && $("map").offsetWidth) {
    map.invalidateSize();
    map.fitBounds(points, { padding: [38, 36], maxZoom: 12, animate: false });
  }
}
$("fit").onclick = fit;
function select(stop, row) {
  selected?.classList.remove("selected");
  selected = row;
  row.classList.add("selected");
  if (mobile.matches) switchTab(true);
  const marker = markers.get(stop.sequence);
  if (marker) {
    map.setView(marker.getLatLng(), Math.max(9, map.getZoom()), {
      animate: false,
    });
    marker.openPopup();
  } else
    text(
      "position",
      stop.stationName +
        (coordinates(stop)
          ? " · " + coordinates(stop).join(", ")
          : " · No coordinates reported"),
    );
}
function draw(stops, here) {
  if (map) map.remove();
  map = null;
  markers.clear();
  const box = $("map");
  box.replaceChildren();
  const visible = stops.filter(coordinates);
  const pos = coordinates(here?.coordinates);
  points = visible.map(coordinates);
  if (pos) points.push(pos);
  const geometry = board.trip.geometry?.coordinates;
  const track =
    geometry?.length > 1
      ? geometry
      : visible
          .filter((s) => !["diverted", "cancelled"].includes(s.status))
          .map(coordinates);
  const caption =
    (!pos
      ? "Train position unavailable"
      : (board.sample
          ? "Sample position"
          : valid()
            ? "RailRadar position"
            : "Last or simulated position") +
        (here.speedKmh != null
          ? " · " + Math.round(here.speedKmh) + " km/h"
          : "")) + (!geometry?.length ? " · Schematic route" : "");
  text("position", caption);
  if (!points.length && track.length) points = track;
  $("fit").disabled = !points.length || !window.L;
  if (!points.length) {
    box.append(elt("p", "No map coordinates in this report."));
    return;
  }
  if (!window.L) {
    box.append(
      elt(
        "p",
        "Map library unavailable. Select a station in the timeline to see its coordinates.",
      ),
    );
    return;
  }
  map = L.map(box, {
    scrollWheelZoom: false,
    zoomControl: false,
    attributionControl: false,
    zoomSnap: 0.25,
  });
  L.control.attribution({ prefix: false }).addTo(map);
  L.control.zoom({ position: "bottomright" }).addTo(map);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution:
      '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  if (track.length > 1) {
    L.polyline(track, { color: "white", weight: 8 }).addTo(map);
    L.polyline(track, { color: "#047b73", weight: 5 }).addTo(map);
  }
  visible.forEach((s, i) => {
    const marker = L.circleMarker(coordinates(s), {
      radius: 6,
      color: "#00685e",
      weight: 3,
      fillColor: "#fff",
      fillOpacity: 1,
    }).addTo(map);
    const popup = elt("div", s.stationName + " (" + s.stationCode + ")");
    const [time, kind] = arrival(s);
    popup.append(
      elt(
        "small",
        kind + " " + hhmm(time) + (s.platform ? " · PF " + s.platform : ""),
      ),
    );
    marker.bindPopup(popup);
    const end = i === 0 || i === visible.length - 1;
    if (end || visible.length <= 14)
      marker.bindTooltip(elt("span", s.stationName), {
        permanent: end,
        direction: i === 0 ? "left" : "right",
        offset: [i === 0 ? -6 : 6, 0],
      });
    marker.on("click", () => {
      text(
        "position",
        s.stationName +
          " · " +
          (s.distance == null
            ? s.stationCode
            : Math.round(s.distance) + " km from origin"),
      );
    });
    markers.set(s.sequence, marker);
  });
  if (pos) {
    const icon = L.divIcon({
      html: '<svg><use href="#train"/></svg>',
      className: "trainMarker",
      iconSize: [36, 36],
    });
    L.marker(pos, { icon, title: "Train position" })
      .addTo(map)
      .bindPopup(elt("div", caption));
  }
  $("fit").onclick = () => {
    text("position", caption);
    fit();
  };
  fit();
}
async function init() {
  const configRequest = fetch("/api/v7/live/config", { cache: "no-store" })
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null);
  try {
    const data = await fetch("/tracker/sample.json").then((r) => r.json());
    if (!board) {
      board = data;
      render();
    }
  } catch {
    if (!board) notice("Sample unavailable. Search by train number above.");
  }
  const config = await configRequest;
  if (config) {
    storage = config.storage;
    if (!config.configured && board?.sample)
      text("stamp", "Live service awaiting API key");
  }
}
init();
