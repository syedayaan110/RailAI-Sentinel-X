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
    platform: ["Platform", "प्लेटफ़ॉर्म"],
    route: ["Stops", "स्टेशन"],
    speed: ["Speed", "गति"],
    history: ["History", "इतिहास"],
    service: ["Running days", "चलने के दिन"],
    coaches: ["Coaches", "कोच"],
  };
  const synth = window.speechSynthesis;
  let requestId = 0,
    active,
    pending,
    controller,
    listening,
    speaking,
    utterance,
    speechText = "",
    lastRun;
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
  function time(iso) {
    return (
      hhmm(iso) +
      (day(iso) !== day(board.trip.startDate) ? " " + day(iso) : "") +
      " IST"
    );
  }
  function lateness(n) {
    if (!Number.isFinite(n))
      return say("Delay unavailable", "देरी की जानकारी नहीं है");
    if (!n) return say("On time", "समय पर");
    return (
      Math.abs(n) +
      (n < 0 ? say(" min early", " मिनट पहले") : say(" min late", " मिनट देरी से"))
    );
  }
  function stopInfo(s, canEstimate) {
    if (!s) return say("No upcoming stop is confirmed.", "अगला स्टेशन तय नहीं है।");
    if (
      ["diverted", "cancelled"].includes(s.status) ||
      board.trip.status === "cancelled"
    )
      return (
        s.stationName + say(" · This stop is skipped.", " · यहाँ नहीं रुकेगी।")
      );
    const due = s.scheduledArrival || s.scheduledDeparture;
    const [actual] = arrival(s);
    const observed = s.provenance === "observed";
    const shown = observed || canEstimate ? actual : null;
    const label = observed
      ? s.scheduledArrival
        ? say("arrived", "आगमन")
        : say("departed", "प्रस्थान")
      : say("expected", "अनुमानित");
    return (
      [
        s.stationName,
        due ? say("scheduled ", "निर्धारित ") + time(due) : "",
        shown
          ? label + " " + time(shown)
          : say("no confirmed update", "नई पुष्टि नहीं"),
        s.platform && (canEstimate || observed)
          ? say("platform ", "प्लेटफ़ॉर्म ") + s.platform
          : "",
      ]
        .filter(Boolean)
        .join(" · ") + "."
    );
  }
  function serviceInfo(service, first, last) {
    const days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
    const weekdays = ["सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि"];
    const reported = (service?.runDays || []).map((d) => d.toLowerCase());
    const runs = days.filter((d) => reported.includes(d));
    const length = Math.round(
      (Date.parse(last?.scheduledArrival) -
        Date.parse(first?.scheduledDeparture)) /
        60000,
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
      length > 0
        ? Math.floor(length / 60) +
          say(" h ", " घंटे ") +
          (length % 60) +
          say(" min scheduled", " मिनट निर्धारित")
        : "",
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
    active = q;
    const data = board,
      t = data.trip;
    lastRun = [t.trainNumber, t.startDate, !!data.sample].join("/");
    const stops = t.route.filter((s) => s.isHalt);
    const first = stops[0],
      last = stops.at(-1);
    const next = stops.find((s) => s.status === "upcoming");
    const mine = stops.find(
      (s) => s.sequence + "/" + s.stationCode === $("myStop").value,
    );
    const asked = q.station ? railQuestions.station(stops, q.station) : null;
    const target = asked || mine || next || last;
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
    const distance =
      first &&
      last &&
      Number.isFinite(first.distance) &&
      Number.isFinite(last.distance) &&
      last.distance > first.distance
        ? Math.round(last.distance - first.distance) + say(" km", " किमी")
        : "";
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
    if (q.station && !asked) {
      lines.push(
        say(
          "I couldn't match that station to a single stop on this route. Choose My stop or try its station code.",
          "स्टेशन की पहचान नहीं हुई। मेरा स्टेशन चुनें या स्टेशन कोड लिखें।",
        ),
      );
    } else if (q.intent === "service") {
      lines.push(name, route, details);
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
    } else if (q.intent === "timing" || q.intent === "platform") {
      lines.push(name, stopInfo(target, fresh));
      if (
        target?.scheduledArrival &&
        target.scheduledDeparture &&
        !["cancelled", "diverted"].includes(target.status) &&
        t.status !== "cancelled"
      )
        lines.push(
          say("Scheduled departure ", "निर्धारित प्रस्थान ") +
            time(target.scheduledDeparture) +
            ".",
        );
      if (
        q.intent === "platform" &&
        (!target?.platform || (!fresh && target.provenance !== "observed"))
      )
        lines.push(
          say(
            "No current platform is available.",
            "प्लेटफ़ॉर्म की ताज़ा पुष्टि नहीं है।",
          ),
        );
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
        lines.push(say("Next · ", "अगला · ") + stopInfo(next, fresh));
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
      lines.push(name, status);
      if (running && next) lines.push(stopInfo(next, fresh));
      if (running && n > 0)
        lines.push(
          say(
            "A late arrival alone does not establish the cause.",
            "सिर्फ़ समय से देरी की वजह तय नहीं होती।",
          ),
        );
    } else if (q.intent === "history" && target) {
      return historical(target, id, readAloud);
    } else {
      lines.push(name, route, status, details);
      if (first?.scheduledDeparture && t.status !== "cancelled")
        lines.push(
          say("Scheduled departure · ", "निर्धारित प्रस्थान · ") +
            time(first.scheduledDeparture),
        );
      if (running && next)
        lines.push(say("Next · ", "अगला · ") + stopInfo(next, fresh));
      if (mine && mine !== next && mine !== last)
        lines.push(say("Your stop · ", "आपका स्टेशन · ") + stopInfo(mine, fresh));
      if (last && last !== next && last !== first && t.status !== "cancelled")
        lines.push(say("Destination · ", "गंतव्य · ") + stopInfo(last, fresh));
    }
    const model = data.arrival_model;
    if (
      valid() &&
      model?.eta &&
      Date.parse(model.eta) > Date.now() &&
      ["timing", "overview", "delay"].includes(q.intent) &&
      (!asked || asked.stationCode === model.next)
    ) {
      lines.push(
        say("RailAI forecast for ", "RailAI का अनुमान ") +
          model.next +
          " · " +
          time(model.eta) +
          ".",
      );
    }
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
          station: ["history", "timing", "platform"].includes(key)
            ? q.station
            : "",
        });
      });
      b.setAttribute("aria-pressed", key === q.intent);
    }
  }
  async function historical(stop, id, read) {
    const train = board.trip.trainNumber;
    wait(say("Reading archived arrivals…", "पुरानी यात्राएँ देख रहे हैं…"));
    try {
      const data = await window.railClient.readJSON(
        "/api/v7/history?train=" + encodeURIComponent(train),
      );
      if (requestId !== id) return;
      const s = data.stops[stop.stationCode];
      const w = s?.windows?.["30"];
      if (!w?.[0]) throw Error();
      display(
        say("Archive", "इतिहास") + " · " + train + " · " + stop.stationName,
        [
          say("30 days through ", "30 दिन, अंतिम तारीख ") +
            data.end +
            " · " +
            w[0] +
            say(" reports.", " रिपोर्ट।"),
          say("Median · ", "मध्य मान · ") +
            lateness(w[2]) +
            say(". Average · ", "। औसत · ") +
            lateness(w[1]) +
            ".",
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
        say(
          "No 30-day history available for ",
          "30 दिन का रिकॉर्ड नहीं मिला · ",
        ) +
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
      const res = await fetch("/api/v7/live/names", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
        signal,
      });
      if (!res.ok) throw Error();
      matches = (await res.json()).matches;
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
      prompt: parsed.prompt,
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
    for (const match of matches) {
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
    const previous = active?.station;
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
      const stations = board?.trip.route.filter((s) => s.isHalt) || [];
      const locationQuestion = ["timing", "platform", "history"].includes(
        p.intent,
      );
      const station = locationQuestion
        ? p.stop ||
          (/\b(express|exp|mail|shatabdi|vande bharat|rajdhani|duronto)\b/.test(
            p.rest,
          )
            ? ""
            : p.rest)
        : "";
      const followUp =
        !p.number &&
        !p.rest &&
        !p.dateWord &&
        locationQuestion &&
        !/\b(next|my stop)\b|अगला|मेरा/.test(p.prompt)
          ? previous
          : "";
      const q = {
        intent: p.intent,
        station: station || followUp || "",
        prompt: p.prompt,
      };
      if (p.number) submitNumber(p.number, q, voice, start);
      else if (p.rest && railQuestions.station(stations, p.rest))
        describe(
          {
            intent: p.intent === "overview" ? "timing" : p.intent,
            station: p.rest,
          },
          voice,
        );
      else if (
        p.name &&
        (!locationQuestion ||
          /\b(?:express|shatabdi|vande bharat|rajdhani|duronto|superfast|mail)\b/i.test(
            p.rest,
          ))
      )
        names(p, voice, start);
      else if (p.dateWord && board)
        submitNumber(board.trip.trainNumber, q, voice, start);
      else describe(q, voice);
    }
    showPanel();
  }
  function beforeLookup(request, repeat) {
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
    translate,
  });
  root.hidden = false;
})();
