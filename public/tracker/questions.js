"use strict";
// Small supervised intent classifier. Train once per page from bilingual examples.
// Nearest-neighbour cosine scores use word and character TF-IDF features.
// Only the intent is inferred. All times, locations and delays come from the report.
const railQuestions = (() => {
  const examples = {
    overview: [
      "train status",
      "cancelled",
      "cancelation",
      "diversion",
      "is it cancelled",
      "train cancelled",
      "is it running today",
      "रद्द",
      "tell me everything",
      "full details",
      "all",
      "tell me about",
      "which train",
      "train name",
      "पूरा विवरण",
      "ट्रेन की जानकारी",
      "train details",
      "update",
      "live status",
      "information about the train",
      "journey summary",
      "explain this trip",
      "running status",
      "information",
      "all details",
      "ka status batao",
      "पूरी जानकारी",
      "ट्रेन का हाल",
      "सब बताओ",
    ],
    location: [
      "where is the train now",
      "current location",
      "which station is it at",
      "previous station",
      "last reported stop",
      "where are we",
      "where is it",
      "train position",
      "last reported location",
      "kahan hai",
      "abhi kaha hai",
      "कहाँ है",
      "अभी कहां है",
      "लोकेशन",
    ],
    timing: [
      "arrival time",
      "depart",
      "departure from",
      "when is the last stop",
      "destination arrival",
      "last station",
      "last stop",
      "time left to reach",
      "arrival at destination",
      "when will it get there",
      "रवाना",
      "कब निकलेगी",
      "कब आएगा",
      "timing",
      "timings",
      "what time",
      "when will the train reach",
      "when is the next stop",
      "when is it arriving",
      "how long to reach",
      "next",
      "कब पहुँचेगी",
      "कितने बजे",
      "kab pahuchegi",
      "when will it reach",
      "what time will it arrive",
      "ETA",
      "timetable",
      "departure time",
      "leaves at",
      "when does it leave",
      "next halt",
      "next station",
      "when is my stop",
      "arrival at",
      "expected arrival",
      "kitne baje",
      "kab aayegi",
      "कब आएगी",
      "कब पहुंचेगी",
      "अगला स्टेशन",
      "समय",
      "आगमन",
      "next stop",
      "when does it arrive",
      "when is it due",
      "how long until arrival",
    ],
    delay: [
      "is it late",
      "time lost",
      "how much time did it recover",
      "delay trend",
      "biggest delay",
      "maximum delay",
      "recover time",
      "has it made up time",
      "time recovered",
      "time gained",
      "why is it so late",
      "कितनी देरी हुई",
      "देरी कम हुई",
      "समय की भरपाई",
      "delay",
      "how much delay",
      "reason for delay",
      "why late",
      "late by how much",
      "how many minutes late",
      "delay status",
      "कितनी देर है",
      "delay in minutes",
      "how late is the train",
      "why is it delayed",
      "on time",
      "running late",
      "kitna late",
      "deri",
      "देरी",
      "कितनी लेट",
      "is it delayed",
      "समय पर है",
    ],
    progress: [
      "journey progress",
      "progress",
      "remaining distance",
      "how far left",
      "km left",
      "how many stops left",
      "how many more stations",
      "stops remaining",
      "how far have we travelled",
      "how far to go",
      "कितनी दूरी बाकी है",
      "कितने स्टेशन बाकी हैं",
      "kitna door",
    ],
    dwell: [
      "dwell time",
      "halt duration",
      "how long is the stop",
      "how long will it stop",
      "how long does it halt",
      "stop duration",
      "halt time",
      "कितनी देर रुकेगी",
      "कितनी देर रुकेगा",
      "kitni der rukegi",
    ],
    route: [
      "route",
      "all stations",
      "list the stops",
      "train schedule",
      "distance",
      "how many halts",
      "which stations",
      "where does it stop",
      "show the route",
      "station list",
      "रूट",
      "सभी स्टेशन",
      "कितनी दूरी",
      "रास्ता",
    ],
    platform: [
      "platform number",
      "platform",
      "platform for my stop",
      "which platform will it arrive on",
      "what platform",
      "which platform at",
      "pf",
      "kaunsa platform",
      "कौन सा प्लेटफॉर्म",
      "प्लेटफ़ॉर्म",
      "प्लेटफार्म",
    ],
    service: [
      "running days",
      "days of the week",
      "which days does it run",
      "return train",
      "return service",
      "train type",
      "daily",
      "duration",
      "total travel time",
      "how long does it take",
      "किस दिन चलती है",
      "वापसी",
      "यात्रा की अवधि",
    ],
    coaches: [
      "coach position",
      "coach order",
      "coach layout",
      "coaches",
      "coach",
      "coach sequence",
      "coach composition",
      "कोच",
      "कोच क्रम",
      "डिब्बे",
    ],
    speed: [
      "speed",
      "average speed",
      "current speed",
      "how fast is it going",
      "how fast",
      "km per hour",
      "स्पीड",
      "रफ्तार",
      "गति",
    ],
    history: [
      "history",
      "previous runs",
      "delay history",
      "on time percentage",
      "past week",
      "average lateness",
      "usual delay",
      "historical delay",
      "punctuality rate",
      "अक्सर कितनी लेट होती है",
      "average delay",
      "typical delay",
      "punctuality",
      "past journeys",
      "normally late",
      "median delay",
      "last 30 days",
      "इतिहास",
      "औसत देरी",
      "पिछले सफर",
    ],
  };
  const digitWords = {
    zero: 0,
    oh: 0,
    one: 1,
    two: 2,
    three: 3,
    four: 4,
    five: 5,
    six: 6,
    seven: 7,
    eight: 8,
    nine: 9,
    शून्य: 0,
    ज़ीरो: 0,
    जीरो: 0,
    एक: 1,
    दो: 2,
    तीन: 3,
    चार: 4,
    पांच: 5,
    पाँच: 5,
    छह: 6,
    छः: 6,
    सात: 7,
    आठ: 8,
    नौ: 9,
  };
  const aliases = {
    मथुरा: "mathura",
    मुरैना: "morena",
    मोरेना: "morena",
    इटारसी: "itarsi",
    बीना: "bina",
    चेन्नई: "chennai",
    जयपुर: "jaipur",
    कोलकाता: "kolkata",
    हावड़ा: "howrah",
    प्रयागराज: "prayagraj",
    अयोध्या: "ayodhya",
    गोंडा: "gonda",
    जंक्शन: "junction",
    ताज: "taj",
    पुष्पक: "pushpak",
    गोरखधाम: "gorakhdham",
    पूर्वा: "poorwa",
    तेजस: "tejas",
    हमसफर: "humsafar",
    पंजाब: "punjab",
    मेल: "mail",
    काशी: "kashi",
    शताब्दी: "shatabdi",
    राजधानी: "rajdhani",
    एक्सप्रेस: "express",
    वंदे: "vande",
    भारत: "bharat",
    केरल: "kerala",
    केरला: "kerala",
    मालवा: "malwa",
    शताब्दि: "shatabdi",
    गरीब: "garib",
    रथ: "rath",
    दुरंतो: "duronto",
    नई: "new",
    बिहार: "bihar",
    सम्पर्क: "sampark",
    क्रांति: "kranti",
    अवध: "avadh",
    गोमती: "gomti",
    दिल्ली: "delhi",
    मुंबई: "mumbai",
    लखनऊ: "lucknow",
    कानपुर: "kanpur",
    ललितपुर: "lalitpur",
    ग्वालियर: "gwalior",
    भोपाल: "bhopal",
    आगरा: "agra",
    झांसी: "jhansi",
    पटना: "patna",
    बनारस: "banaras",
    गोरखपुर: "gorakhpur",
    वाराणसी: "varanasi",
  };
  const clean = (q) =>
    q
      .normalize("NFC")
      .toLowerCase()
      .replace(/[०-९]/g, (d) => String(d.charCodeAt(0) - 2406))
      .replace(/[^\p{L}\p{M}\d]+/gu, " ")
      .trim();
  const ignored = new Set(
    (
      "what which the and a an at of for my it its is are we i to in me please train no number tell show give can you about this will does us do on right now abhi ki ka ke ko hai batao mujhe meri kaun kya kaise " +
      "की का के को है मुझे मेरा मेरी बताओ बताइए ट्रेन गाड़ी अभी पर से क्या"
    ).split(" "),
  );
  const words = (q) =>
    clean(q)
      .split(" ")
      .filter((w) => w && !ignored.has(w));
  const features = (q) => {
    const terms = new Set();
    if (/\bon time\b|समय पर/.test(clean(q))) terms.add("w:on-time");
    for (const word of words(q)) {
      terms.add("w" + word);
      if (word.length >= 4) {
        const s = "^" + word + "$";
        for (let i = 0; i < s.length - 2; i++)
          terms.add("g" + s.slice(i, i + 3));
      }
    }
    return terms;
  };
  const training = Object.entries(examples).flatMap(([label, items]) =>
    items.map((item) => [label, features(item)]),
  );
  const freq = new Map();
  for (const [, terms] of training)
    for (const t of terms) freq.set(t, (freq.get(t) || 0) + 1);
  const vector = (terms) => {
    const weights = new Map();
    let norm = 0;
    for (const t of terms) {
      if (!freq.has(t)) continue;
      const w =
        (t.startsWith("w") ? 2 : 1) *
        Math.log(1 + training.length / freq.get(t));
      weights.set(t, w);
      norm += w * w;
    }
    for (const [t, w] of weights) weights.set(t, w / Math.sqrt(norm));
    return weights;
  };
  // Index example weights by feature. Check only examples sharing a complete word.
  const index = new Map();
  const references = training.map(([label, terms], i) => {
    const v = vector(terms);
    for (const key of v.keys())
      if (key.startsWith("w")) {
        if (!index.has(key)) index.set(key, []);
        index.get(key).push(i);
      }
    return [label, v];
  });
  function classify(q) {
    const v = vector(features(q));
    const candidates = new Set();
    for (const key of v.keys())
      for (const i of index.get(key) || []) candidates.add(i);
    let best = 0,
      winner = Infinity;
    for (const i of candidates) {
      let score = 0;
      for (const [key, w] of references[i][1]) score += w * (v.get(key) || 0);
      if (score > best || (score === best && i < winner)) {
        best = score;
        winner = i;
      }
    }
    return best >= 0.26 ? references[winner][0] : "overview";
  }
  const fillers = new Set(
    Object.values(examples)
      .flat()
      .flatMap(words)
      .concat(
        "stay stays stopping be before beyond still after for by left runs operates operate along far yet enough destination arrives departing early weekdays till first highest since month recovery improvements longest changed over during compared compare with earlier बचे पहुंचने पहुँचने आपका किसका मेरे कितना हुआ पहला अंतिम तक lagbhag si sa aega aayega baki bache hain aur weeks months dates lifetime fastest source exactly leaving entry coming canceled cancel diverted cause behind later estimated railway any latest updates need want know check find review track detail info was come final still origin terminal happened between called taking happen mile miles kilometres kilometers away also gonna actually sunday sundays monday mondays tuesday tuesdays wednesday wednesdays thursday thursdays friday fridays saturday saturdays चल रही रहा आखिरी गंतव्य शुरू आज yesterday tomorrow currently reaching jn junction would could here should hey hi hello railai kindly pls s h starts start end ends ayegi btao aaj कल नंबर बताना चाहिए इस जाएगी बताएं दिखाओ बारे में लाइव स्टेटस चेक गाड़ी कहिए बताइये".split(
          " ",
        ),
      ),
  );
  const canonical = (word) =>
    Object.hasOwn(aliases, word) ? aliases[word] : word;
  const lookupWords = (phrase) =>
    words(phrase)
      .filter((w) => !fillers.has(w))
      .map(canonical)
      .join(" ");
  function parse(raw) {
    const q = clean(raw);
    if (!q) return { error: "empty" };
    if (
      /(?:\b(?:pnr|password|otp|aadhaar|pay|payment|book|booking|seats?|berths?|refund|fares?|prices?|tickets?|weather|hotel|food|login|address|email|phone|mobile|contact|availability|reservation|passport|cost|refunds?|p n r)\b|पीएनआर|टिकट|सीट|किराया|पासवर्ड|भुगतान)/i.test(
        q,
      ) ||
      raw.includes("@")
    )
      return { error: "unsupported" };
    const period = q.match(/(?:^| )(\d{1,3}) (?:days?|दिन)(?: |$)/);
    const window =
      period?.[1] ||
      (/\b(?:week|weekly)\b/.test(q) && !q.includes("of the week")
        ? "7"
        : /\b(?:all time|all dates|lifetime)\b/.test(q)
          ? "all"
          : "30");
    if (period && !["7", "30", "90", "365"].includes(window))
      return { error: "period" };
    const spoken = (period ? q.replace(period[0], " ") : q)
      .split(" ")
      .map((w) => (Object.hasOwn(digitWords, w) ? String(digitWords[w]) : w))
      .join(" ")
      .replace(/\b(double|triple) (\d)\b/g, (_, count, digit) =>
        digit.repeat(count === "double" ? 2 : 3),
      );
    const groups =
      spoken.match(/\b\d+(?: +\d+)*\b/g)?.map((s) => s.replaceAll(" ", "")) ||
      [];
    const numbers = groups.filter((s) => s.length >= 5);
    if (numbers.length > 1 || numbers.some((n) => n.length > 6))
      return { error: "number" };
    const number = numbers[0];
    if (
      !number &&
      (groups.some((n) => n.length > 2) || /^\d[\d ]*$/.test(spoken))
    )
      return { error: "number" };
    const prompt = spoken.replace(/\d+/g, " ").replace(/ +/g, " ").trim();
    const weekday = prompt
      .match(/\b(mon|tues|wednes|thurs|fri|satur|sun)days?\b/)?.[0]
      ?.slice(0, 3);
    const pair = prompt.match(
      /\bfrom (.+?) to (.+)$|\bbetween (.+?) and (.+)$|^(.+?) से (.+?) तक/,
    );
    const leg = pair
      ? [pair[1] || pair[3] || pair[5], pair[2] || pair[4] || pair[6]].map(
          lookupWords,
        )
      : null;
    let intent = classify(prompt);
    if (leg?.every(Boolean)) intent = "section";
    else if (
      weekday &&
      /\b(?:run|runs|running|operates?|available|days?)\b/.test(prompt)
    )
      intent = "service";
    else if (
      period ||
      /\b(?:history|historical|punctuality|average delay|typical delay|usual delay|median delay|last week|past week|last month|all time)\b|इतिहास|औसत देरी/.test(
        prompt,
      )
    )
      intent = "history";
    else if (/\b(?:platform|pf)\b|प्लेटफ/.test(prompt)) intent = "platform";
    else if (
      /\b(?:recover\w*|gained|made up|late|delayed|delay)\b|लेट|देरी/.test(prompt)
    )
      intent = "delay";
    else if (
      /\b(?:dwell|halt time|halt duration|stop duration|how long .* (?:halt|stop))\b|रुकेग/.test(
        prompt,
      )
    )
      intent = "dwell";
    else if (
      /\b(?:progress|distance left|remaining|stops? left|how far|km left|stations left)\b|बाकी/.test(
        prompt,
      )
    )
      intent = "progress";
    else if (
      /\b(?:all (?:of the |the )?stops|all stations|list stops|stop list|route)\b/.test(
        prompt,
      )
    )
      intent = "route";
    else if (
      /\b(?:first station|first stop|start|start time|how long till|how long until)\b|पहला स्टेशन|कब आएगी/.test(
        prompt,
      )
    )
      intent = "timing";
    else if (/\b(?:average speed|speed)\b/.test(prompt)) intent = "speed";
    else if (
      /\b(?:last stop|last station|final stop|destination|next stop|next station|depart|leaving)\b/.test(
        prompt,
      )
    )
      intent = "timing";
    else if (/\b(?:cancelled|canceled|cancel|diverted)\b|रद्द/.test(prompt))
      intent = "overview";
    const focus =
      /\b(?:destination|last stop|last station|final stop|terminal)\b|गंतव्य|आखिरी/.test(
        prompt,
      )
        ? "last"
        : /\b(?:origin|first station|first stop|starting station|start|departure time of the train)\b|पहला स्टेशन/.test(
              prompt,
            )
          ? "first"
          : /\bnext\b|अगला|अगले/.test(prompt)
            ? "next"
            : /\bmy (?:stop|station)\b|मेरा स्टेशन/.test(prompt)
              ? "mine"
              : "";

    const rest = lookupWords(prompt);
    // Preserve a station when a name and a destination are spoken together.
    const named = rest.match(
      /^(.*\b(?:express|exp|mail|shatabdi|duronto|rajdhani|vande bharat)) (.+)$/,
    );
    const service =
      named?.[1] && !/^(express|exp|mail)$/.test(named[2]) ? named[1] : rest;
    const name = service.replace(/\b(?:express|exp)\b$/i, "").trim() || service;
    const stop = service !== rest ? named[2] : "";
    const dateWord = prompt.match(
      /\b(yesterday|tomorrow|today|aaj)\b|आज|कल/,
    )?.[0];
    const namedTrain =
      /\b(?:express|exp|shatabdi|vande bharat|rajdhani|duronto|superfast|mail)\b/.test(
        rest,
      );
    return {
      number,
      intent,
      rest,
      name,
      stop,
      dateWord,
      prompt,
      focus,
      leg,
      window,
      namedTrain,
      weekday,
    };
  }
  function station(stops, query) {
    const normalize = (s) =>
      clean(s)
        .replace(/\b(junction|jn|central|cantt)\b/g, " ")
        .replace(/ +/g, " ")
        .trim();
    const term = normalize(query);
    if (!term) return null;
    const exact = stops.filter((s) => clean(s.stationCode) === term);
    if (exact.length) return exact.length === 1 ? exact[0] : null;
    const found = stops.filter((s) => {
      const name = normalize(s.stationName);
      return name === term || (" " + name + " ").includes(" " + term + " ");
    });
    return found.length === 1 ? found[0] : null;
  }
  return Object.freeze({ parse, station, classify, clean });
})();
if (typeof module !== "undefined" && module.exports)
  module.exports = railQuestions;
