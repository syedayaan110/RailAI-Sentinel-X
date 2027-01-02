"use strict";
(() => {
  const input = $("question"),
    root = $("ask"),
    panel = $("askPanel");
  const hi = () => document.documentElement.lang === "hi";
  const say = (en, hindi) => (hi() ? hindi : en);
  const topics = {
    overview: ["Summary", "सारांश"],
    location: ["Location", "स्थान"],
    timing: ["Arrival", "आगमन"],
    delay: ["Delay", "देरी"],
    progress: ["Progress", "दूरी बाकी"],
    dwell: ["Halt time", "ठहराव"],
    platform: ["Platform", "प्लेटफ़ॉर्म"],
    route: ["Stops", "स्टेशन"],
    speed: ["Speed", "गति"],
    history: ["History", "इतिहास"],
    service: ["Running days", "चलने के दिन"],
    coaches: ["Coaches", "कोच"],
  };
  const { delayText, segmentText, remainingText, duration } =
    window.railJourney;
  const stationTopics = new Set([
    "history",
    "timing",
    "platform",
    "dwell",
    "delay",
    "progress",
  ]);
  const synth = window.speechSynthesis;
  let requestId = 0,
    active,
    pending,
    controller,
    listening,
    speaking,
    utterance,
    speechText = "",
    lastRun,
    failedTrain;
  const overview = () => ({ intent: "overview", station: "" });
  const stopSpeech = () => {
    if (speaking) {
      speaking = false;
      utterance = null;
      synth.cancel();
    }
    text("hearText", say("Listen", "सुनें"));
    $("hear").setAttribute("aria-pressed", "false");
  };
  function speak() {
    if (speaking) {
      stopSpeech();
      return;
    }
    if (!speechText) return;
    if (!synth || !window.SpeechSynthesisUtterance) {
      text(
        "voiceStatus",
        say(
          "Read aloud is unavailable in this browser.",
          "यह ब्राउज़र आवाज़ में जवाब नहीं सुना सकता।",
        ),
      );
      return;
    }
    const readable = speechText
      .replace(/\b(\d{5,6})\b/g, (n) => n.split("").join(" "))
      .replaceAll(" → ", say(" to ", " से "));
    // Short chunks avoid the utterance length limit on mobile speech engines.
    const chunks = readable.match(/.{1,185}(?:\s|$)/gu) || [readable];
    const id = requestId;
    speaking = true;
    text("hearText", say("Stop", "रोकें"));
    $("hear").setAttribute("aria-pressed", "true");
    function next() {
      if (!speaking || id !== requestId) return;
      const line = chunks.shift();
      if (!line) {
        stopSpeech();
        return;
      }
      const voice = new SpeechSynthesisUtterance(line);
      utterance = voice;
      voice.lang = hi() ? "hi-IN" : "en-IN";
      voice.rate = 0.98;
      voice.onend = () => {
        if (utterance === voice) next();
      };
      voice.onerror = () => {
        if (utterance !== voice) return;
        stopSpeech();
        text(
          "voiceStatus",
          say(
            "Audio could not start. Try Listen or read the answer here.",
            "आवाज़ उपलब्ध नहीं है। जवाब नीचे पढ़ें।",
          ),
        );
      };
      try {
        synth.speak(voice);
      } catch {
        voice.onerror();
      }
    }
    next();
  }
  $("hear").onclick = speak;
  function stopMic() {
    const mic = listening;
    listening = null;
    $("talk").setAttribute("aria-pressed", "false");
    if (mic) mic.abort?.();
  }
  function reset() {
    ++requestId;
    stopSpeech();
    stopMic();
    controller?.abort();
    controller = null;
    $("voiceNote").hidden = true;
    $("askForm").removeAttribute("aria-busy");
    speechText = "";
    $("choices").replaceChildren();
    $("topics").replaceChildren();
    $("hear").hidden = true;
    text("voiceStatus", "");
    active = null;
    return requestId;
  }
  function display(source, lines, read = false) {
    panel.hidden = false;
    text("askSource", source);
    $("answer").replaceChildren(
      ...lines.filter(Boolean).map((s) => elt("p", s)),
    );
    $("answer").scrollTop = 0;
    speechText = read ? [source, ...lines].filter(Boolean).join(". ") : "";
    $("hear").hidden = !speechText;
  }
  function info(message) {
    display(say("Ask RailAI", "RailAI से पूछें"), [message]);
  }
  function wait(message) {
    $("askForm").setAttribute("aria-busy", "true");
    info(message);
  }
  function showPanel() {
    if (
      root.getBoundingClientRect().top < 96 ||
      root.getBoundingClientRect().bottom > innerHeight
    )
      root.scrollIntoView({
        block: "start",
        behavior: animateOK() ? "smooth" : "instant",
      });
  }
  function close() {
    reset();
    panel.hidden = true;
    input.value = "";
    input.focus({ preventScroll: true });
  }
  $("askClose").onclick = close;
  root.addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
  });
  function button(parent, label, fn) {
    const b = elt("button", label);
    b.type = "button";
    b.onclick = fn;
    parent.append(b);
    return b;
  }
  function stamp(data) {
    const t = data.trip;
    const source = data.sample
      ? say("Sample only", "सिर्फ़ उदाहरण")
      : data.offline
        ? say("Saved report", "सहेजी हुई रिपोर्ट")
        : t.trackingMode === "simulated"
          ? say("Simulated", "अनुकरण")
          : valid()
            ? say("Live report", "लाइव रिपोर्ट")
            : t.status === "not-started"
              ? say("Not started", "शुरू नहीं हुई")
              : t.status === "completed"
                ? say("Completed", "यात्रा पूरी")
                : t.status === "cancelled"
                  ? say("Cancelled", "रद्द")
                  : say("Last report", "पिछली रिपोर्ट");
    const at = t.lastUpdatedAt || data.fetched;
    return [
      source,
      t.trainNumber,
      !data.sample && at ? day(at) + " · " + hhmm(at) + " IST" : "",
      !data.sample && !data.offline ? "RailRadar" : "",
    ]
      .filter(Boolean)
      .join(" · ");
  }
  const time = localTime;
  function lateness(n) {
    if (!Number.isFinite(n))
      return say("Delay unavailable", "देरी की जानकारी नहीं है");
    if (!n) return say("On time", "समय पर");
    return (
      Math.abs(n) +
      (n < 0 ? say(" min early", " मिनट पहले") : say(" min late", " मिनट देरी से"))
    );
  }
  function stopInfo(s) {
    if (!s) return say("No upcoming stop is confirmed.", "अगला स्टेशन तय नहीं है।");
    if (railFacts.skipped(s) || board.trip.status === "cancelled")
      return (
        s.stationName + say(" · This stop is skipped.", " · यहाँ नहीं रुकेगी।")
      );
    const due = s.scheduledArrival || s.scheduledDeparture;
    const [actual, kind] = arrival(s);
    const label = railFacts.observed(s)
      ? s.scheduledArrival
        ? say("arrived", "आगमन")
        : say("departed", "प्रस्थान")
      : say("expected", "अनुमानित");
    const pf = platformAt(s);
    const delta = railFacts.minutes(due, actual);
    return (
      [
        s.stationName,
        due ? say("scheduled ", "निर्धारित ") + time(due) : "",
        actual
          ? label + " " + time(actual)
          : say("no confirmed update", "नई पुष्टि नहीं"),
        delta !== null ? lateness(delta) : "",
        kind === "RailAI"
          ? say("RailAI estimate", "RailAI अनुमान")
          : kind === "Estimate" && !board.sample
            ? say("Based on current delay", "वर्तमान देरी पर आधारित")
            : "",
        pf ? say("platform ", "प्लेटफ़ॉर्म ") + pf : "",
      ]
        .filter(Boolean)
        .join(" · ") + "."
    );
  }
  function departure(s) {
    if (
      !s ||
      !s.scheduledArrival ||
      railFacts.skipped(s) ||
      board.trip.status === "cancelled"
    )
      return "";
    const actual =
      railFacts.observed(s) && s.status === "departed"
        ? s.actualDeparture
        : null;
    const halt = railFacts.dwell(s);
    const dwell = railFacts.minutes(s.actualArrival, actual);
    const [eta] = arrival(s);
    const missed =
      eta &&
      s.status === "upcoming" &&
      Date.parse(eta) >= Date.parse(s.scheduledDeparture);
    return [
      s.scheduledDeparture
        ? say("Scheduled departure ", "निर्धारित प्रस्थान ") +
          time(s.scheduledDeparture)
        : "",
      halt !== null
        ? say("Planned halt ", "निर्धारित ठहराव ") + duration(halt)
        : "",
      actual ? say("Departed ", "प्रस्थान ") + time(actual) : "",
      dwell !== null && dwell >= 0
        ? say("Recorded halt ", "दर्ज ठहराव ") + duration(dwell)
        : "",
      missed
        ? say(
            "The arrival estimate has reached or passed the scheduled departure. Check for a new departure time.",
            "अनुमानित आगमन तक प्रस्थान का निर्धारित समय हो जाएगा। नया समय जाँचें।",
          )
        : "",
    ]
      .filter(Boolean)
      .join(" · ");
  }
  function serviceInfo(service, first, last) {
    const days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
    const weekdays = ["सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि"];
    const reported = (service?.runDays || []).map((d) => d.toLowerCase());
    const runs = days.filter((d) => reported.includes(d));
    const length = railFacts.minutes(
      first?.scheduledDeparture,
      last?.scheduledArrival,
    );
    const frequency =
      runs.length === 7
        ? say("Daily", "प्रतिदिन")
        : runs
            .map((d) =>
              say(d[0].toUpperCase() + d.slice(1), weekdays[days.indexOf(d)]),
            )
            .join(", ");
    return [
      service?.type,
      frequency,
      length > 0 ? duration(length) + say(" scheduled", " निर्धारित") : "",
      service?.returnTrain
        ? say("Return train ", "वापसी की ट्रेन ") + service.returnTrain
        : "",
    ]
      .filter(Boolean)
      .join(" · ");
  }

  function describe(q, readAloud = false) {
    if (!board)
      return info(
        say(
          "Enter a train name or number first.",
          "पहले ट्रेन का नाम या नंबर डालें।",
        ),
      );
    const id = reset();
    failedTrain = null;
    active = q;
    const data = board,
      t = data.trip;
    lastRun = [t.trainNumber, t.startDate, !!data.sample].join("/");
    const facts = railFacts.analyze(t);
    const { stops, first, last, next } = facts;
    const mine = stops.find(
      (s) => s.sequence + "/" + s.stationCode === $("myStop").value,
    );
    const asked = q.station ? railQuestions.station(stops, q.station) : null;
    const focus = { next, last, first, mine }[q.focus];
    const target = asked || (q.focus ? focus : mine || next || last);
    const fresh = !!data.sample || valid();
    const running = t.status === "running";
    const place =
      t.currentLocation?.stationName || t.currentLocation?.stationCode;
    const n = t.delayMinutes ?? t.currentLocation?.delayMinutes;
    const speed = t.currentLocation?.speedKmh;
    const at =
      place && running
        ? (t.currentLocation.status === "departed"
            ? say("Past ", "पार किया ")
            : say("Last location · ", "पिछला स्थान · ")) + place
        : "";
    const status = running
      ? [
          at,
          lateness(n),
          fresh && Number.isFinite(speed)
            ? Math.round(speed) + say(" km/h", " किमी/घंटा")
            : "",
        ]
          .filter(Boolean)
          .join(" · ")
      : t.status === "not-started"
        ? say("This train has not started.", "ट्रेन अभी शुरू नहीं हुई है।")
        : t.status === "completed"
          ? say("This journey has ended.", "यात्रा पूरी हो गई है।")
          : t.status === "cancelled"
            ? say("This service is cancelled.", "यह ट्रेन रद्द है।")
            : say("No running update.", "लाइव जानकारी नहीं है।");
    const lines = [];
    const name = t.trainName + (data.sample ? "" : " · " + t.startDate);
    const distance = facts.full?.km ? facts.full.km + say(" km", " किमी") : "";
    const details = serviceInfo(t.train, first, last);
    const route = [
      first && last ? first.stationName + " → " + last.stationName : "",
      stops.length + say(" stops", " स्टेशन"),
      distance,
    ]
      .filter(Boolean)
      .join(" · ");
    if (running && !fresh)
      lines.push(
        say(
          "No fresh position. Any reported location or delay may be out of date.",
          "ताज़ा रिपोर्ट नहीं है। पिछली जानकारी पुरानी हो सकती है।",
        ),
      );
    if (q.intent === "section") {
      const [from, to] = q.leg.map((s) => railQuestions.station(stops, s));
      lines.push(name);
      if (t.status === "cancelled") lines.push(status);
      else if (!from || !to)
        lines.push(
          say(
            "I couldn't identify both stops on this route. Try their station codes.",
            "दोनों स्टेशन नहीं मिले। स्टेशन कोड डालें।",
          ),
        );
      else
        lines.push(
          from.stationName + " → " + to.stationName,
          segmentText(stops, from, to).join(" · "),
        );
    } else if (q.station && !asked) {
      lines.push(
        say(
          "I couldn't match that station to a single stop on this route. Choose My stop or try its station code.",
          "स्टेशन की पहचान नहीं हुई। मेरा स्टेशन चुनें या स्टेशन कोड लिखें।",
        ),
      );
    } else if (q.focus === "mine" && !mine) {
      lines.push(
        say(
          "Select My stop first, or ask with a station name.",
          "पहले मेरा स्टेशन चुनें या स्टेशन का नाम लिखें।",
        ),
      );
    } else if (q.intent === "progress") {
      lines.push(name, route, status);
      if (running && fresh) lines.push(remainingText(facts, asked || focus));
      else if (running)
        lines.push(
          say(
            "Distance remaining needs a recent report.",
            "दूरी के लिए ताज़ा जानकारी चाहिए।",
          ),
        );
    } else if (q.intent === "service") {
      lines.push(name, route, details);
      if (q.weekday && t.train?.runDays?.length) {
        const runs = t.train.runDays.some((d) => d.toLowerCase() === q.weekday);
        lines.push(
          q.weekday.toUpperCase() +
            (runs
              ? say(" · Scheduled to run.", " · चलने का निर्धारित दिन है।")
              : say(
                  " · Not a scheduled running day.",
                  " · चलने का निर्धारित दिन नहीं है।",
                )),
        );
      }
      if (!t.train?.runDays?.length)
        lines.push(
          say(
            "Running days were not reported.",
            "चलने के दिनों की जानकारी नहीं मिली।",
          ),
        );
      if (!t.train?.returnTrain && /return|वापसी/.test(q.prompt || ""))
        lines.push(
          say(
            "No return train was reported.",
            "वापसी की ट्रेन की जानकारी नहीं मिली।",
          ),
        );
    } else if (q.intent === "coaches") {
      const order = t.train?.coachPosition;
      lines.push(
        name,
        order
          ? say("Reported coach order · ", "कोच क्रम · ") +
              order.split("-").join(" → ")
          : say("No coach order was reported.", "कोच का क्रम नहीं मिला।"),
        say(
          "Coach positions can change. Check the platform display before boarding.",
          "कोच का क्रम बदल सकता है। चढ़ने से पहले प्लेटफ़ॉर्म का डिस्प्ले देखें।",
        ),
      );
    } else if (q.intent === "route") {
      lines.push(name, route);
      if (stops.length)
        lines.push(
          stops
            .map(
              (s) =>
                s.stationName +
                (["cancelled", "diverted"].includes(s.status)
                  ? say(" (skipped)", " (छोड़ा गया)")
                  : ""),
            )
            .join(" → "),
        );
    } else if (["timing", "platform", "dwell"].includes(q.intent)) {
      lines.push(name, stopInfo(target), departure(target));
      if (target && !railFacts.skipped(target) && t.status !== "cancelled") {
        if (q.intent === "dwell") {
          if (railFacts.dwell(target) === null)
            lines.push(
              say(
                "No scheduled halt duration is available here.",
                "यहाँ ठहराव का समय उपलब्ध नहीं है।",
              ),
            );
          const archive = window.archiveFor(t.trainNumber);
          const dwell = railFacts.dwellStats(
            archive?.stops[target.stationCode]?.dwell,
          );
          if (dwell)
            lines.push(
              say("Archive through ", "इतिहास, अंतिम दिन ") +
                archive.end +
                say(" · Median halt ", " · मध्य ठहराव ") +
                duration(dwell.median) +
                say(" across ", " · ") +
                dwell.count +
                say(
                  " visits. Confirm departure locally.",
                  " पड़ाव। प्रस्थान की पुष्टि स्टेशन पर करें।",
                ),
            );
        } else if (
          !target.scheduledDeparture &&
          /depart|leave|छूट|निकलेगी|रवाना/.test(q.prompt || "")
        ) {
          lines.push(
            say(
              "No departure time was provided for this stop.",
              "इस स्टेशन के लिए प्रस्थान का समय नहीं मिला।",
            ),
          );
        }
      }
      if (q.intent === "platform" && !platformAt(target))
        lines.push(
          say(
            "No current platform is available.",
            "प्लेटफ़ॉर्म की ताज़ा पुष्टि नहीं है।",
          ),
        );
      if (
        target &&
        fresh &&
        running &&
        !data.sample &&
        target.status === "upcoming"
      ) {
        const [when] = arrival(target);
        const etaMinutes = railFacts.minutes(t.lastUpdatedAt, when);
        if (
          etaMinutes > 0 &&
          /left|until|how long|time to|कितना समय/.test(q.prompt || "")
        )
          lines.push(
            say("From the report time · ", "रिपोर्ट के समय से · ") +
              duration(etaMinutes),
          );
      }
      if (platformAt(target) || q.intent === "platform")
        lines.push(
          say(
            "Confirm the platform on station displays.",
            "प्लेटफ़ॉर्म की पुष्टि स्टेशन पर करें।",
          ),
        );
    } else if (q.intent === "location") {
      lines.push(name, status);
      if (!place && running)
        lines.push(say("No position reported.", "स्थान नहीं मिला।"));
      if (running && next)
        lines.push(say("Next · ", "अगला · ") + stopInfo(next));
    } else if (q.intent === "speed" && /average|औसत/.test(q.prompt || "")) {
      lines.push(
        name,
        facts.full?.speed
          ? say(
              "Scheduled average including stops · ",
              "ठहराव सहित निर्धारित औसत · ",
            ) +
              facts.full.speed +
              say(" km/h", " किमी/घंटा")
          : say("Scheduled average speed unavailable.", "औसत गति उपलब्ध नहीं है।"),
      );
    } else if (q.intent === "speed") {
      lines.push(
        name,
        running && fresh && Number.isFinite(speed)
          ? say("Reported speed · ", "रिपोर्ट की गति · ") +
              Math.round(speed) +
              say(" km/h.", " किमी/घंटा।")
          : say(
              "No fresh train speed is available. On board, Speed can measure your device's movement.",
              "ट्रेन की ताज़ा गति नहीं मिली। गति में अपने फ़ोन की चाल देख सकते हैं।",
            ),
      );
    } else if (q.intent === "delay") {
      lines.push(name);
      if (asked || q.focus) lines.push(stopInfo(target));
      else lines.push(status);
      if (!(asked || q.focus) && running && next)
        lines.push(say("Next · ", "अगला · ") + stopInfo(next));

      if (running || t.status === "completed") lines.push(delayText(facts));
      if (/recover|future|आगे/.test(q.prompt || "") && running)
        lines.push(
          say(
            "Past changes cannot guarantee a future recovery.",
            "पहले के सुधार से आगे का समय तय नहीं होता।",
          ),
        );
      if (running && n > 0 && /why|cause|reason|क्यों|वजह/.test(q.prompt || ""))
        lines.push(
          say(
            "A late arrival alone does not establish the cause.",
            "सिर्फ़ समय से देरी की वजह तय नहीं होती।",
          ),
        );
    } else if (q.intent === "history" && target) {
      return historical(target, id, readAloud, q.window || "30");
    } else {
      lines.push(name, route, status, details);
      if (running && fresh) lines.push(remainingText(facts));
      if (first?.scheduledDeparture && t.status !== "cancelled")
        lines.push(
          say("Scheduled departure · ", "निर्धारित प्रस्थान · ") +
            time(first.scheduledDeparture),
        );
      if (running && next)
        lines.push(say("Next · ", "अगला · ") + stopInfo(next));
      if (mine && mine !== next && mine !== last)
        lines.push(say("Your stop · ", "आपका स्टेशन · ") + stopInfo(mine));
      if (last && last !== next && last !== first && t.status !== "cancelled")
        lines.push(say("Destination · ", "गंतव्य · ") + stopInfo(last));
    }
    // Keep the current report primary. A separate model comparison lives on the dashboard.
    for (const note of (t.exceptions || []).slice(0, 3))
      if (note.message) lines.push(note.message);
    display(stamp(data), lines, true);
    followups(q);
    if (readAloud) speak();
  }
  function followups(q) {
    for (const [key, labels] of Object.entries(topics)) {
      if (key === "coaches" && !board.trip.train?.coachPosition) continue;
      if (key === "service" && !board.trip.train?.runDays?.length) continue;
      const b = button($("topics"), say(...labels), () => {
        input.value = "";
        describe({
          intent: key,
          focus: stationTopics.has(key) ? q.focus : "",
          station: stationTopics.has(key) ? q.station : "",
        });
      });
      b.setAttribute("aria-pressed", key === q.intent);
    }
  }
  async function historical(stop, id, read, period) {
    const train = board.trip.trainNumber;
    const label =
      period === "all"
        ? say("All dates", "सभी दिन")
        : period + say(" days", " दिन");
    wait(say("Reading archived arrivals…", "पुरानी यात्राएँ देख रहे हैं…"));
    try {
      const data =
        window.archiveFor(train) ||
        (await window.railClient.readJSON(
          "/api/v7/history?train=" + encodeURIComponent(train),
        ));
      if (requestId !== id) return;
      const s = data.stops[stop.stationCode];
      const w = s?.windows?.[period];
      if (!w?.[0]) throw Error();
      display(
        say("Archive", "इतिहास") + " · " + train + " · " + stop.stationName,
        [
          label +
            say(" through ", ", अंतिम तारीख ") +
            data.end +
            " · " +
            w[0] +
            say(" reports.", " रिपोर्ट।"),
          say("Median · ", "मध्य मान · ") +
            lateness(w[2]) +
            say(". Average · ", "। औसत · ") +
            lateness(w[1]) +
            ".",
          w[4] +
            say(
              "% arrived no more than five minutes late.",
              "% ट्रेनें पाँच मिनट से ज़्यादा लेट नहीं थीं।",
            ),
          say("90th percentile · ", "90वाँ प्रतिशतक · ") +
            lateness(w[5]) +
            say(". Worst · ", "। सबसे अधिक · ") +
            lateness(w[3]) +
            ".",
          s.platform_signal?.favorite
            ? say(
                "Most frequent platform across all dates · ",
                "सभी दिनों में सबसे आम प्लेटफ़ॉर्म · ",
              ) +
              s.platform_signal.favorite +
              " (" +
              s.platforms[s.platform_signal.favorite] +
              "/" +
              s.pf_count +
              ")."
            : "",
          say(
            "Past arrivals cannot confirm today's ETA.",
            "पिछले समय से आज के आगमन की पुष्टि नहीं होती।",
          ),
        ],
        true,
      );
      if (read) speak();
    } catch {
      if (id !== requestId) return;
      info(
        label +
          " · " +
          say("No history available for ", "रिकॉर्ड नहीं मिला · ") +
          train +
          " · " +
          stop.stationName +
          ".",
      );
    }
    if (id === requestId) {
      $("askForm").removeAttribute("aria-busy");
      followups(active);
    }
  }

  function submitNumber(number, q, voice, start) {
    if (busy) return info(say("A lookup is in progress.", "खोज जारी है।"));
    if (
      board &&
      !board.sample &&
      !board.offline &&
      board.trip.trainNumber === number &&
      (!start || start === board.trip.startDate) &&
      Date.now() - Date.parse(board.fetched) < 300000 &&
      (board.trip.status !== "running" || valid())
    ) {
      return describe(q, voice);
    }
    $("number").value = number;
    window.cancelSuggestions?.();
    pending = { q, voice };
    lookup({ number, start: start || null });
  }
  async function names(parsed, voice, start) {
    const id = reset();
    const name = parsed.name;
    if (name.length < 3 || name.length > 76 || name.split(" ").length > 9) {
      info(
        say(
          "Try a train name like Kerala Express or a five-digit train number.",
          "ट्रेन का नाम या पाँच अंकों का नंबर लिखें।",
        ),
      );
      return;
    }
    wait(say("Finding trains…", "ट्रेन खोज रहे हैं…"));
    controller = new AbortController();
    const signal = controller.signal;
    const timeout = setTimeout(
      () => controller?.signal === signal && controller.abort(),
      15000,
    );
    let matches = [],
      archive = false,
      unavailable = false;
    try {
      matches = await window.railClient.findTrains(name, signal);
    } catch {
      unavailable = true;
    } finally {
      clearTimeout(timeout);
    }
    if (id !== requestId) return;
    if (!matches.length) {
      archive = true;
      try {
        const service = await window.railClient.readJSON(
          "/api/v7/search?" + new URLSearchParams({ q: name }),
        );
        matches = service.matches;
      } catch {
        unavailable = true;
      }
    }
    if (id !== requestId) return;
    controller = null;
    $("askForm").removeAttribute("aria-busy");
    const q = {
      intent: parsed.intent,
      station: parsed.stop,
      focus: parsed.focus,
      window: parsed.window,
      prompt: parsed.prompt,
      weekday: parsed.weekday,
    };
    if (matches.length === 1 && !archive)
      return submitNumber(matches[0].number, q, voice, start);
    if (!matches.length) {
      return info(
        unavailable
          ? say(
              "The name directory is unavailable. Try the train number or explain the displayed trip.",
              "नाम से खोज उपलब्ध नहीं है। ट्रेन नंबर लिखें या यात्रा समझें चुनें।",
            )
          : say(
              "No train matched. Try a shorter name or its number.",
              "कोई ट्रेन नहीं मिली। छोटा नाम या ट्रेन नंबर लिखें।",
            ),
      );
    }
    display(
      archive
        ? say("Archive suggestions", "पुराने रिकॉर्ड")
        : say("RailRadar directory", "RailRadar सूची"),
      [
        say(
          "Choose the train and direction for your report.",
          "ट्रेन नंबर और दिशा चुनें।",
        ),
      ],
    );
    const score = (m) =>
      railQuestions
        .clean(m.name)
        .replace(/\b(?:express|exp)$/, "")
        .trim() === name
        ? 0
        : 1;
    for (const match of [...matches].sort((a, b) => score(a) - score(b))) {
      const b = button($("choices"), "", () =>
        submitNumber(match.number, q, voice, start),
      );
      const labels = elt("span", match.name);
      if (match.from_name && match.to_name)
        labels.append(elt("small", match.from_name + " → " + match.to_name));
      b.append(elt("b", match.number), labels);
    }
  }
  function startDay(word) {
    if (!word) return $("start").value || null;
    const offset = word === "yesterday" ? -1 : word === "tomorrow" ? 1 : 0;
    return new Date(Date.now() + 19800000 + offset * 86400000)
      .toISOString()
      .slice(0, 10);
  }
  function ask(raw, voice = false) {
    if (busy) return;
    const previous = active;
    reset();
    window.tripTools?.pause();
    window.cancelSuggestions?.();
    const p = railQuestions.parse(raw);
    if (p.error === "unsupported") {
      info(
        say(
          "I can explain train status, stops, delays and platforms. I can't check PNRs, fares or seat availability. Keep booking details private.",
          "मैं ट्रेन का हाल, समय और प्लेटफ़ॉर्म बता सकता हूँ। PNR, टिकट या सीट की जानकारी न डालें।",
        ),
      );
    } else if (p.error === "period") {
      info(
        say(
          "Choose 7, 30, 90 or 365 days of history, or ask for all dates.",
          "7, 30, 90, 365 दिन या सभी दिनों में से चुनें।",
        ),
      );
    } else if (p.error === "number") {
      info(
        say(
          "Use one five- or six-digit train number. Include any leading zero.",
          "एक ट्रेन का पूरा नंबर लिखें। शुरुआत में शून्य हो तो उसे भी लिखें।",
        ),
      );
    } else if (
      p.dateWord === "कल" ||
      /(?:^| )kal(?: |$)/.test(p.prompt || "")
    ) {
      info(
        say(
          "Choose the start date above to specify the day.",
          "ऊपर सही प्रस्थान तारीख़ चुनें और ‘कल’ हटाकर दोबारा पूछें।",
        ),
      );
    } else if (p.error) {
      if (board) describe(overview(), voice);
      else info(say("Enter a train number or name.", "ट्रेन नंबर या नाम लिखें।"));
    } else {
      const start = startDay(p.dateWord);
      if (p.dateWord) $("start").value = start;
      const stations = board ? railFacts.analyze(board.trip).stops : [];
      const specific = stationTopics.has(p.intent);
      const followUp =
        specific &&
        !p.number &&
        !p.rest &&
        !p.dateWord &&
        !p.focus &&
        (!["delay", "progress"].includes(p.intent) ||
          /there|वहाँ/.test(p.prompt));
      const station = specific ? p.stop || (p.namedTrain ? "" : p.rest) : "";
      const q = {
        intent: p.intent,
        prompt: p.prompt,
        window: p.window,
        leg: p.leg,
        weekday: p.weekday,
        focus: p.focus || (followUp ? previous?.focus : ""),
        station: station || (followUp ? previous?.station : "") || "",
      };
      if (p.number) submitNumber(p.number, q, voice, start);
      else if (
        failedTrain &&
        !p.namedTrain &&
        (!p.rest || specific || p.intent === "section")
      ) {
        info(
          say("No new report for ", "इस ट्रेन की रिपोर्ट नहीं मिली · ") +
            failedTrain +
            say(
              ". Retry the number or use Explain trip for the report still on screen.",
              "। दोबारा नंबर लिखें या मौजूदा रिपोर्ट के लिए यात्रा समझें चुनें।",
            ),
        );
      } else if (p.intent === "section") describe(q, voice);
      else if (p.rest && railQuestions.station(stations, p.rest)) {
        q.station = p.rest;
        if (q.intent === "overview") q.intent = "timing";
        if (p.dateWord) submitNumber(board.trip.trainNumber, q, voice, start);
        else describe(q, voice);
      } else if (p.name && (!specific || p.namedTrain)) names(p, voice, start);
      else if (p.dateWord && board)
        submitNumber(board.trip.trainNumber, q, voice, start);
      else describe(q, voice);
    }
    showPanel();
  }
  function beforeLookup(request, repeat) {
    failedTrain = null;
    const context = pending;
    pending = null;
    if (repeat && !active) {
      reset();
      panel.hidden = true;
      return;
    }
    if (!repeat && !context) input.value = "";
    const q = context?.q || (repeat ? active : null) || overview();
    reset();
    active = { ...q, voice: context?.voice || false };
    wait(
      say("Reading the report for ", "रिपोर्ट देख रहे हैं · ") +
        request.number +
        "…",
    );
  }
  function failed(number, message) {
    failedTrain = number;
    if (panel.hidden) return;
    reset();
    display(number + " · " + say("No new report", "नई रिपोर्ट नहीं मिली"), [
      message,
    ]);
  }
  function onReport(data) {
    if (panel.hidden || !active) return;
    const key = [
      data.trip.trainNumber,
      data.trip.startDate,
      !!data.sample,
    ].join("/");
    const loading = $("askForm").hasAttribute("aria-busy");
    if (!loading && key !== lastRun) {
      reset();
      panel.hidden = true;
      return;
    }
    const q = active;
    describe({ ...q, voice: false }, !!q.voice);
  }
  function translate() {
    input.placeholder = say("Train name or number…", "ट्रेन का नाम या नंबर…");
    input.setAttribute(
      "aria-label",
      say("Train name, number or question", "ट्रेन का नाम, नंबर या सवाल"),
    );
    $("askClose").setAttribute("aria-label", say("Close answer", "जवाब बंद करें"));
    $("talk").title = say("Speak a question", "बोलकर पूछें");
    $("talk").setAttribute("aria-label", $("talk").title);
    $("askSend").setAttribute("aria-label", say("Ask RailAI", "RailAI से पूछें"));
    text(
      "voiceNote",
      say(
        "Your browser may send audio to its speech service. Use the keyboard for private input.",
        "आपका ब्राउज़र आवाज़ अपनी स्पीच सेवा को भेज सकता है। चाहें तो टाइप करें।",
      ),
    );
    if (active && !busy) describe({ ...active, voice: false });
    else if (!busy) {
      reset();
      panel.hidden = true;
    }
  }
  $("explain").onclick = () => {
    if (busy) return;
    window.tripTools?.pause();
    input.value = "";
    failedTrain = null;
    describe(overview());
    showPanel();
  };
  $("askForm").onsubmit = (e) => {
    e.preventDefault();
    ask(input.value);
  };
  const Recognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;
  $("talk").onclick = () => {
    if (busy) return;
    if (listening) {
      reset();
      panel.hidden = true;
      return;
    }
    reset();
    window.tripTools?.pause();
    const fallback = () =>
      info(
        say(
          "Voice input is unavailable. Type here or use the microphone on your phone keyboard.",
          "आवाज़ से खोज उपलब्ध नहीं है। टाइप करें या कीबोर्ड का माइक इस्तेमाल करें।",
        ),
      );
    if (!Recognition) return fallback();
    let mic;
    try {
      mic = new Recognition();
    } catch {
      return fallback();
    }
    listening = mic;
    mic.lang = hi() ? "hi-IN" : "en-IN";
    mic.interimResults = false;
    mic.continuous = false;
    $("voiceNote").hidden = false;
    $("talk").setAttribute("aria-pressed", "true");
    info(
      say(
        "Listening… Say a train name or its number digit by digit.",
        "सुन रहा हूँ… ट्रेन का नाम या नंबर एक-एक अंक बोलें।",
      ),
    );
    mic.onresult = (e) => {
      if (listening !== mic) return;
      const transcript = e.results[0][0].transcript.trim();
      listening = null;
      input.value = transcript.slice(0, 144);
      if (input.value) ask(input.value, true);
      else {
        reset();
        fallback();
      }
    };
    mic.onerror = (e) => {
      if (listening !== mic) return;
      listening = null;
      reset();
      if (e.error === "not-allowed" || e.error === "service-not-allowed")
        info(
          say(
            "Microphone access is off. Type instead, or allow it in browser settings.",
            "माइक बंद है। टाइप करें या ब्राउज़र से अनुमति दें।",
          ),
        );
      else fallback();
    };
    mic.onend = () => {
      if (listening === mic) {
        listening = null;
        reset();
        info(
          say(
            "No speech detected. Tap the microphone to retry.",
            "आवाज़ नहीं मिली। माइक दबाकर दोबारा कोशिश करें।",
          ),
        );
      }
    };
    try {
      mic.start();
    } catch {
      reset();
      fallback();
    }
  };
  function stopAudio() {
    if (listening) {
      reset();
      panel.hidden = true;
    }
    stopSpeech();
  }
  window.addEventListener("pagehide", stopAudio);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopAudio();
  });
  function accepts(s) {
    return (
      !/\s+to\s+|→|->|–|—|\s+-\s+|\s+से\s+/i.test(s) &&
      (/\b(express|shatabdi|rajdhani|duronto|vande bharat|mail|superfast|train|where|when|status|platform|delay)\b|एक्सप्रेस|शताब्दी|ट्रेन|[०-९]/i.test(
        s,
      ) ||
        !!railQuestions.parse(s).number)
    );
  }
  translate();
  window.railAsk = Object.freeze({
    ask,
    accepts,
    beforeLookup,
    failed,
    onReport,
    destinationChanged() {
      if (active && !busy && !active.station && !panel.hidden) describe(active);
    },
    translate,
  });
  root.hidden = false;
})();
