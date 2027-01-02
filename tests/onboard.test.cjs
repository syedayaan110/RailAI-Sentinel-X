const test=require("node:test");
const assert=require("node:assert/strict");
const {metres,update,newRide,interrupt,context,detect,classify,conditional,nearby}=require("../public/tracker/onboard.js");
const now=Date.parse("2026-12-21T01:30:00Z");
const mk=(s=0,v=0,m=0,accuracy=5)=>({coords:{latitude:25+m/111195,longitude:78,accuracy,speed:v},timestamp:now+s*1000});
const tick=(r,s,v,m=0,acc=5,trip=null)=>{
  update(r,mk(s,v,m,acc),now+s*1000);
  return detect(r,trip);
};
const train={status:"running",trackingMode:"real-time",isLive:true,lastUpdatedAt:new Date(now).toISOString(),
route:[{stationCode:"A",isHalt:true,lat:24.9,lng:78,distance:0,status:"departed"},{stationCode:"B",isHalt:true,lat:25,lng:78,distance:12,status:"upcoming",
scheduledArrival:new Date(now).toISOString(),scheduledDeparture:new Date(now+60000).toISOString()}],
geometry:{coordinates:[[24.9,78],[25,78]]}};

test("direct speed uses metres per second, integrates time and keeps zero",()=>{
 const r=newRide();
 tick(r,0,20);tick(r,5,20,100);
 assert.equal(r.speed,72);assert.equal(r.moving,5);assert.equal(r.distance,100);
 tick(r,10,0,150);tick(r,15,0,150);
 assert.equal(r.peak,72);assert.equal(r.speed,0);assert.equal(r.stopped,5);
});

test("Haversine fallback rejects jitter and close readings, then derives speed",()=>{
 const r=newRide();
 tick(r,0,null);assert.equal(r.speed,null);
 tick(r,0.3,null,2);assert.equal(r.speed,null);
 tick(r,2,null,4);assert.equal(r.speed,null);
 tick(r,5,null,100);assert.ok(Math.abs(72-r.speed)<.05);
 assert.ok(metres({lat:0,lng:179.999},{lat:0,lng:-179.999})<224);
});

test("stale, invalid and physically implausible positions are discarded",()=>{
 const r=newRide();
 assert.match(update(r,mk(),now+16000),/stale/);
 assert.match(update(r,mk(0,0,1e8),now),/Invalid/);
 tick(r,0,12);
 assert.match(update(r,mk(1,20,4000),now+1000),/jump/);
 assert.equal(r.last.time,now);
 tick(r,2,200,35);assert.equal(r.speed,null);
 tick(r,4,23,65,700);assert.equal(r.speed,null);
});

test("45 seconds near a scheduled stop, then sustained movement finalizes once",()=>{
 const r=newRide();
 for(let s=0;s<=45;s+=5)tick(r,s,0,0,5,train);
 assert.equal(r.halt.active,true);assert.equal(classify(r.halt,45),"scheduled");
 assert.equal(classify(r.halt,125),"extended");
 tick(r,50,2,7);tick(r,55,0,7);
 tick(r,60,3,10);tick(r,65,4,30);
 assert.equal(r.halts.length,0);
 const h=tick(r,70,5,55);
 assert.equal(h.seconds,60);assert.equal(h.start.time,now);
 tick(r,75,5,80);assert.equal(r.halts.length,1);
});

test("slow movement, tracking interruptions and GPS gaps cannot confirm stops",()=>{
 const r=newRide();
 for(let s=0;s<=60;s+=5)tick(r,s,1,s);
 assert.equal(r.halt,null);
 for(let s=65;s<=90;s+=5)tick(r,s,0,60);
 tick(r,111,0,60);assert.equal(r.halt.start.time,now+111000);
 interrupt(r);assert.equal(r.halt,null);assert.equal(r.speed,null);
});

test("drift, weak signal and stale train feeds cannot verify a station",()=>{
 const r=newRide();
 for(let s=0;s<=60;s+=5)tick(r,s,0,s);
 assert.equal(r.halt.active,false);
 tick(r,65,0,60,45);assert.equal(r.halt,null);
 const p={lat:25,lng:78,accuracy:15,time:now};
 assert.equal(context(p,null).at,undefined);
 assert.equal(context({...p,time:now+901000},train).at,null);
 assert.equal(context({...p,accuracy:50},train).at,null);
});

