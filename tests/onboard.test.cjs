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
