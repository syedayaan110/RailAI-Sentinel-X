"use strict";

// Rebuild from the bundled fixture for each step so rewinding cannot retain later observations.
function sampleAt(data, index) {
  if (!data?.sample || !Number.isInteger(index) || !data.trip.route[index])
    throw new RangeError("Expected a stop in the sample journey.");
  const route = data.trip.route.map((stop, i) => ({
    ...stop,
    status: i > index ? "upcoming" : i === index ? "at-station" : "departed",
    provenance: i > index ? "predicted" : "observed",
  }));
  const s = route[index];
  const actual = s.actualArrival || s.actualDeparture;
  const due = s.scheduledArrival || s.scheduledDeparture;
  return {
    sample: true,
    trip: {
      ...data.trip,
      route,
      status: index === route.length - 1 ? "completed" : "running",
      currentLocation: {
        stationCode: s.stationCode,
        stationName: s.stationName,
        status: s.status,
        coordinates: { lat: s.lat, lng: s.lng },
      },
      delayMinutes: Math.round((Date.parse(actual) - Date.parse(due)) / 60000),
    },
  };
}

function stopState(trip, stops, index) {
  const stop = stops[index];
  if (!stop) return null;
  if (
    trip.status === "cancelled" ||
    ["diverted", "cancelled"].includes(stop.status)
  )
    return { kind: "skipped" };
  if (stop.status === "departed") return { kind: "passed" };
  if (stop.status === "at-station") return { kind: "here" };
  if (trip.status === "completed" || stop.status !== "upcoming")
    return { kind: "unknown" };
  const before = stops
    .slice(0, index)
    .filter((s) => s.status === "upcoming").length;
  return { kind: "ahead", before };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { sampleAt, stopState };
} else {
  window.tripTools = (() => {
    const picker = $("myStop");
    const play = $("playDemo");
    const local = (en, hi) =>
      document.documentElement.lang === "hi" ? hi : en;
    const stopKey = (s) => s.sequence + "/" + s.stationCode;
    let fixture,
      cursor = 0,
      timer,
      run,
      rows = [],
      progress,
      currentTrip,
      target;
    function playbackControls() {
      if (!board?.sample) return;
      const end = cursor === rows.length - 1;
      text(
        "playLabel",
        timer
          ? local("Pause", "रोकें")
          : end
            ? local("Replay", "फिर देखें")
            : local("Play demo", "डेमो चलाएँ"),
      );
      play
        .querySelector("use")
        .setAttribute("href", timer ? "#pauseIcon" : "#playIcon");
      text(
        "demoCount",
        local("Stop ", "स्टेशन ") + (cursor + 1) + " / " + rows.length,
      );
      $("stepBack").disabled = cursor === 0;
      $("stepForward").disabled = end;
    }
    function pause() {
      clearInterval(timer);
      timer = undefined;
      playbackControls();
    }
    function step(to) {
      if (!board?.sample || busy || !fixture || document.hidden) return pause();
      if (to === rows.length - 1) pause();
      board = sampleAt(fixture, to);
      render();
    }
    play.onclick = () => {
      if (timer) return pause();
      if (busy || !board?.sample) return;
      timer = setInterval(() => step(cursor + 1), 3200);
      step((cursor + 1) % rows.length);
    };
    $("stepBack").onclick = () => {
      pause();
      step(cursor - 1);
    };
    $("stepForward").onclick = () => {
      pause();
      step(cursor + 1);
    };
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) pause();
    });
    window.addEventListener("pagehide", pause);
    for (const id of [
      "lookup",
      "findStop",
      "stations",
      "map",
      "diagram",
      "myStop",
      "goalHistory",
      "journeyFacts",
    ]) {
      $(id).addEventListener("focusin", pause);
      $(id).addEventListener("pointerdown", pause);
    }
    // A destination belongs only to this open train and service date. Never include it in a share.
    function updateDestination() {
      const index = picker.selectedIndex - 1;
      const stop = rows[index];
      $("destination").hidden = !stop;
      $("goalMark").hidden = !stop || !progress;
      const nextTarget = stop ? $("stations").children[index] : null;
      if (target !== nextTarget) {
        target?.classList.remove("goal");
        target = nextTarget;
        target?.classList.add("goal");
      }
      $("goalHint").hidden = !!stop || !!board.sample;
      if (!stop) return;
      if (progress)
        $("goalMark").style.left = progress.positions[index] * 100 + "%";
      text("goalCode", local("My stop", "मेरा स्टेशन") + " · " + stop.stationCode);
      text("goalName", stop.stationName);
      const state = stopState(board.trip, rows, index);
      const skipped = state.kind === "skipped";
      const fresh = !!board.sample || valid();
      const due = stop.scheduledArrival || stop.scheduledDeparture;
      const [when] = arrival(stop);
      const shown = fresh || stop.provenance === "observed" ? when : null;
      const time = shown || due;
      let status = {
        skipped: local("Stop skipped", "यहाँ नहीं रुकेगी"),
        here: local("Reached your stop", "आपका स्टेशन आ गया"),
        passed: local("Stop passed", "स्टेशन निकल गया"),
        unknown: local("Status unavailable", "स्थिति उपलब्ध नहीं"),
      }[state.kind];
      if (state.kind === "ahead") {
        const n = state.before;
        status = !fresh
          ? board.trip.status === "not-started"
            ? local("Train has not started", "ट्रेन शुरू नहीं हुई")
            : local("Check latest report", "नई रिपोर्ट देखें")
          : n
            ? local(
                n + " " + (n === 1 ? "stop" : "stops") + " before yours",
                "पहले " + n + " स्टेशन",
              )
            : local("Your stop is next", "अगला स्टेशन आपका है");
      }
      const label = !shown
        ? local("Scheduled", "निर्धारित")
        : stop.provenance === "observed"
          ? !stop.scheduledArrival
            ? local("Departed", "प्रस्थान")
            : local("Arrived", "आगमन")
          : local("Expected", "अनुमानित");
      const clockText = time
        ? hhmm(time) +
          (day(time) !== day(board.trip.startDate) ? " · " + day(time) : "") +
          " IST"
        : "";
      const detail = [status];
      const platform = platformAt(stop);
      if (platform) detail.push("PF " + platform);
      if (shown && due && state.kind === "ahead") {
        const delta = Math.round((Date.parse(shown) - Date.parse(due)) / 60000);
        if (Number.isFinite(delta))
          detail.push(
            delta === 0
              ? local("On time", "समय पर")
              : Math.abs(delta) +
                  (delta > 0
                    ? local(" min late", " मिनट देरी")
                    : local(" min early", " मिनट पहले")),
          );
      }
      if (board.sample) detail.unshift(local("Demo", "डेमो"));
      else if (board.offline) detail.unshift(local("Saved", "सहेजा गया"));
      text(
        "goalTime",
        skipped || !clockText
          ? local("Arrival unavailable", "आगमन उपलब्ध नहीं")
          : label + " " + clockText,
      );
      text("goalState", detail.join(" · "));
      $("destination").classList.toggle(
        "approaching",
        fresh && (state.kind === "here" || state.before === 0),
      );
      $("goalHistory").hidden = !window.stopHistory?.(stop.stationCode, false);
    }
    function update(stops, nextProgress) {
      const t = board.trip;
      currentTrip = t;
      const key = [t.trainNumber, t.startDate, !!board.sample].join("/");
      const sameRun = run === key;
      const previous = sameRun ? picker.value : "";
      run = key;
      progress = nextProgress;
      rows = stops;
      if (board.sample) {
        fixture ??= board;
        cursor = stops.findLastIndex((s) =>
          ["at-station", "departed"].includes(s.status),
        );
      } else pause();
      $("demo").hidden = !board.sample;
      $("tripActions").hidden = stops.length < 2;
      const keys = stops.map(stopKey);
      if (
        !sameRun ||
        keys.length + 1 !== picker.options.length ||
        keys.some((k, i) => picker.options[i + 1].value !== k)
      ) {
        picker.replaceChildren(
          new Option("My stop", ""),
          ...stops.map(
            (s, i) =>
              new Option(s.stationName + " · " + s.stationCode, keys[i]),
          ),
        );
      }
      picker.value = keys.includes(previous) ? previous : "";
      translate();
    }
    function translate() {
      picker.options[0].text = local("My stop", "मेरा स्टेशन");
      picker.setAttribute("aria-label", picker.options[0].text);
      if (!board || !run) return;
      playbackControls();
      updateDestination();
    }
    function changeStop() {
      updateDestination();
      window.railAsk?.destinationChanged();
    }
    picker.onchange = changeStop;
    $("goalHistory").onclick = () => {
      const s = rows.find((s) => stopKey(s) === picker.value);
      if (s) window.stopHistory?.(s.stationCode, true);
    };
    $("clearGoal").onclick = () => {
      picker.value = "";
      changeStop();
      picker.focus();
    };
    return Object.freeze({
      pause,
      update,
      translate,
      updateDestination,
      tick: () => {
        if (target && !board?.sample && currentTrip === board.trip)
          updateDestination();
      },
    });
  })();
  if (board) {
    const { stops, progress } = railFacts.analyze(board.trip);
    window.tripTools.update(stops, progress);
  }
}