test("local history requires direction, matching segment and accuracy-adjusted radius",()=>{
 const start={lat:24.95,lng:78,time:now,accuracy:5};
 const h={start,context:context(start,train)};
 assert.equal(classify(h,50),"unscheduled");
 const record={...start,segment:"A>B"};
 assert.equal(nearby(h,record),true);
 assert.equal(nearby(h,{...record,segment:"B>A"}),false);
 assert.equal(nearby(h,{...record,segment:"C>D"}),false);
 assert.equal(nearby(h,{...record,lat:24.951}),false);
 assert.equal(nearby(h,{...record,accuracy:50}),false);
});

test("conditional durations exclude completed shorter halts and sparse tails",()=>{
 assert.equal(conditional(null,50),null);
 assert.equal(conditional({1:80,3:14},70),null);
 assert.deepEqual(conditional({1:80,3:20,8:5},90),{low:90,middle:90,high:390,within5:.8,n:25});
});

test("position-only fixes count the first measured interval and never count it twice", () => {
  const r = newRide();
  tick(r, 0, null);
  tick(r, 1, null, 20);
  tick(r, 5, null, 100);
  assert.ok(Math.abs(r.distance - 100) < 0.1);
  tick(r, 6, null, 120);
  assert.equal(r.moving, 5); // Displayed speed is held while the next interval is pending.
  tick(r, 7, null, 140);
  assert.equal(r.moving, 7);
  assert.ok(Math.abs(r.distance - 140) < 0.1);
  tick(r, 14, null, 140);
  assert.equal(r.stopped, 7);
  assert.ok(Math.abs(r.distance - 140) < 0.1);
});

test("switching speed sources counts movement once and leaves GPS gaps out", () => {
  const r = newRide();
  tick(r, 0, 20);
  tick(r, 1, null, 20);
  tick(r, 2, null, 40);
  tick(r, 4, 20, 80);
  assert.equal(r.moving, 4);
  assert.ok(Math.abs(r.distance - 80) < 0.1);
  tick(r, 21, null, 420);
  tick(r, 23, null, 460);
  assert.equal(r.moving, 6);
  assert.ok(Math.abs(r.distance - 120) < 0.1);
});

// Exercise the published event handlers with an intentionally out-of-order fetch.
async function historyPage() {
  const { runInNewContext } = require("node:vm");
  const { readFileSync } = require("node:fs");
  const controls = new Map(), pending = [];
  const element = () => ({
    value: "", append() {}, replaceChildren() {}, addEventListener() {}, setAttribute() {},
    createTHead: element, createTBody: element, insertRow: element,
    querySelector: element, removeAttribute() {}, options: [],
  });
  const $ = id => {
    if (!controls.has(id)) controls.set(id, element());
    return controls.get(id);
  };
  const stop = { seq: 1, name: "Stop", last: "2026-12-01", windows: {}, records: [], platforms: {} };
  const page = {
    $, text(id, value) { $(id).textContent = value; }, elt: element,
    window: element(), board: null, navigator: { onLine: true },
    document: {
      body: { classList: { toggle() {} } }, documentElement: {}, addEventListener() {},
      querySelectorAll: () => [], querySelector: element, createElement: element,
    },
    requestAnimationFrame: callback => callback(), Option: class {}, AbortSignal, AbortController, URLSearchParams,
    fetch(path, { signal }) {
      if (path.startsWith("/api/v7/history?"))
        return Response.json({ train: "12002", stops: { LAR: stop } });
      return new Promise((resolve, reject) => pending.push({ resolve, reject, signal }));
    },
  };
  runInNewContext(readFileSync(require.resolve("../public/tracker/client.js"),"utf8"),page);
  runInNewContext(readFileSync(require.resolve("../public/tracker/passenger.js"), "utf8"), page);
  $("pastNo").value = "12002";
  await $("showHistory").onclick();
  return { $, pending };
}

test("an earlier date query cannot overwrite a newer result or show an obsolete error", async () => {
  for (const failed of [false, true]) {
    const { $, pending } = await historyPage();
    const first = $("queryDates").onclick();
    $("fromDate").value = "2026-11-20";
    $("fromDate").oninput?.();
    const second = $("queryDates").onclick();
    pending[1].resolve(Response.json({ total: 0, items: [] }));
    await second;
    if (failed) pending[0].reject(Error("old request failed"));
    else pending[0].resolve(Response.json({ total: 5, median: 10, items: [] }));
    await first;
    assert.equal($("customNote").textContent, "0 observed arrivals");
  }
});

