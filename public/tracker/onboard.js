// Web tracking stays in the page. The train feed never consumes a phone fix.
(function () {
  "use strict";
  const rad = Math.PI / 180;
  const freshFor = 15000;
  const limits={still:2,seconds:45,resume:6};
  const valid = p => Number.isFinite(p?.lat)&&Math.abs(p.lat)<=90&&Number.isFinite(p.lng)&&Math.abs(p.lng)<=180;
  function metres(a,b) {
    const x=Math.sin((a.lat-b.lat)*rad/2)**2+
      Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin((a.lng-b.lng)*rad/2)**2;
    return 12742000*Math.asin(Math.sqrt(Math.min(1,x)));
  }
  function bearing(a,b) {
    const dl=(b.lng-a.lng)*rad;
    return (Math.atan2(Math.sin(dl)*Math.cos(b.lat*rad),
      Math.cos(a.lat*rad)*Math.sin(b.lat*rad)-Math.sin(a.lat*rad)*Math.cos(b.lat*rad)*Math.cos(dl))/rad+360)%360;
  }
  function newRide(){
    return {peak:null, distance:0, moving:0, stopped:0, samples:[], halts:[],speed:null,halt:null,acceleration:null,heading:null};
  }
  function interrupt(r){
    r.anchor=r.previous=r.halt=r.speed=r.acceleration=r.heading=null;
  }
  // Return a single measured interval. A temporarily displayed speed is
  // never a second measurement of the same stretch of track.
  function displacement(start, point){
    const seconds=(point.time-start.time)/1000;
    const distance=metres(start,point);
    const jitter=Math.max(4,point.accuracy+start.accuracy);
    if(seconds>=2 && distance>jitter){
      if(distance/seconds>100)return {reset:true};
      return {seconds,speed:distance*3.6/seconds};
    }
    if(seconds>=7 && distance<=jitter && point.accuracy<=15 && start.accuracy<=15)
      return {seconds,speed:0};
    return seconds>15 ? {reset:true} : null;
  }

  function addInterval(r, seconds, speed){
    if(speed<limits.still)r.stopped+=seconds;
    else {r.moving+=seconds;r.distance+=seconds*speed/3.6;}
  }
  function update(r,pos,now){
    const c=pos.coords;
    const p={lat:c.latitude,lng:c.longitude,accuracy:c.accuracy,time:pos.timestamp};
    if(!valid(p)||!Number.isFinite(p.accuracy)||!(p.accuracy>0&&p.accuracy<=5000)||!Number.isFinite(p.time)||p.time>now+1000||now-p.time>freshFor) return "Invalid or stale location";
    if(r.last && p.time<=r.last.time) return "Old reading";
    let prev=r.previous;
    let dt=prev?(p.time-prev.time)/1000:0;
    if(prev&&dt<.75)return "Too soon";
    if(dt>freshFor/1000) {interrupt(r);prev=null;dt=0;}
    if(prev&&metres(prev,p)>100*dt+prev.accuracy+p.accuracy)return "Location jump ignored";
    r.last=p;
    if(p.accuracy>40){
      interrupt(r);
      return "Approximate location";
    }
    const old=r.speed, start=r.anchor;
    // A high speed from a stationary pair of precise fixes is not a travel interval.
    const spike=prev && dt>=5 && c.speed>=10 && c.speed<=100 &&
      c.speed*dt>4*(p.accuracy+prev.accuracy) && metres(prev,p)<=p.accuracy+prev.accuracy;
    // Some devices return a frozen zero speed even after a precise, sustained displacement.
    const frozen=prev && old===0 && dt>=5 && c.speed===0 && p.accuracy<=15 && prev.accuracy<=15 &&
      metres(prev,p)>Math.max(15,3*(p.accuracy+prev.accuracy));
    const direct=Number.isFinite(c.speed)&&c.speed>=0&&!spike&&!frozen;
    if(direct&&c.speed>100){
      interrupt(r);return "Speed out of range";
    }
    // If a sensor starts reporting speed mid-interval, finish the pending
    // position measurement before switching back to the device speed.
    const pending=start && (!direct || start!==prev || old===null);
    const measured=pending ? displacement(start,p) : null;
    let speed=direct ? c.speed*3.6 : measured?.speed ?? null;
    if(!start || direct || measured)r.anchor=p;
    else if(p.time-start.time<=3000 && r.source==="Estimated from movement")
      speed=old;
    r.previous=p;
    r.speed=speed;
    r.acceleration=null;
    r.source=direct?"Device speed":"Estimated from movement";
    r.heading=speed>=limits.resume?(Number.isFinite(c.heading)&&c.heading>=0&&c.heading<360?c.heading:
      start&&metres(start,p)>p.accuracy+start.accuracy?bearing(start,p):null):null;
    if(speed!==null){
      r.peak=Math.max(r.peak??0,speed);
      if(prev&&old!==null&&(direct||measured?.seconds))
        r.acceleration=(speed-old)/3.6/(measured?.seconds||dt);
      if(measured?.seconds)addInterval(r,measured.seconds,measured.speed);
      else if(direct&&prev&&old!==null&&!measured?.reset)
        addInterval(r,dt,(speed+old)/2);
    }
    r.samples.push({...p,speed});
    if(r.samples.length>120)r.samples.shift();
    return speed===null?"Waiting for movement":r.source;
  }

  // Equirectangular projection on short line segments in the Indian rail network.
  function routeDistance(p, line){
    let best=Infinity;
    for(let i=1;i<line.length;i++){
      const a=line[i-1],b=line[i],c=Math.cos(p.lat*rad);
      const x=(a[1]-p.lng)*c,y=a[0]-p.lat,dx=(b[1]-a[1])*c,dy=b[0]-a[0];
      const t=Math.min(1,Math.max(0,-(x*dx+y*dy)/(dx*dx+dy*dy||1)));
      best=Math.min(best,Math.hypot(x+dx*t,y+dy*t)*111195);
    }
    return best;
  }

  function context(p,trip){
    if(!trip||!p)return {};
    const stops=trip.route.filter(s=>s.isHalt&&valid(s)&&!["cancelled","diverted"].includes(s.status));
    const next=stops.find(s=>s.status==="upcoming");
    const prior=stops[stops.indexOf(next)-1];
    let nearest,dist=Infinity;
    for(const stop of stops){
      const d=metres(p,stop);
      if(d<dist){nearest=stop;dist=d;}
    }
    const rail=trip.geometry?.coordinates;
    const offset=rail?.length>1?routeDistance(p,rail):null;
    const good=p.accuracy<=25&&trip.status==="running"&&trip.isLive&&trip.trackingMode==="real-time"
      &&Math.abs(Date.parse(trip.lastUpdatedAt)-p.time)<=900000;
    const at=good&&dist+p.accuracy<=300&&[next,prior].includes(nearest)?nearest:null;
    const segment=good&&prior&&next&&offset!==null&&offset+p.accuracy<=100&&
      metres(p,next)+metres(p,prior)<=1200*(next.distance-prior.distance)
        ?prior.stationCode+">"+next.stationCode:null;
    const dwell=at?(Date.parse(at.scheduledDeparture)-Date.parse(at.scheduledArrival))/1000:null;
    return {nearest,dist,next,at,segment,offset,dwell:Number.isFinite(dwell)&&dwell>0?dwell:null};
  }
  function detect(r, trip, cfg=limits){
    const p=r.last;
    if(!p||p.accuracy>25){r.halt=null;return null;}
    const v=r.speed;
    if(v===null){
      // Short displacement intervals give no speed. They cannot confirm a stop.
      if(r.halt&&p.time-r.halt.seen>9000)r.halt=null;
      return null;
    }
    let h=r.halt;
    if(h&&!h.active&&(v>=cfg.still||metres(h.start,p)>35)){r.halt=h=null;}
    if(!h&&v<cfg.still){
      h=r.halt={start:p,seen:p.time,count:0,restart:[],active:false,context:context(p,trip)};
    }
    if(!h)return null;
    h.seen=p.time;
    if(v<cfg.still&&metres(h.start,p)<=35){
      h.count++;
      if(!h.active&&h.count>=5&&(p.time-h.start.time)>=cfg.seconds*1000)h.active=true;
    }
    if(!h.active)return null;
    if(v>=cfg.resume)h.restart.push(p);else h.restart=[];
    if(h.restart.length>=3&&metres(h.start,p)>25){
      h.end=h.restart[0].time;
      h.seconds=(h.end-h.start.time)/1000;
      r.halt=null;
      r.halts.push(h);
      if(r.halts.length>50)r.halts.shift();
      return h;
    }
    if(metres(h.start,p)>100&&v<cfg.resume)r.halt=null;
    return null;
  }
  function classify(h,sec){
    if(h.context.at)return h.context.dwell&&sec>h.context.dwell+60?"extended":"scheduled";
    return h.context.segment&&h.context.dist>500?"unscheduled":"unknown";
  }

  // A halt that lasted three minutes cannot be matched to a two-minute stop.
  function conditional(counts,elapsed){
    const bins=Object.entries(counts||{}).map(([minutes,count])=>[Number(minutes)*60-elapsed,count])
      .filter(([left,n])=>left>0&&Number.isFinite(left)&&Number.isInteger(n)&&n>0).sort((a,b)=>a[0]-b[0]);
    const n=bins.reduce((sum,x)=>sum+x[1],0);
    if(n<15)return null;
    function q(frac){
      let seen=0;
      return bins.find(([,count])=>(seen+=count)>=n*frac)[0];
    }
    return {n,low:q(.1),middle:q(.5),high:q(.9),within5:bins.filter(x=>x[0]<=300).reduce((sum,x)=>sum+x[1],0)/n};
  }
  function nearby(h,record){
    return !!h.context.segment&&record.segment===h.context.segment&&valid(record)
      &&record.accuracy<=25&&metres(record,h.start)+h.start.accuracy+record.accuracy<=100;
  }

  if(typeof module!=="undefined"&&module.exports){
    module.exports={newRide,interrupt,metres,update,context,detect,classify,conditional,nearby};return;
  }
  const root=document.getElementById("onboard");
  if(!root)return;
  root.innerHTML=`
  <div class="ride-head">
    <svg class="ride-icon" aria-hidden="true" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="2.3"><path d="M5 24a13 13 0 1 1 22 0M7 16h2m1-6 2 2m4-5v3m9 6h-2m-7 3 6-8"/><circle cx="16" cy="19" r="2"/></svg>
    <div><strong data-hi="यात्रा की गति">Onboard speedometer</strong><small id="ride-note">Use this phone’s GPS or network location while the page is open.</small></div>
    <div class="ride-actions"><button id="ride-start" type="button" aria-controls="ride-panel" aria-expanded="false">Start ride</button>
    <button type="button" id="ride-stop" hidden>Stop</button></div>
  </div>
  <p id="ride-error" role="alert" hidden></p>
  <div id="ride-panel" hidden>
    <div class="ride-display">
      <div class="ride-dial">
        <svg viewBox="0 0 220 139" aria-hidden="true">
          <path id="ride-base" pathLength="240" d="M22 115a90 90 0 1 1 176 0"/>
          <path id="ride-progress" pathLength="240" stroke-dasharray="0 240" d="M22 115a90 90 0 1 1 176 0"/>
          <g fill="#bcdcd9" font-size="11" text-anchor="middle">
            <text x="22" y="136">0</text><text x="53" y="62">60</text>
            <text x="110" y="31">120</text><text x="167" y="62">180</text><text x="198" y="136">240+</text>
            <text id="ride-speed" x="110" y="100" fill="white" font-weight="700" font-size="52">—</text>
            <text x="110" y="120" font-size="13">km/h</text>
          </g>
        </svg>
        <div id="ride-quality">Speed unavailable</div>
      </div>
      <div class="ride-metrics">
        <div><small data-hi="औसत">Average</small><b id="ride-average">—</b></div>
        <div><small data-hi="अधिकतम गति">Top speed</small><b id="ride-top">—</b></div>
        <div><small data-hi="पिछला मिनट">Last minute</small><b id="ride-recent">—</b></div>
        <div><small data-hi="दूरी">Distance</small><b id="ride-km">—</b></div>
        <div><small data-hi="चलते हुए">Moving</small><b id="ride-moving">—</b></div>
        <div><small data-hi="रुके हुए">Stationary</small><b id="ride-still">—</b></div>
        <div class="ride-chart"><small id="ride-change">Recent speed · km/h</small>
        <svg aria-label="Recent speed readings" role="img" viewBox="0 0 320 46" preserveAspectRatio="none"><path id="ride-spark" stroke="#06897c" stroke-width="2.5" fill="none"/></svg></div>
      </div>
    </div>
    <div class="ride-body">
      <div id="ride-fix"></div><small id="ride-coords"></small>
      <p id="ride-route"></p>
      <div class="ride-shield"><b>SHIELD</b><span id="ride-state" role="status">Waiting for a reliable signal</span><p id="ride-estimate"></p></div>
      <div class="ride-options"><button id="ride-locate" type="button" disabled>Show my position</button><button id="ride-follow" type="button" hidden>Follow</button>
      <small>Opening the map requests tiles for this area from OpenStreetMap.</small></div>
      <div id="ride-map" hidden></div>
      <details><summary>Readings, halts & privacy</summary>
        <p>Speed reflects your device. It cannot verify a train’s location. The browser may combine GPS, mobile networks and Wi-Fi. It does not expose cell tower IDs. Keep this page visible. Gaps aren’t counted.</p>
        <p>Stop clears this session. Saving past halts is optional. No GPS coordinates are sent to RailAI.</p>
        <label><input type="checkbox" id="ride-remember" autocomplete="off"/>Keep completed route-matched halt locations on this device for up to 7 days</label>
        <button id="ride-clear" type="button">Delete saved halts</button>
        <p id="ride-log"></p>
        <ol id="ride-readings"></ol>
      </details>
    </div>
  </div>`;
  const el=id=>root.querySelector("#ride-"+id);
  const show=(id,value)=>{if(el(id).textContent!==value)el(id).textContent=value};
  const fmt=v=>Number.isFinite(v)?Math.round(v)+" km/h":"—";
  function duration(sec){
    const s=Math.round(sec);
    return (s>=3600?Math.floor(s/3600)+"h ":"")+(s>=60?Math.floor(s%3600/60)+"m ":"")+(s%60)+"s";
  }
  const stamp=t=>new Date(t).toLocaleTimeString("en-GB",{timeZone:"Asia/Kolkata"})+" IST";
  const storageKey="railai-shield-local";
  let ride=newRide(),trip=null,dwells={},watch=null,version=0,open=false,quality="",timer;
  let map,dot,ring,line,follow=false;
  function saved(){
    try{
      const now=Date.now();
      const list=JSON.parse(localStorage.getItem(storageKey)||"[]").filter(x=>x.end>now-7*86400000&&x.end<now);
      if(list.length)localStorage.setItem(storageKey,JSON.stringify(list));
      else localStorage.removeItem(storageKey);
      return list;
    }catch{return [];}
  }
  function saveHalt(h){
    if(!trip||!h.context.segment||!el("remember").checked)return;
    const record={...h.start,segment:h.context.segment,number:trip.trainNumber,day:trip.startDate,seconds:h.seconds,end:h.end};
    try{localStorage.setItem(storageKey,JSON.stringify([...saved().slice(-99),record]));}
    catch{el("remember").checked=false;warn("This browser cannot save halt history.");}
  }
  function clearHistory(){
    el("remember").checked=false;
    try{localStorage.removeItem(storageKey);warn("Saved halts deleted.");}
    catch{warn("Clear site data in browser settings to remove saved halts.");}
    if(ride.halt)ride.halt.matches=[];
    display();
  }
  el("clear").onclick=clearHistory;
  el("remember").onchange=()=>{
    if(!el("remember").checked)clearHistory();
    else if(ride.halt)ride.halt.matches=undefined;
  };
  saved(); // Purge expired opt-in history on first access.

  function trace(){
    line?.remove();line=null;
    if(map&&trip?.geometry?.coordinates?.length>1)
      line=L.polyline(trip.geometry.coordinates,{weight:4,color:"#06776f"}).addTo(map);
  }
  function position(){
    const p=ride.last;
    if(!map||!p)return;
    const ll=[p.lat,p.lng];
    const old=Date.now()-p.time>freshFor||watch===null;
    dot.setLatLng(ll).setStyle({fillColor:old?"#687381":"#1b66df"});
    dot.bindTooltip(old?"Last known phone position":"This phone");
    ring.setLatLng(ll).setRadius(p.accuracy);
    if(follow)map.panTo(ll,{animate:false});
  }
  function following(enable){follow=enable;show("follow",enable?"Following · pause":"Follow");el("follow").setAttribute("aria-pressed",enable);}
  function hideMap(){
    map?.remove();map=line=dot=ring=null;
    el("map").hidden=true;el("follow").hidden=true;show("locate","Show my position");
  }
  el("locate").onclick=()=>{
    if(map){hideMap();return;}
    if(!window.L||!ride.last)return;
    const p=ride.last;
    const ll=[p.lat,p.lng];
    el("map").hidden=false;
    map=L.map(el("map"),{scrollWheelZoom:false}).setView(ll,p.accuracy>500?11:14);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
    trace();
    ring=L.circle(ll,{color:"#1b66df",weight:1,radius:p.accuracy}).addTo(map);
    dot=L.circleMarker(ll,{color:"#fff",weight:3,radius:8,fillOpacity:1}).addTo(map);
    following(true);position();
    map.on("dragstart",()=>following(false));
    el("follow").hidden=false;show("locate","Close map");
  };
  el("follow").onclick=()=>{following(!follow);position();};

  function shield(){
    const h=ride.halt;
    const last=ride.halts.at(-1);
    show("estimate","");
    if(!h?.active){
      show("state",watch===null?"Paused":ride.speed===null?"Waiting for a reliable speed":
        h?"Checking for a halt":ride.speed<limits.resume?"Slow movement":last?"Moving again · last halt "+duration(last.seconds):"Moving");
      return;
    }
    const elapsed=(h.seen-h.start.time)/1000;
    const kind=classify(h,elapsed);
    const title={extended:"Beyond scheduled dwell",scheduled:"Near a scheduled stop",unscheduled:"Possible unscheduled stop",unknown:"Phone stationary"};
    show("state",title[kind]+(h.context.at?" · "+h.context.at.stationName:""));
    let msg=duration(elapsed)+" stationary. Cause unknown.";
    if(!h.matches&&el("remember").checked) h.matches=saved().filter(x=>nearby(h,x)&&!(x.number===trip?.trainNumber&&x.day===trip?.startDate));
    if(h.matches?.length){
      const same=h.matches.filter(x=>x.number===trip?.trainNumber);
      msg+=" Within 100 m on this segment, "+same.length+" previous stops on this service and "+(h.matches.length-same.length)+" on others. Last recorded "+duration(h.matches.at(-1).seconds)+".";
    }
    const estimate=conditional(dwells[h.context.at?.stationCode]?.dwell,elapsed);
    if(!estimate)msg+=" Insufficient history to estimate time remaining.";
    else {
      msg+=" In "+estimate.n+" longer scheduled stops here, typical time left was "+duration(estimate.middle)+
        " (middle 80% from "+duration(estimate.low)+" to "+duration(estimate.high)+"). "+
        Math.round(estimate.within5*100)+"% resumed within five minutes.";
      // Never add elapsed time to an ETA that already reflects the halt.
      const base=Date.parse(h.context.at.scheduledDeparture);
      if(base>0&&trip){
        const earliest=h.seen+estimate.middle*1000;
        const mins=Math.round((earliest-base)/60000);
        msg+=" Estimated departure "+stamp(earliest)+" ("+(mins===0?"on time":Math.abs(mins)+" min "+(mins>0?"late":"early"))+").";
      }
    }
    show("estimate",msg);
  }

  function display(){
    const p=ride.last,v=ride.speed;
    const recent=ride.samples.filter(x=>Date.now()-x.time<60000&&x.speed!==null);
    show("speed",v===null?"—":Math.round(v));
    show("quality",v===null?"Speed unavailable":ride.source);
    el("progress").setAttribute("stroke-dasharray",Math.min(240,v??0)+" 240");
    const total=ride.moving+ride.stopped;
    show("average",fmt(total?ride.distance*3.6/total:null));
    show("top",fmt(ride.peak));
    show("recent",fmt(recent.reduce((sum,x)=>sum+x.speed,0)/recent.length));
    show("km",(ride.distance/1000).toFixed(2)+" km");
    show("moving",duration(ride.moving));show("still",duration(ride.stopped));
    const a=ride.acceleration;
    show("change","Recent speed"+(a===null?" · km/h":" · "+(a>0?"+":"")+a.toFixed(1)+" m/s²"));
    let previous=null;
    const graph=ride.samples.map((x,i)=>{
      if(x.speed===null){previous=null;return "";}
      const pen=previous&&x.time-previous.time<=freshFor?"L":"M";
      previous=x;
      return pen+(320*i/Math.max(1,ride.samples.length-1)).toFixed(1)+" "+(44-42*x.speed/Math.max(30,ride.peak)).toFixed(1);
    }).join("");
    el("spark").setAttribute("d",graph);
    const stale=p&&(Date.now()-p.time>freshFor||watch===null);
    show("fix",(navigator.onLine?"Online":"Offline")+" · "+(stale?"Last known position":quality)+(p?" · ±"+Math.ceil(p.accuracy)+" m":""));
    show("coords",p?p.lat.toFixed(5)+", "+p.lng.toFixed(5)+" · "+stamp(p.time)+(ride.heading===null?"":" · "+Math.round(ride.heading)+"°"):"");
    el("locate").disabled=!window.L||!p;
    const ctx=context(p,trip);
    const route=trip?.route||[];
    const remaining=route.at(-1)?.distance-trip?.currentLocation?.distanceFromOriginKm;
    const note=ctx.nearest?"Nearest route halt · "+ctx.nearest.stationName+" ("+(ctx.dist/1000).toFixed(1)+" km)"+
      (ctx.next?" · Next per feed "+ctx.next.stationName:"")+(remaining>=0?" · "+Math.round(remaining)+" km left per feed":"")+
      (ctx.offset>500+p.accuracy?" · Phone appears off route":""):trip?"":"Search for a train to compare your position with its route.";
    show("route",note);
    shield();
    show("log",ride.halts.length?ride.halts.map(h=>stamp(h.start.time)+" · "+duration(h.seconds)+" · "+classify(h,h.seconds)).join(" / "): "No completed halts on this ride.");
    el("readings").replaceChildren(...ride.samples.slice(-5).reverse().map(s=>{
      const li=document.createElement("li");li.textContent=stamp(s.time)+" · "+fmt(s.speed)+" · ±"+Math.round(s.accuracy)+" m";return li;
    }));
  }
  function warn(msg){show("error",msg);el("error").hidden=!msg;}
  function haltComplete(h){
    saveHalt(h);
    if(!trip||!h.context.segment||!h.context.at)return;
    window.dispatchEvent(new CustomEvent("railai-halt",{detail:{
      station:h.context.at.stationCode,duration:Math.round(h.seconds),at:new Date(h.start.time).toISOString(),kind:classify(h,h.seconds)
    }}));
  }
  function receive(pos){
    const result=update(ride,pos,Date.now());
    if(["Too soon","Old reading"].includes(result))return;
    if(ride.last?.time!==pos.timestamp){
      interrupt(ride);quality=result;display();return;
    }
    quality=result;
    const done=detect(ride,trip);
    if(done)haltComplete(done);
    position();display();
  }
  function controls(){
    el("panel").hidden=!open;
    el("start").setAttribute("aria-expanded",open);
    show("start",!open?"Start ride":watch===null?"Resume":"Pause");
    el("stop").hidden=!open;
    show("note",open?"This phone only · keep the page visible. Stop clears this ride.":"Use this phone’s GPS or network location while the page is open.");
  }
  function pause(){
    version++;
    clearInterval(timer);
    if(watch!==null)navigator.geolocation.clearWatch(watch);
    watch=null;interrupt(ride);quality="Paused";controls();position();display();
  }
  function stop(){
    pause();open=false;ride=newRide();el("remember").checked=false;
    hideMap();controls();warn("");display();
  }
  function begin(){
    warn("");
    if(!window.isSecureContext||!navigator.geolocation){warn("Location needs HTTPS and a supported device.");return;}
    window.railClient.loadMaps();
    const id=++version;
    open=true;quality="Finding your position";
    try{
      watch=navigator.geolocation.watchPosition(
        p=>{if(version===id)receive(p);},
        e=>{
          if(version!==id)return;
          if(e.code===1){stop();warn("Location permission denied. Allow location in browser settings to start a ride.");}
          else {interrupt(ride);quality=e.code===3?"Location timed out · retrying":"Signal unavailable · retrying";display();}
        },
        {enableHighAccuracy:true,timeout:18000,maximumAge:0}
      );
      timer=setInterval(()=>{
        if(ride.last&&Date.now()-ride.last.time>freshFor){interrupt(ride);position();}
        display();
      },3000);
      controls();display();
    }catch{stop();warn("Could not access location. Check this device’s location settings.");}
  }
  el("start").onclick=()=>watch===null?begin():pause();
  el("stop").onclick=stop;
  document.addEventListener("visibilitychange",()=>{if(document.hidden&&watch!==null)pause();});
  window.addEventListener("pagehide",stop);
  window.onboardTrip=data=>{
    const t=data?.sample?null:data?.trip;
    if(t?.trainNumber!==trip?.trainNumber||t?.startDate!==trip?.startDate){
      if(open&&trip){stop();warn("The selected journey changed. Start a new ride when ready.");}
      ride.halt=null;
      dwells={};
      if(t){
        fetch("/api/v7/history?train="+encodeURIComponent(t.trainNumber)).then(r=>r.ok?r.json():null).then(result=>{
          if(trip?.trainNumber===t.trainNumber)dwells=result?.stops||{};
        }).catch(()=>{});
      }
    }
    trip=t;
    trace();
    if(open)display();
  };
})();
