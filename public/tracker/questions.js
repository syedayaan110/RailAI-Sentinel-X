"use strict";
// Small supervised intent classifier. Train once per page from bilingual examples.
// Nearest-neighbour cosine scores use word and character TF-IDF features.
// Only the intent is inferred. All times, locations and delays come from the report.
const railQuestions = (() => {
  const examples = {
    overview: [
      "train status",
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
      "last station",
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
      "how fast is it going",
      "how fast",
      "km per hour",
      "स्पीड",
      "रफ्तार",
      "गति",
    ],
    history: [
      "history",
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
  const index = training.map(([label, set]) => [label, vector(set)]);
  function classify(q) {
    const v = vector(features(q));
    let best = 0,
      answer = "overview";
    for (const [label, ref] of index) {
      let score = 0,
        match = false;
      for (const [key, w] of ref)
        if (v.has(key)) {
          if (key.startsWith("w")) match = true;
          score += w * v.get(key);
        }
      if (match && score > best) {
        best = score;
        answer = label;
      }
    }
    return best >= 0.26 ? answer : "overview";
  }
  const fillers = new Set(
    Object.values(examples)
      .flat()
      .flatMap(words)
      .concat(
        "latest updates need want get know check find review track detail info live today yesterday tomorrow currently from at reaching arriving destination by jn junction will would could there here should any has have hey hi hello railai kindly pls s h starts start end ends kab ayegi aayegi pahuchegi kaha kitni btao kaunsa kitna aaj कहाँ कहां आज कल कब कितनी स्टेशन किस नंबर बताना चाहिए इस अभी कितने बजे जाएगी आएगी पहुंचेगी पहुँचेगी बताएं दिखाओ बारे में जानकारी लाइव स्टेटस चेक गाड़ी कहिए बताइये कितना".split(
          " ",
        ),
      ),
  );
  const canonical = (word) =>
    Object.hasOwn(aliases, word) ? aliases[word] : word;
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
    const spoken = q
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
    const prompt = spoken.replace(/\d+/g, " ").trim();
    const intent = classify(prompt);
    const rest = words(prompt)
      .filter((w) => !fillers.has(w))
      .map(canonical)
      .join(" ");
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
    return { number, intent, rest, name, stop, dateWord, prompt };
  }
  function station(stops, query) {
    const normalize = (s) =>
      clean(s)
        .replace(/\b(junction|jn|central|cantt)\b/g, " ")
        .replace(/ +/g, " ")
        .trim();
    const term = normalize(query);
    if (!term) return null;
    const found = stops.filter((s) => {
      const name = normalize(s.stationName);
      return (
        clean(s.stationCode) === term ||
        name === term ||
        (" " + name + " ").includes(" " + term + " ")
      );
    });
    return found.length === 1 ? found[0] : null;
  }
  return Object.freeze({ parse, station, classify, clean });
})();
if (typeof module !== "undefined" && module.exports)
  module.exports = railQuestions;