test("editing dates clears the previous lookup and rejects reversed ranges locally", async () => {
  const { $, pending } = await historyPage();
  const first = $("queryDates").onclick();
  $("toDate").value = "2025-01-01";
  $("toDate").oninput();
  assert.equal(pending[0].signal.aborted, true);
  pending[0].resolve(Response.json({ total: 9, items: [] }));
  await first;
  await $("queryDates").onclick();
  assert.equal(pending.length, 1);
  assert.match($("customNote").textContent, /dates in order/i);
});

test("a speed sensor returning mid-interval preserves the pending GPS displacement", () => {
  const r = newRide();
  tick(r, 0, null);
  tick(r, 1, null, 20);
  tick(r, 3, 18, 60);
  assert.ok(Math.abs(r.distance - 60) < 0.1);
  assert.equal(r.speed, 64.8);
  tick(r, 5, 18, 96);
  assert.equal(r.moving, 5);
  assert.ok(Math.abs(r.distance - 96) < 0.1);
});

test("long position-only rides keep a bounded display trail and consistent distance", () => {
  const r = newRide();
  for (let i = 0; i <= 3600; i++) tick(r, i, null, i * 15);
  assert.equal(r.samples.length, 120);
  assert.equal(r.moving, 3600);
  assert.ok(Math.abs(r.distance - 54000) < 1);
});

test("stationary fixes reject a conflicting high speed without adding distance",()=>{
 const r=newRide();
 tick(r,0,0,0);
 tick(r,5,24,0);
 assert.equal(r.distance,0);
 assert.equal(r.peak,0);
 assert.ok(!r.speed);
 tick(r,10,24,120);
 assert.equal(r.speed,86.4);
});

test("two accurate positions can override a frozen zero without counting noise",()=>{
  const r=newRide();
  tick(r,0,0,0,4);
  tick(r,5,0,80,4);
  assert.equal(r.source,"Estimated from movement");
  assert.ok(r.speed>56 && r.speed<60);
  assert.ok(Math.abs(r.distance-80)<1);
  tick(r,10,0,82,4);
  assert.equal(r.speed,0);
});

const { journeyProgress } = require("../public/tracker/journey.js");
test("route progress uses known distances and handles missing or uncertain positions", () => {
  const trip = { status: "running", currentLocation: { distanceFromOriginKm: 75 } };
  const stops = [10, 40, 110].map((distance,i) => ({
    distance, stationCode: "S"+i, status: i===2 ? "upcoming" : "departed"
  }));
  assert.equal(journeyProgress(trip,stops).fraction, .65);
  trip.currentLocation.distanceFromOriginKm=900;
  assert.equal(journeyProgress(trip,stops).fraction,.3);
  stops[1].distance=null;
  assert.equal(journeyProgress(trip,stops).fraction,.5);
  assert.equal(journeyProgress({status:"cancelled"},stops),null);
  assert.equal(journeyProgress({status:"completed"},stops).fraction,1);
  assert.equal(journeyProgress(trip,[]),null);
  stops.forEach(stop=>stop.status="upcoming");
  assert.equal(journeyProgress(trip,stops),null);
});

test("only simultaneous public archive reads are shared and failures can be retried", async () => {
  const { runInNewContext } = require("node:vm");
  const { readFileSync } = require("node:fs");
  let requests=0;
  const context={window:{},AbortSignal,async fetch(){
    requests++;
    if(requests===1) throw Error("unavailable");
    return Response.json({train:"12002"});
  }};
  runInNewContext(readFileSync(require.resolve("../public/tracker/client.js"),"utf8"),context);
  const { readJSON }=context.window.railClient;
  const url="/api/v7/history?train=12002";
  await assert.rejects(readJSON(url), /unavailable/);
  await Promise.all([readJSON(url),readJSON(url)]);
  assert.equal((await readJSON(url)).train,"12002");
  assert.equal(requests,2);
  await Promise.all([readJSON("/api/v7/live/config"),readJSON("/api/v7/live/config")]);
  assert.equal(requests,4);
});

const {sampleAt, stopState}=require("../public/tracker/trip.js");
const journeySample=require("../public/tracker/sample.json");
test("sample playback reaches the terminal and rewinds without altering the original report",()=>{
  const original=JSON.stringify(journeySample);
  const end=sampleAt(journeySample,9);
  assert.equal(end.trip.status,"completed");
  assert.equal(end.trip.currentLocation.stationCode,"RKMP");
  assert.equal(end.trip.delayMinutes,6);
  const back=sampleAt(journeySample,3);
  assert.equal(back.trip.route[4].provenance,"predicted");
  assert.equal(back.trip.currentLocation.stationCode,"MRA");
  assert.equal(back.trip.delayMinutes,12);
  assert.equal(JSON.stringify(journeySample),original);
  assert.throws(()=>sampleAt({...journeySample,sample:false},0),RangeError);
  assert.throws(()=>sampleAt(journeySample,10),RangeError);
});

test("My stop excludes skipped stations and handles changed and cancelled services",()=>{
  const t=sampleAt(journeySample,3).trip;
  const state=()=>stopState(t,t.route,6);
  assert.deepEqual(state(),{kind:"ahead",before:2});
  t.route[4].status="cancelled";
  t.route[5].status="diverted";
  assert.deepEqual(state(),{kind:"ahead",before:0});
  for(const [status,expected] of [["at-station","here"],["departed","passed"],["diverted","skipped"]]){
    t.route[6].status=status;
    assert.equal(state().kind,expected);
  }
  t.route[6].status="upcoming";
  t.status="completed";
  assert.equal(state().kind,"unknown");
  t.status="cancelled";
  assert.equal(state().kind,"skipped");
  assert.equal(stopState(t,t.route,-1),null);
});

const questions = require("../public/tracker/questions.js");
test("Ask RailAI reads typed and spoken numbers, including leading zeroes", () => {
  for(const [raw,number] of [
    ["Where is train 12004?", "12004"], ["train no. 1 2 0 0 4", "12004"],
    ["zero one two three four", "01234"], ["one two double zero four", "12004"], ["एक दो शून्य शून्य चार कहाँ है", "12004"],
    ["१२३४५ कहाँ है", "12345"], ["123456", "123456"]
  ]) assert.equal(questions.parse(raw).number,number,raw);
  for(const raw of ["1234","train 1200","12002 and 12004","1234567890","12002 12004"])
    assert.equal(questions.parse(raw).error,"number",raw);
  for(const raw of ["seat availability","PNR 1234567890","ticket price","OTP 123456","ई टिकट","me@example.org"])
    assert.equal(questions.parse(raw).error,"unsupported",raw);
});

test("Local intent classifier distinguishes current reports from history and directions", () => {
  for(const [intent,examples] of Object.entries({
    overview:["Tell me all about 12345", "केरल एक्सप्रेस", "What is 12002?","Gomti Express"],
    timing:["When will it reach Lalitpur?", "What is the timing of 12002?", "कब आएगी?", "next station"],
    coaches:["coach order","कोच क्रम"], service:["which days does it run", "return train", "How long does it take?"],
    location:["Where is it now?", "अभी कहाँ है?", "kahan hai"],
    delay:["How late is the train?", "How much delay?", "What is the delay?", "कितनी देर है", "is it on time?"],
    platform:["Which platform at Agra?", "कौन सा प्लेटफॉर्म", "PF"],
    history:["Average delay at LAR", "past journeys","औसत देरी"],
    speed:["How fast is it going?", "गति"], route:["all stations","train route", "कितनी दूरी"]
  })) for (const raw of examples) {
    assert.equal(questions.parse(raw).intent,intent,raw);
  }
  assert.equal(questions.parse("केरल एक्सप्रेस कहाँ है?").name,"kerala");
  assert.equal(questions.parse("Where is Vande Bharat Express?").name,"vande bharat");
  const q=questions.parse("When will Bhopal Shatabdi Express reach Lalitpur?");
  assert.equal(q.name,"bhopal shatabdi");
  assert.equal(q.stop,"lalitpur");
  assert.equal(questions.parse("Where is 12002 tomorrow").dateWord,"tomorrow");
});

test("Station mentions must match exactly one halt",()=>{
  const stops=[{stationCode:"LAR",stationName:"Lalitpur Jn"},{stationCode:"NDLS",stationName:"New Delhi"},{stationCode:"DLI",stationName:"Delhi Junction"}];
  for(const name of ["LAR","Lalitpur Junction","Lalitpur", questions.parse("ललितपुर कब आएगी").rest])
    assert.equal(questions.station(stops,name),stops[0]);
  assert.equal(questions.station(stops,"Delhi"),null);
  assert.equal(questions.station(stops,"Pune"),null);
});

// Fixed regression examples check both the topic and residual lookup words.
test("Ask RailAI preserves train and station context across common phrasings", () => {
  const checks = [
    ["Show me the live status of train 12002", "overview", ""],
    ["Is it cancelled?", "overview", ""],
    ["Where is my train right now?", "location", ""],
    ["which station is it at now?", "location", ""],
    ["अभी कहाँ है?", "location", ""],
    ["Is it on time?", "delay", ""],
    ["How much time has it recovered so far?", "delay", ""],
    ["What was the biggest delay?", "delay", ""],
    ["How late is it at Agra?", "delay", "agra"],
    ["How late will it be at Gwalior?", "delay", "gwalior"],
    ["आज ट्रेन कितनी लेट चल रही है?", "delay", ""],
    ["train 12002 kitna late hai", "delay", ""],
    ["What's the usual delay at Gwalior?", "history", "gwalior"],
    ["Last 7 days at Lalitpur", "history", "lalitpur"],
    ["Average delay at Agra over the last 90 days", "history", "agra"],
    ["पिछले ७ दिन में कितनी देरी हुई", "history", ""],
    ["Timings at New Delhi", "timing", "new delhi"],
    ["What time does it depart Agra?", "timing", "agra"],
    ["ग्वालियर पहुँचने में कितना समय है", "timing", "gwalior"],
    ["next station kaun sa hai", "timing", ""],
    ["What about my stop?", "timing", ""],
    ["Where is the last stop?", "timing", ""],
    ["How far is Bina?", "progress", "bina"],
    ["How many stops left before BPL?", "progress", "bpl"],
    ["How many km are left?", "progress", ""],
    ["कितनी दूरी बाकी है", "progress", ""],
    ["how long does it stay at Gwalior?", "dwell", "gwalior"],
    ["How long will it halt at Jhansi?", "dwell", "jhansi"],
    ["ललितपुर में कितनी देर रुकेगी", "dwell", "lalitpur"],
    ["List all the stops", "route", ""],
    ["route of 12002", "route", ""],
    ["what is its average speed?", "speed", ""],
    ["Which platform is it coming on?", "platform", ""],
    ["ललितपुर का प्लेटफॉर्म बताओ", "platform", "lalitpur"],
    ["Lalitpur ka platform kya hai", "platform", "lalitpur"],
    ["Is it running on Sundays?", "service", ""],
    ["Return train number", "service", ""],
    ["Show coach order", "coaches", ""],
    ["New Delhi से Gwalior तक", "section", "new delhi gwalior"],
    ["distance from Agra to Lalitpur", "section", "agra lalitpur"],
  ];
  for (const [raw, intent, rest] of checks) {
    const p = questions.parse(raw);
    assert.deepEqual([p.intent, p.rest], [intent, rest], raw);
  }
  assert.equal(questions.parse("When will we reach my stop?").focus, "mine");
  assert.equal(
    questions.parse("when does it reach the destination?").focus,
    "last",
  );
  assert.equal(questions.parse("first station").focus, "first");
  assert.deepEqual(questions.parse("How far from New Delhi to Bina?").leg, [
    "new delhi",
    "bina",
  ]);
  assert.equal(questions.parse("average delay last 365 days").window, "365");
  assert.equal(questions.parse("पिछले ७ दिन में कितनी देरी हुई").window, "7");
  assert.equal(questions.parse("history for 15 days").error, "period");
  assert.equal(questions.parse("does it run on Thursday?").weekday, "thu");
});
const { railFacts } = require("../public/tracker/journey.js");
test("Delay changes use recorded arrivals only and cap recovery at the peak", () => {
  const sample = require("../public/tracker/sample.json");
  const initial = railFacts.analyze(sample.trip);
  assert.equal(initial.peak.delay, 12);
  assert.equal(initial.worst.change, 4);
  assert.equal(initial.recovered, 0);
  assert.equal(initial.progress.remaining, 434);
  assert.equal(initial.upcoming, 6);
  assert.equal(railFacts.analyze(sample.trip), initial);
  const replay = sampleAt(sample, 6).trip;
  const later = railFacts.analyze(replay);
  assert.equal(later.recovered, 3);
  assert.equal(later.gain.change, -2);
  const early = structuredClone(replay);
  early.route[6].actualArrival = "2026-11-02T11:15:00+05:30";
  assert.equal(railFacts.analyze(early).recovered, 12);
  const suspect = structuredClone(early);
  suspect.lastUpdatedAt = "2026-11-02T09:01:00+05:30";
  suspect.route[2].status = "cancelled";
  assert.deepEqual(
    railFacts.analyze(suspect).observations.map((s) => s.code),
    ["MTJ", "MRA"],
  );
  assert.equal(
    railFacts.analyze({ status: "cancelled", route: [] }).full,
    null,
  );
});
test("Sections cross midnight and ignore skipped intermediate halts", () => {
  const a = {
    distance: 10,
    scheduledDeparture: "2027-01-02T23:50:00+05:30",
    actualDeparture: "2027-01-03T00:05:00+05:30",
    provenance: "observed",
    status: "departed",
  };
  const b = {
    distance: 100,
    scheduledArrival: "2027-01-03T01:20:00+05:30",
    actualArrival: "2027-01-03T01:26:00+05:30",
    provenance: "observed",
    status: "at-station",
  };
  const stops = [
    a,
    { status: "cancelled" },
    { status: "diverted" },
    { status: "departed" },
    b,
  ];
  assert.deepEqual(railFacts.section(stops, a, b), {
    km: 90,
    planned: 90,
    speed: 60,
    elapsed: 81,
    stopsBetween: 1,
  });
  assert.equal(railFacts.section(stops, b, a), null);
  assert.equal(railFacts.section(stops, a, stops[1]), null);
  delete a.scheduledDeparture;
  assert.equal(railFacts.section(stops, a, b).planned, null);
  assert.equal(railFacts.section(stops, a, b).speed, null);
  assert.equal(railFacts.dwell({}), null);
  assert.equal(
    railFacts.dwell({
      scheduledArrival: b.scheduledArrival,
      scheduledDeparture: "2027-01-03T01:25:00+05:30",
    }),
    5,
  );
});
test("Reported times survive expiry while estimates and future platforms do not", () => {
  const data = { trip: { status: "running" } };
  const now = Date.parse("2027-01-02T15:00:00Z");
  const s = {
    provenance: "predicted",
    status: "upcoming",
    platform: "2",
    scheduledArrival: "2027-01-02T14:52:00Z",
    actualArrival: "2027-01-02T15:01:00Z",
  };
  assert.equal(railFacts.estimate(s, data, true, now)[0], s.actualArrival);
  assert.equal(railFacts.estimate(s, data, true, now + 60000)[0], null);
  assert.equal(railFacts.estimate(s, data, false, now)[0], null);
  assert.equal(railFacts.platform(s, data, false), null);
  const past = { ...s, provenance: "observed", status: "departed" };
  assert.equal(
    railFacts.estimate(past, data, false, now + 120000)[0],
    past.actualArrival,
  );
  assert.equal(railFacts.platform(past, data, false), "2");
  data.trip.status = "cancelled";
  assert.equal(railFacts.platform(s, data, true), null);
  assert.equal(railFacts.estimate(s, data, true, now)[0], null);
});
test("Archive halt medians handle even, odd and empty histograms", () => {
  assert.equal(railFacts.dwellStats({}), null);
  assert.deepEqual(railFacts.dwellStats({ 1: 1, 3: 1, 6: 2 }), {
    count: 4,
    median: 4.5,
  });
  assert.deepEqual(railFacts.dwellStats({ 0: 2, 3: 1, 5: 2 }), {
    count: 5,
    median: 3,
  });
});
test("The directory reuses successful results and expires them without storing requests on disk", async () => {
  const { runInNewContext } = require("node:vm");
  const { readFileSync } = require("node:fs");
  let calls = 0,
    now = 0;
  const context = {
    window: {},
    Date: { now: () => now },
    async fetch() {
      calls++;
      return Response.json({ matches: [{ number: "12345" }] });
    },
  };
  runInNewContext(
    readFileSync(require.resolve("../public/tracker/client.js"), "utf8"),
    context,
  );
  const { findTrains, clearDirectory } = context.window.railClient;
  await findTrains("kerala");
  await findTrains("kerala");
  assert.equal(calls, 1);
  now = 300001;
  await findTrains("kerala");
  clearDirectory();
  await findTrains("kerala");
  assert.equal(calls, 3);
});
