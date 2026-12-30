"use strict";

// Local prospective data is fetched only by the session-bound app, never exported.
function forward55() {
  const study=globalThis.EquitAI.research55;
  const tabs=["Today","Calendar","Forecast","Journal","Models","Calibration","Errors","Evidence","Market","Health"];
  const names={errors:"Forecast errors",month:"Same month",pooled:"All history",logistic:"Logistic",
    blend:"Equal mix",headline:"Prior headline",core:"Headline + core"};
  const units=["40","50","60","70","80"];
  const stamp=s=>s?esc(s.slice(0,16).replace("T"," "))+" UTC":"Unknown";
  const link=(href,label)=>/^https:\/\/[a-z0-9.-]+\//i.test(href)?
    `<a href="${esc(href)}" rel="noopener noreferrer" target="_blank">${esc(label)} ↗</a>`:esc(label);
  const clock = (s)=>`<span class="fcCountdown" data-clock="${esc(s)}"></span>`;
  const dayNow=()=>new Intl.DateTimeFormat("sv-SE",{timeZone:"America/New_York"}).format(new Date());
  const card=(title,body,meta="")=>`<section class="card stack">${heading(title,meta)}${body}</section>`;
  const nav=(i,label=tabs[i])=>`<button data-fc="${i}">${esc(label)}</button>`;
  const list=(name,label,values,selected)=>`<label>${label}<select id="fc${name}">${choose(values,selected)}</select></label>`;
  const bars = series=>`<div class="fcBars">${series.map(([label,p,display])=>`<div><span>${label}</span>
    <div><i style="width:${100*Math.max(0,Math.min(1,p))}%"></i></div><b>${display||pct(p,1)}</b></div>`).join("")}</div>`;
  let live=null,page=0,lead="afternoon",cut="60",source="new",method="errors",selected="",message="",working=false;
  let month=dayNow().slice(0,7),chosen=dayNow(),filter="all",tick;
  main.innerHTML=title("Forecast center","New York · Public evidence · Paper only",
    button("go:eventDesk","Event intelligence")+button("go:forward","Manual journal"))+
    `<div id="fc55" class="stack"><div class="fcNav" role="group" aria-label="Forecast views">
    ${tabs.map((t,i)=>nav(i)).join("")}</div><div id="fcMessage" role="status"></div>
    <div class="stack" id="fcView"></div></div>`;
  const root=$("#fc55"), view=$("#fcView"), status=$("#fcMessage");
  const cases=()=>live?.rows||[];
  const obs=()=>live?.observations||[];
  const current=()=>cases().find(r=>r.case===selected)||cases().at(-1);
  const pending=()=>cases().filter(r=>["pending","awaiting evidence"].includes(r.status));
  const events=()=>[...study.calendar.map(([name,date])=>({name,date,day:date.slice(0,10)})),
    ...cases().map(r=>({name:"Central Park · "+r.lead+" · "+r.status,day:r.day,key:r.case}))];
  const localClock=t=>new Date(t).toLocaleString(undefined,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit",second:"2-digit",timeZoneName:"short"});
  function station(){
    const s=live?.station;
    if(!s)return "";
    const panels=Object.entries(s.feeds).map(([key,f])=>{
      const label={forecast:"Point forecast",climate:"Climate report",hourly:"Station reading"}[key];
      return `<div class="fcSignal">
        <div class="split"><strong>${label}</strong>${tag(esc(f.result),["recorded","unchanged"].includes(f.result)?"green":"gold")}</div>
        <span class="fcWait" data-ready="${esc(f.ready)}"></span>
        <small>Last successful check<br>${f.success?esc(localClock(f.success)):"None recorded"}</small>
        ${f.reason?`<small>${esc(f.reason)}.</small>`:""}
        ${f.result==="partial"?"<small>Partial report only. No settlement.</small>":""}</div>`;
    });
    const backup=s.backup?esc(localClock(s.backup)):"No copy detected";
    const opportunity=live.intake.windows.find(w=>w.state==="open"||w.state==="upcoming");
    const tip=opportunity?(opportunity.state==="open"?"Check weather while the window is open.":"Next "+opportunity.lead+" window opens "+localClock(opportunity.start)+"."):
      "No more forecast windows today. Check overnight coverage below.";
    return `<section class="card stack fcStation" aria-label="Weather station status">
      <div class="split"><h3>Station monitor</h3><span class="fcLocal"></span></div>
      <div class="fcRibbon">${panels.join("")}</div>
      <div class="fcColumns"><div><b>${live.watching?"Terminal watch active":live.timer==="active"?"Timer active":live.timer==="off"?"Manual checks":"Timer unverified"}</b>
        <p>${live.nextTick?"Next nominal timer check "+esc(localClock(live.nextTick))+". ":""}${esc(tip)}</p></div>
        <div><b>Latest backup file</b><p>${backup}</p><small>${s.longGaps} intervals over 65 minutes across all weather checks. Overnight eligibility uses climate receipts only.</small></div></div>
      <small>Local clock · ${esc(live.sync||"unknown")}. A feed can be ready before a registration window opens. The timer requires an awake computer.</small></section>`;
  }
  function rolling(rows){
    if(rows.length<30)return "<p>Rolling loss requires 30 observations in this group.</p>";
    const losses=rows.map(r=>{
      const error=Math.abs(r[method]-r.y);
      return [error**2,-Math.log(Math.max(1e-6,Math.min(1-1e-6,1-error)))];
    });
    return `<div class="fcColumns">`+["Brier","Log loss"].map((label,k)=>{
      let total=0;
      const values=[];
      losses.forEach((x,i)=>{
        total+=x[k];
        if(i>=30)total-=losses[i-30][k];
        if(i>=29)values.push(Math.max(0,total/30));
      });
      const peak=Math.max(.001,...values);
      const points=values.map((v,i)=>`${8+i*284/Math.max(1,values.length-1)},${82-72*v/peak}`).join(" ");
      return `<div class="fcInset"><b>${label} · trailing 30</b>
        <svg viewBox="0 0 300 94" role="img" aria-label="${label} moving average. Lower is better. Latest value ${num(values.at(-1),5)}">
        <path stroke="var(--grid)" d="M8 10H292 M8 46H292 M8 82H292"/>
        <polyline fill="none" stroke="var(--blue)" stroke-width="2" points="${points}"/>
        <circle cx="${values.length===1?8:292}" cy="${82-72*values.at(-1)/peak}" r="3" fill="var(--accent)"/></svg>
        <small>Latest ${num(values.at(-1),5)} · scale 0 to ${num(peak,4)}<br>${esc(rows[29].day)} to ${esc(rows.at(-1).day)}</small></div>`;
    }).join("")+"</div>";
  }

  function clocks(){
    if (!root.isConnected) {clearInterval(tick);return;}
    for(const el of root.querySelectorAll(".fcLocal"))el.textContent=localClock(Date.now());
    for(const el of root.querySelectorAll("[data-ready]")){
      const n=Math.max(0,Math.ceil((Date.parse(el.dataset.ready)-Date.now())/1000));
      el.textContent=n?"Wait "+Math.floor(n/60)+"m "+String(n%60).padStart(2,"0")+"s":"Ready to check";
    }
    for(const el of root.querySelectorAll("[data-clock]")){
      const n=Math.floor((Date.parse(el.dataset.clock)-Date.now())/1000);
      el.textContent=n>0?`${Math.floor(n/86400)}d ${Math.floor(n/3600)%24}h ${Math.floor(n/60)%60}m ${n%60}s`:"Past schedule · verify release";
    }
  }
  function intake(){
    if(!live?.intake)return "";
    const local=t=>new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",hour:"numeric",
      minute:"2-digit",timeZoneName:"short",month:"short",day:"numeric"}).format(new Date(t));
    const slots=live.intake.windows.map(w=>{
      const primary=w.lead==="afternoon", next=w.state==="upcoming"?w.start:w.state==="open"?w.end:null;
      const hint=w.state==="locked"?"Saved. Revisions stay separate.":w.state==="missed"?"Closed. No backfill.":
        w.state==="open"?"Time left to register":"Opens in";
      return `<div class="fcInset stack" data-window="${esc(w.lead)}"><div class="split">
        <strong>${primary?"Afternoon · primary":"Morning · exploratory"}</strong>
        ${tag(esc(w.state),w.state==="locked"?"green":"gold")}</div>
        <span>${local(w.start)} – ${local(w.end)} → ${esc(w.day)}</span>
        <small>${hint} ${next?clock(next):""}</small></div>`;
    });
    const nights=live.intake.nights.map(n=>`<div class="fcNight"><b>${esc(n.day)} · ${esc(n.state)}</b>
      <span>${n.state==="scheduled"?"Check before "+local(n.start):n.state==="continuous"?
        "Next check due by "+local(n.due):"Evidence gap. Keep the record unscored."}</span>
      ${n.longest==null?"":"<small>Longest gap "+num(n.longest/60,1)+" min</small>"}</div>`);
    return `<section class="card stack"><div class="split"><h3>Central Park collection</h3>
      <small>Snapshot · ${stamp(live.asOf)}</small></div><div class="fcColumns">${slots.join("")}</div>
      ${nights.length?"<h3>Overnight climate coverage</h3>"+nights.join(""):""}
      <p>Refresh after each deadline. A qualifying report needs a successful check before midnight Eastern and gaps of at most 65 minutes until the full report arrives. Partial reports never supply an outcome.</p></section>`;
  }
  function controls(){
    if(!connected) return '<p class="note">Offline preview · Historical evidence only. Collection and private journals require the Linux app.</p>';
    return `<div class="row"><button id="fcWeather" class="primary">Check weather once</button>
      <button id="fcRun">Check all public sources once</button>
      <button id="fcRefresh">Refresh local status</button>${nav(9,"Timer and integrity")}</div>
      <small>Weather checks NWS only. All sources also contacts BLS, Treasury and the Fed. Eligible forecasts lock immediately. No account requests.</small>`;
  }
  function operations(){
    const health=live?.operations, q=health?.qualification;
    const meter=(label,n,limit)=>`<div class="fcGoal"><div class="split"><span>${label}</span>
      <b>${n} / ${limit}</b></div><progress aria-label="${label}" value="${Math.min(n,limit)}" max="${limit}"></progress></div>`;
    const blocks=["Primary evaluation","Independent replication"].map((label,i)=>{
      const b=q?.blocks[i];
      const note=!b?"Awaiting local records":b.countReady?"Counts met · review required":
        b.n===365?"Composition requirements missed":i&&!b.n?"After the first 365 days":"Collecting eligible days";
      return `<article class="fcInset fcBlock stack" aria-label="${label}">
        <div class="eyebrow">0${i+1} · ${label}</div>
        <div class="split"><div class="fcBig">${b?b.n:"—"} <small>/ 365</small></div><b>${note}</b></div>
        ${b?`<progress aria-label="${label} days" max="365" value="${b.n}"></progress>
          <div class="fcGoals">${Object.entries(b.seasons).map(([k,n])=>meter(esc(k),n,45)).join("")}
          ${meter("Above 60°F",b.yes,40)}${meter("60°F or below",b.no,40)}</div>
          <small>${b.first?esc(b.first)+" to "+esc(b.last):"No qualifying outcomes"}</small>`:
          "<p>Each season needs at least 45 days. Both outcomes need at least 40 days. Connect locally to see progress.</p>"}
        </article>`;
    });
    return card("Validation progress",`<div class="fcColumns">${blocks.join("")}</div>
      <p>Each resolved afternoon answers one question. Did the high exceed 60°F?
      Each date counts once. Morning records and other thresholds remain exploratory.</p>
      ${health?`<div class="labFacts">${metric("Missed windows",health.missedCount,"Both leads since monitoring began")}
      ${metric("Excluded",q.excluded,"Void or disputed afternoons")}
      ${metric("Recent loss change",num(health.primaryDrift,4),"Needs two 30-day blocks")}
      ${metric("Clock",esc(live.sync||"unknown"),"Linux time synchronization")}</div>`:""}
      <details><summary>Why the sample count alone is insufficient</summary>
      <p>The first 365 days are fixed for review. The next 365 are separate. A favorable screen requires a Brier reduction of at least 0.01 against both baselines,
      with paired 95% upper limits below zero on Brier and log loss. Independent review is required. No model can promote itself.</p></details>`,
      tag("ABSTAIN","gold"));
  }
  function attention(){
    if(!live?.operations)return "";
    const messages=[...live.operations.alerts];
    if(live.sync==="unsynchronized")messages.push("Collection paused. Check Linux time synchronization.");
    if(live.sync==="unknown")messages.push("Clock status unknown. Verify the system time locally.");
    if(!live.watching&&live.timer!=="active")messages.push(live.timer==="off"?
        "No collector is running. Check weather manually to record eligible forecasts.":"Timer status unknown. Check the Linux session.");
    return messages.length?`<section class="fcAdvice" aria-label="Collection notices"><b>Needs attention</b><ul>${messages.map(s=>"<li>"+esc(s)+"</li>").join("")}</ul></section>`:"";
  }
  function explain(r){
    if(!r)return "";
    const selectedRow=r.estimates.find(e=>String(e.threshold)===cut);
    const p=selectedRow.probabilities;
    const supporting=Object.keys(p).filter(k=>(p[k]>=.5)===(p.errors>=.5)&&k!=="errors");
    const contrary=Object.keys(p).filter(k=>(p[k]>=.5)!==(p.errors>=.5));
    const q=cases().find(other=>other.day===r.day&&other.lead==="morning"&&r.lead==="afternoon");
    const earlier=q?.estimates.find(e=>String(e.threshold)===cut).probabilities.errors;
    const delta=q?(p.errors-earlier)*100:null;
    const label=keys=>keys.map(k=>names[k]).join(", ")||"None";
    const observed=r.status==="resolved", win=r.actual>Number(cut);
    return `<section class="fcInset stack"><h3>Evidence check · ${esc(r.day)} · ${esc(r.lead)}</h3>
      <p>The station forecast of ${r.high}°F and historical errors give ${pct(p.errors,1)} for a high above ${cut}°F.
      ${q?"The morning input was "+q.high+"°F. The change between leads was "+num(delta,1)+" percentage points. The earlier record is unchanged.":"There is no earlier lead for this comparison."}</p>
      <p>Same side of 50% · ${label(supporting)}<br>Opposite side · ${label(contrary)}. These methods share inputs and are correlated.</p>
      <p>${observed?"Reported high "+r.actual+"°F. The error model "+((p.errors>=.5)===win?"classified this correctly.":"missed this threshold.")+
        " The signed temperature error was "+(r.actual-r.high)+"°F. A single miss cannot identify a cause.":
        esc(r.reason||"No verified outcome yet. Wait for the full next-day climate report.")}</p>
      <div><button data-case-id="${esc(r.case)}">Trace input and receipts</button></div></section>`;
  }
  function today(){
    const recent=live?.runs.at(-1), missed=Object.values(live?.latest||{}).filter(v=>!["unchanged","recorded","partial"].includes(v[1]));
    const r=current(), diag=study.disagreements;
    return `<section class="card fcHero stack">
      <div class="split"><div class="eyebrow">CENTRAL PARK · ${dayNow()} ET</div>${tag("ABSTAIN","gold")}</div>
      ${attention()}
      <div class="fcColumns"><div class="stack">
        <h2>${r?esc(r.day)+" · "+esc(r.lead):"Will the high exceed 60°F?"}</h2>
        <div class="fcBig">${r?r.high+"°F":"Awaiting evidence"}</div>
        <p>${r?"NWS daytime forecast at registration. Open Forecast for all five thresholds.":"A new forecast needs a dated NWS point matrix received before its cutoff."}
        Morning is exploratory. The afternoon above 60°F is the primary test.</p>
        <div class="row">${nav(2,"Inspect forecast")}${nav(3,"View journal")}</div></div>
        <div class="fcInset stack"><div class="eyebrow">Historical disagreements · 2015</div>
        <h3>${diag.length} changed calls</h3>${bars([["Corrected",10/17,"10"],["New misses",7/17,"7"]])}
        <p>Only forecasts of 59°F or 60°F changed sides. Three fewer misses in one year still need replication.</p>
        <div>${nav(6,"Replay the 17 days")}</div></div></div>
      <div class="labFacts">${metric("Pending",connected&&live?pending().length:"—","Across both leads")}
      ${metric("Primary days",live?live.comparisons.afternoon[60].n:"—","365 required for first review")}
      ${metric("Public feeds",live?missed.length+" flagged":"—",recent?stamp(recent.stamp):"No run available")}
      ${metric("Timer",live?esc(live.timer):"—","Independent of browser")}</div>${controls()}</section>`+station()+intake()+operations()+
      card("Release watch",`<div class="fcColumns">${study.calendar.map(([name,s])=>`<div class="fcInset">
        <h3>${name}</h3><b>${clock(s)}</b><p>${stamp(s)}</p></div>`).join("")}</div>
        <p>Schedules frozen Dec 28, 2026. Verify against agency calendars. Each day has two Eastern intake windows, 04:00–12:00 and 14:00–18:00.</p>
        <div class="row">${nav(1,"Explore calendar")}${nav(7,"Inspect releases")}</div>`);
  }
  function calendar(){
    const [y,m]=month.split("-").map(Number), first=new Date(Date.UTC(y,m-1,1)), total=new Date(Date.UTC(y,m,0)).getUTCDate();
    const entries=events();
    const cells=Array.from({length:total},(_,i)=>{
      const day=month+"-"+String(i+1).padStart(2,"0"), items=entries.filter(e=>e.day===day);
      return `<button data-day="${day}" class="${items.length?"fcMarked":""}" aria-pressed="${day===chosen}"
        aria-label="${day} · ${items.length} listed">${i+1}${items.length?" •":""}</button>`;
    });
    const chosenRows=entries.filter(e=>e.day===chosen);
    return card("Upcoming releases",`<div class="split"><button data-shift="-1">Previous</button>
      <h3>${first.toLocaleString("en-US",{month:"long",year:"numeric",timeZone:"UTC"})}</h3><button data-shift="1">Next</button></div>
      <div class="fcCalendar">${["Su","Mo","Tu","We","Th","Fr","Sa"].map(d=>`<span>${d}</span>`).join("")}
      ${"<span></span>".repeat(first.getUTCDay())}${cells.join("")}</div>
      <h3>${chosen}</h3><p>Central Park · Daily maximum. Collect the prior afternoon before 18:00 ET. Review the full report the following morning.</p>
      ${chosenRows.map(e=>e.key?`<button data-case-id="${esc(e.key)}">${esc(e.name)}</button>`:
        `<p>${e.name} · ${stamp(e.date)} · ${clock(e.date)}</p>`).join("")}
      <small>Dots indicate a locked target or scheduled economic release. Each weather lead remains separate.</small>`);
  }
  function forecast(){
    const r=current();
    if(!r) return card("Forecast intelligence",`<p>No prospective record loaded. Historical demonstrations cannot count toward the new test.</p>${controls()}${nav(6,"View historical errors")}`);
    const row=r.estimates.find(e=>String(e.threshold)===cut), input=obs().find(o=>o.fingerprint===r.input);
    const revisions=obs().filter(o=>o.source==="forecast"&&o.day===r.day);
    const latest=revisions.filter(o=>o.revision!=="delayed").at(-1);
    const diff=latest?.value-r.high;
    const model=row.probabilities.errors, base=row.probabilities.month;
    const shift=model-base;
    const relative=shift>0?"higher than":shift<0?"lower than":"equal to";
    const distance=r.high-Number(cut);
    const rule=distance>0?"The daytime high alone clears the threshold.":
      distance===0?"A tie counts as No. One more degree would change the outcome.":
      "The daily maximum needs another "+(1-distance)+"°F to clear the threshold.";
    return card("Central Park · "+esc(r.day),`<div class="labInputs">
      ${list("Case","Locked target",cases().map(c=>[c.case,c.day+" · "+c.lead]),r.case)}
      ${threshold()}</div><div class="fcColumns"><div class="stack">
      <div class="eyebrow">Observed maximum above ${cut}°F</div><div class="fcBig">${pct(row.probabilities.errors,2)}</div>
      <p>Historical errors added to the issued high. Wilson 95% interval for the historical rate
      ${pct(row.interval[0],1)}–${pct(row.interval[1],1)}. Correlated days can make these limits too narrow.</p>
      ${bars(Object.entries(row.probabilities).map(([k,v])=>[names[k],v]))}</div>
      <div class="fcInset stack"><h3>Probability of exceeding each threshold</h3>
      ${bars(r.estimates.map(e=>[e.threshold+"°F",e.probabilities.errors]))}
      <p>Raw high ${r.high}°F · bias correction ${num(r.corrected,2)}°F. Model spread ${pct(row.gap,1)}.
      ${r.lead==="morning"?"Morning applies afternoon errors at a different lead. Use as a diagnostic only.":""}</p></div></div>
      <p>${esc(r.rule)}. ${esc(r.abstain)} ${r.status==="resolved"?"Observed "+r.actual+"°F.":"Status · "+esc(r.status)}</p>
      <div class="fcInset"><h3>Why these forecasts differ</h3><p>${rule}
      The error model combines this high with ${r.parameters.n} observed forecast errors.
      Its probability is ${num(Math.abs(shift)*100,1)} percentage points ${relative} the same-month baseline
      based on ${r.parameters.monthN} days. The baseline uses the month alone.</p>
      ${r.reason?"<p>Scoring withheld · "+esc(r.reason)+"</p>":""}</div>
      <h3>Evidence at registration</h3>${lines([["Issued",stamp(r.issue)],["Received",stamp(r.received)],["Registered",stamp(r.registered)],["Cutoff",stamp(r.cutoff)]])}
      <p>${input?link(input.url,"NWS product (rotates)"):"Missing source"} · ${esc(r.version)} · ${r.parameters.n} earlier pairs · ${esc(r.quality)}.
      At lock, still needed ${r.missing.map(esc).join(", ")}.</p>
      <details><summary>Parameters and receipt</summary><p>${esc(JSON.stringify(r.parameters))}</p>
      ${["design","history","sourceHash","input","receipt","outcomeReceipt"].filter(k=>r[k]).map(k=>`<p>${k}<br><code>${esc(r[k])}</code></p>`).join("")}</details>
      <h3>Issue timeline</h3>${table(["Issued","Received","High","Edition"],revisions.map(o=>[stamp(o.issued),stamp(o.received),o.value+"°F",esc(o.revision)]))}
      <p>Latest non-delayed change since lock · ${num(diff,1)}°F. Later editions leave this record unchanged.
      The point estimate drives the error model. Same-month history can disagree because it ignores the forecast.</p>
      <div class="row">${nav(8,"Hypothetical costs")}${nav(7,"Evidence explorer")}</div>`,tag("ABSTAIN","gold"));
  }
  function journal(){
    const rows=cases().slice().reverse().filter(r=>filter==="all"||r.status===filter);
    return card("Prospective forecast journal",`<div class="row">${list("Status","Status",["all","pending","awaiting evidence","resolved","disputed","void"].map(s=>[s,s]),filter)}
      ${button("go:forward","Practice and holdouts")}</div>
      <p>Every row is one dated station forecast. Original locks survive corrections.
      Invalid observations are rejected before registration. Health lists missing evidence and failed attempts.</p>
      ${rows.length?table(["Target","Lead","Locked","Outcome","State"],rows.map(r=>[
        `<button data-case-id="${esc(r.case)}">${esc(r.day)}</button>`,esc(r.lead),stamp(r.registered),
        r.status==="resolved"?r.actual+"°F":"—",esc(r.status)])):"<p class='note'>No matching prospective records.</p>"}
      <h3>Closed windows without a lock</h3>
      ${live?.operations?.missed.length?table(["Target","Lead","Attempt"],live.operations.missed.slice().reverse().map(m=>
        [esc(m.day),esc(m.lead),m.attempted?"No eligible lock":"No recorded check"])):"<p>No missed windows loaded.</p>"}
      <small>Most recent 60 since monitoring began. No predictions are inferred for missing windows.</small>
      <h3>Unfilled attempts</h3>
      <p>Only actual collection attempts appear. No forecast is created from an ineligible bulletin.</p>
      ${live?.gaps.length?table(["Target","Lead","Attempt","State","Feed"],live.gaps.slice(-60).reverse().map(g=>
         [esc(g.day),esc(g.lead),stamp(g.attempt),esc(g.status),esc(g.reason)])):"<small>No unfilled attempts loaded.</small>"}
      ${nav(9,"Inspect collection attempts")}`);
  }
  const threshold=()=>list("Cut","Strictly above",units.map(n=>[n,n+"°F"]),cut);
  function performance(calibration){
    const g=source==="new"?live?.comparisons[lead]?.[cut]:study.cpi[Number(source)];
    const options=list("Source","Study",[["new","New weather days"],["0","CPI 2002–07 · historical"],["1","CPI 2008–15 · historical"]],source)+
      (source==="new"?list("Lead","Lead",[["afternoon","Afternoon"],["morning","Morning"]],lead)+threshold():"");
    const h=calibration?"Calibration laboratory":"Model competition";
    if(!g?.n) return card(h,`<div class="labInputs">${options}</div><p class="note">Insufficient evidence · no eligible outcomes for this selection. Select a historical CPI panel to inspect measured scores.</p>`);
    const keys=Object.keys(g.scores);
    if(!keys.includes(method)) method=keys[0];
    const s=g.scores[method];
    const groups=Object.entries(s.groups);
    const interval=item=>item.ci?item.ci.map(x=>num(x,4)).join(" to "):"Too short";
    return card(h,`<div class="labInputs">${options}${list("Method","Inspect",keys.map(k=>[k,names[k]]),method)}</div>
      <div class="labFacts">${metric("Targets",g.n,g.yes+" Yes")}${metric("Brier",num(s.brier,5),"Lower is better")}
      ${metric("Calibration gap",pct(s.ece,2),"Weighted absolute error")}${metric("Effective count",num(s.effective,1),"Loss dependence estimate")}</div>
      ${calibration?`<h3>Reliability · ${names[method]}</h3>
        ${s.bins.map(b=>`<div class="calBin"><strong>${20*b.index}–${20*b.index+20}%</strong>
        <div class="calTrack"><i style="left:${100*b.interval[0]}%;width:${100*(b.interval[1]-b.interval[0])}%"></i>
        <b style="left:${100*b.forecast}%"></b><em style="left:${100*b.observed}%"></em></div>
        <span>${pct(b.forecast,1)} / ${pct(b.observed,1)} · n=${b.n}</span></div>`).join("")}
        <p>Amber marks forecast averages, green marks outcomes. The 95% Wilson bands assume independent events.</p>`:
        table(["Method","Brier","Log loss","Mean change","Misses"],keys.map(k=>[names[k],num(g.scores[k].brier,5),
          num(g.scores[k].log,5),pct(g.scores[k].stability,2),g.scores[k].misses]))}
      <p>${names[method]} minus ${names[g.reference]} · Brier ${num(s.delta.mean,5)} (95% ${interval(s.delta)}) ·
      log loss ${num(s.logDelta.mean,5)} (95% ${interval(s.logDelta)}). Estimates allow 12 lags. Negative favors the inspected model.</p>
      <p>Change in Brier over two 30-case blocks · ${num(s.drift,4)} ${s.degraded?"· DEGRADED · review required":""}</p>
      ${calibration?calibrationGaps(s):""}
      <h3>Conditional Brier · darker indicates higher loss</h3><div class="fcHeat">${groups.filter(([k])=>source==="new"||k!=="Typical").map(([k,[n,b]])=>
        `<div style="--loss:${Math.min(.45,b)}"><small>${esc(k)} · ${n}</small><b>${num(b,4)}</b></div>`).join("")}</div>
      ${history(g)}<p>${source==="new"?esc(g.screen||g.classification):"EXPERIMENTAL · historical development only. These samples cannot validate future forecasts."}
      Single-day thresholds and leads are never pooled. ABSTAIN.</p>`);
  }
  function calibrationGaps(s){
    const rows=s.bins.map(b=>{
      const diff=(b.observed-b.forecast)*100, width=Math.abs(diff)/2;
      const direction=Math.abs(diff)<.05?"Aligned":diff>0?"Too low":"Too high";
      return `<div class="fcGap"><span>${b.index*20}–${(b.index+1)*20}%</span>
        <div aria-hidden="true"><i style="left:${diff<0?50-width:50}%;width:${width}%"></i></div>
        <span>${direction} · ${num(Math.abs(diff),1)} pp · n=${b.n}</span></div>`;
    });
    return `<h3>Which probabilities missed?</h3><p>Outcome rate minus average forecast, in percentage points.
      Left means forecasts were too high. Right means they were too low. Small groups can swing sharply.</p>
      ${rows.join("")}`;
  }
  function history(group){
    const rows=source==="new"?cases().filter(r=>r.lead===lead&&r.status==="resolved").map(r=>({
      day:r.day,y:Number(r.actual>Number(cut)),[method]:r.estimates.find(e=>String(e.threshold)===cut).probabilities[method]})):group.rows;
    let sum=0;
    const values=rows.map((r,i)=>(sum+=(r[method]-r.y)**2)/(i+1));
    const points=values.map((v,i)=>`${8+i*584/Math.max(1,rows.length-1)},${114-108*v}`).join(" ");
    return rolling(rows)+`<h3>Cumulative Brier · ${names[method]}</h3>
      <svg viewBox="0 0 600 120" role="img" aria-label="Cumulative mean loss from 0 to 1. Values in chronological table.">
      <path stroke="var(--grid)" d="M8 6H592 M8 60H592 M8 114H592"/>
      <polyline fill="none" stroke="var(--accent)" stroke-width="2" points="${points}"/></svg>
      <details><summary>Replay each target</summary>${table(["Target","Probability","Actual","Loss to date"],rows.map((r,i)=>
        [esc(r.day),pct(r[method],2),r.y?"Yes":"No",num(values[i],5)]))}</details>`;
  }
  function errors(){
    const rows=cases().filter(r=>r.status==="resolved");
    const lenses=[
      ["threshold","Why did calls change?","In 2015 all 17 changed calls came from 59°F or 60°F forecasts. The fitted curve assigned over 50% to a higher daily maximum."],
      ["bias","What contradicts the model?","Ten of these maxima cleared 60°F. Seven stayed at or below it. A daytime forecast can miss overnight extremes. The observed errors cannot identify a cause by themselves."],
      ["economics","Does core inflation help?","The prior core print slightly increased loss in 2002–07 and slightly decreased it in 2008–15. Both difference intervals span zero. Inspect both CPI panels in Models."],
      ["next","What would change the decision?","Collect new on-time afternoons through all seasons. Compare 365 resolved days against seasonal and pooled frequencies, then require an independent replication. Until then abstain."]];
    return card("Prediction error analysis",`<div class="fcColumns">${lenses.map(([id,t,s])=>
      `<article class="fcInset" id="fc-${id}"><h3>${t}</h3><p>${s}</p></article>`).join("")}</div>
      ${connected?'<div class="row"><button id="fcAsk">Prioritize with local Qwen</button><small>Only fixed public study summaries are shared on loopback.</small></div>':""}
      <p role="status" id="fcAnswer"></p>${explain(current())}<h3>Historical replay · 2015 · post hoc</h3>
      ${table(["Target","NWS","High","Actual − NWS","Logistic Yes","Effect","Issued","Report"],study.disagreements.map(r=>
        [r.day,r.high,r.actual,r.error,pct(r.p,2),r.fixed?"Fixed":"New miss",stamp(r.issue),stamp(r.label)]))}
      <h3>Prospective error log</h3>
      ${threshold()}<p>One case per lead. The observed high must exceed ${cut}°F. A negative Brier difference favors the error model over the same-month baseline.</p>
      ${rows.length?table(["Target","Lead","NWS → high","Error model","Actual","Brier difference","Conditions"],rows.map(r=>{
        const values=r.estimates.find(e=>String(e.threshold)===cut).probabilities;
        const loss=r.losses[cut], yes=r.actual>Number(cut);
        return [`<button data-case-id="${esc(r.case)}">${esc(r.day)}</button>`,esc(r.lead),r.high+" → "+r.actual+"°F",
          pct(values.errors,1), (yes?"Yes":"No")+((values.errors>=.5)!==yes?" · miss":" · hit"),
          num(loss.errors[0]-loss.month[0],4),esc(r.conditions.join(", ")||"No special flag")];
      })):"<p>No independently resolved predictions yet.</p>"}
      ${cases().filter(r=>r.reason).map(r=>`<p>${esc(r.day)} · ${esc(r.lead)} · ${esc(r.status)} · ${esc(r.reason)}</p>`).join("")}
      <div class="row">${nav(4)}${nav(7)}</div>`);
  }
  function rateTable(e){
    if(!e.daily)return "";
    const keys=Object.keys(e.daily), dates=Object.keys(e.daily[keys[0]]);
    return `<h3>Reported rates (%)</h3>${table(["Date",...keys.map(esc)],dates.map(d=>
      [esc(d),...keys.map(k=>num(e.daily[k][d],2))]))}
      <p>Daily context only. A dash means no verified figure. Later editions may revise earlier dates.</p>`;
  }
  function evidence(){
    const items=obs().slice().reverse();
    return card("Evidence explorer",`<p>Published and received times are independent. Unknown publication clocks exclude observations from timed prediction.</p>
      ${items.length?items.map(e=>`<details class="fcInset"><summary>${esc(e.source)} · ${esc(e.day)} · ${esc(e.revision)}</summary>
        <p>${esc(e.method)} · ${esc(JSON.stringify(e.value))} ${esc(e.unit)} · ${esc(e.grade)} · ${Math.floor((Date.now()-Date.parse(e.received))/60000)} min since receipt</p>
        ${rateTable(e)}<p>Published ${stamp(e.issued)} · Received ${stamp(e.received)} ${e.observed?" · Observed "+stamp(e.observed):""}</p>
        <p>${link(e.url,"Source")} · ${link(e.terms,"Source terms")} · ${esc(e.rights)}</p>
        <p>Response SHA-256</p><code>${esc(e.hash)}</code><p>Observation SHA-256</p><code>${esc(e.fingerprint)}</code></details>`).join(""):
        "<p>No local collector data in this view.</p>"}
      <details class="fcInset"><summary>Federal Reserve H.15 · ${esc(study.rates.publishedDay)} · daily comparison</summary>
        <p>${link(study.rates.url,study.rates.source)} · ${esc(study.rates.units)}.
        Last three columns are nominal Treasury constant maturities. These are published observations, outside all forecast inputs.</p>
        ${table(study.rates.columns.map(esc),study.rates.rows.map(([date,...rates])=>[esc(date),...rates.map(x=>num(x,2))]))}
        <p>Checked ${esc(study.rates.reviewedDay)}. Source link rotates. Exact publication and original receipt clocks unknown.
        ${link(study.rates.terms,"Board terms")}</p><code>${esc(study.ratesHash)}</code></details>
      <details><summary>Weekly US fuel prices · EIA</summary>
        <p>${link(study.energy.url,study.energy.source)} · ${esc(study.energy.release)} · ${esc(study.energy.units)}</p>
        ${table(study.energy.series.map(esc),study.energy.rows.map(([d,g,h])=>[esc(d),num(g,3),num(h,3)]))}
        <p>${esc(study.energy.vintage)} Context only. ${link(study.energy.terms,"Source terms")}</p>
        <code>${esc(study.energyHash)}</code></details>
      <h3>First releases and projections · December 2026</h3>
      <p>Separately checked public facts. Local receipt times are unknown. These values remain outside scoring.</p>
      ${study.context.map(([name,period,t,id,url,unit,values],i)=>`<div class="fcInset"><h3>${esc(name)} · ${period}</h3>
        <p>${link(url,id)} · ${stamp(t)} · ${esc(unit)}</p>${lines(Object.entries(values).map(([k,v])=>[esc(k),v]))}
        <h4>${esc(study.details.editions[i][1])}</h4>
        ${lines(Object.entries(study.details.editions[i][2]).map(([k,v])=>[esc(k),num(v,1)]))}
        </div>`).join("")}
      <small>Additional figures reviewed ${esc(study.details.reviewed)}. NSA means no seasonal adjustment.
      The release date identifies the edition. Historical receipt times are unknown. Context only.</small>
      <details><summary>Supplemental evidence fingerprint</summary><code>${esc(study.detailsHash)}</code></details>
      <p>Monthly CPI changes use seasonal adjustment. PCE projections are policymakers’ expectations. A policy midpoint, a daily effective rate and a market expectation are distinct. A release surprise requires a dated prior consensus.</p>
      <details><summary>24 additional Fed decisions · 2009–11</summary>
      ${table(["Meeting","Scheduled release","Target","Action"],study.policy.map(([d,t,e,lo,hi,a])=>[
        link("https://www.federalreserve.gov/monetarypolicy/fomcminutes"+d.replaceAll("-","")+".htm",d),
        stamp(t),lo+"–"+hi+" bp",a]))}</details>
      <p>56 regular decisions in 2009–15, only one hike. Fit withheld. The eight separate 2026 decisions remain context only.</p>
      <small>Protocol · ${study.design}<br>Economic facts · ${study.contextHash}<br>Policy · ${study.policyHash}</small>`);
  }
  function market(){
    const r=current();
    return card("Market comparison",`<p>Manual hypothetical inputs only. No exchange calls, storage or contract recommendations.
      Verify the exact station, date, inequality, expiration, corrections and applicable fees first.</p>
      <div class="labInputs">${threshold()}${list("Side","Illustration",[["yes","Yes"],["no","No"]],"yes")}</div>
      ${r?`<p>${r.day} · ${esc(r.lead)} · locked probability ${pct(r.estimates.find(e=>String(e.threshold)===cut).probabilities.errors,2)}. Only compare a matched benchmark with an applicable timestamp.</p>`:
        "<p>No registered forecast loaded. Use invented inputs for a sensitivity exercise.</p>"}
      <div class="labInputs" id="fcInputs">${[["Yes bid (¢)","bid",99.99],["Yes ask (¢)","ask",99.99],
        ["Estimated fee (¢ each)","fee",100],["Slippage (¢ each)","slip",99.99],["Size","size",10000],["Available depth","depth",10000],
        ["Yes probability (%)","p",100],["Uncertainty (points)","err",100],["Quote age (seconds)","age",119]]
        .map(([k,n,max])=>input(k,n,"",["size","depth"].includes(n)?1:0,max,["size","depth","age"].includes(n)?1:.01)).join("")}</div>
      <label class="labCheck"><input id="fcMatch" type="checkbox">I checked the rule, timing, depth and costs for this illustration.</label>
      <div id="fcNet" role="status"></div><div>${button("go:kalshi","Separate public depth viewer")}</div>
      <small>The public viewer supports multi-level depth and fee rounding. Results and inputs never populate this form.</small>`,tag("ABSTAIN","gold"));
  }
  let entered=null;
  function price(){
    const fields=[...root.querySelectorAll("#fcInputs input")];
    const v=Object.fromEntries(fields.map(f=>[f.name,f.valueAsNumber]));
    const q=ContractMath.quote({bid:Math.round(v.bid*100),ask:Math.round(v.ask*100)});
    const net=$("#fcNet");
    if(!q||!$("#fcMatch").checked||fields.some(f=>!f.validity.valid)||v.size>v.depth||entered==null||
       performanceNow()-entered+v.age*1000>=120000){
      net.textContent="ABSTAIN · Check confirmation, price, visible depth, age under two minutes and all inputs.";
      return;
    }
    const yes=$("#fcSide").value==="yes", cost=(yes?v.ask:100-v.bid)+v.slip;
    if(cost>=100){net.textContent="ABSTAIN · Price impact exceeds the contract range.";return;}
    const paid=(cost+v.fee)/100, p=(yes?v.p:100-v.p)/100;
    net.innerHTML=`<div class="labFacts">${metric("Yes midpoint",pct(q.midpoint,2),"Price proxy")}
      ${metric("Spread",num(q.spread*100,2)+"¢","Quoted")}
      ${metric("Break-even",pct(paid,2),"Including costs")}
      ${metric("If win / lose",usd(v.size*(1-paid),3)+" / "+usd(-v.size*paid,3),"Hypothetical")}</div>
      ${table(["Assumed probability","Expected hypothetical net"],[Math.max(0,p-v.err/100),p,Math.min(1,p+v.err/100)].map(x=>[pct(x,2),usd(v.size*(x-paid),4)]))}
      <small>Manual quote age ${Math.floor((performanceNow()-entered)/1000+v.age)} seconds · ABSTAIN. No actual fills.</small>`;
  }
  function performanceNow(){return window.performance.now();}
  function health(){
    return attention()+station()+intake()+card("Research health",`${controls()}<div class="labFacts">
      ${metric("Receipt chain",live?live.count:"—",live?"Replayed":"No verified report")}
      ${metric("Database",live?num(live.bytes/1024,1)+" KiB":"—","Public evidence only")}
      ${metric("Space available",live?num(live.free/2**30,1)+" GiB":"—","Local filesystem")}
      ${metric("User timer",esc(live?.timer||"Unavailable"),"At :10 and :40")}</div>
      ${live?`<p>Current SHA-256 tip</p><code>${esc(live.head)}</code>
        <div class="row"><button id="fcEnable">Enable weather timer…</button><button id="fcAlerts">Enable with desktop alerts…</button>${live.timer==="active"?'<button id="fcRestart">Restart active timer…</button>':""}<button id="fcDisable">Stop timer</button>
        <button id="fcBackup">Verify and back up journal…</button></div>
        <p>Terminal watch · ${live.watching?"active":"off"}. New Linux timers check only NWS twice an hour without a browser. Check timer status again after login. No account reads. An unavailable timer has unknown status. The separate terminal watch runs until Ctrl+C.</p>
        ${table(["Provider","Last attempt","Result","Age"],Object.entries(live.latest).map(([k,[t,s]])=>[
          esc(k),stamp(t),esc(s),Math.floor((Date.now()-Date.parse(t))/60000)+" min"]))}
        ${table(["Finished","Network bytes","Duration","Flags"],live.runs.slice().reverse().map(r=>[
          stamp(r.stamp),r.bytes,r.elapsedMs+" ms",Object.values(r.results).filter(v=>!["recorded","unchanged","partial"].includes(v)).length]))}`:""}
      <p>Optional desktop alerts show a generic reminder. To change alert mode, stop the timer first. Local status refreshes once per minute on visible Today and Health views. No provider requests are made by this refresh.</p>
      <p>Missing or malformed sources stay out of evaluation. A denied BLS fetch leaves the verified offline context intact.
      Collection skips an already active run. Use the separate public-journal backup command before moving data.</p>`);
  }
  function render(){
    entered=null;
    root.querySelectorAll(".fcNav [data-fc]").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.fc)===page)));
    status.textContent=message;
    view.innerHTML=[today,calendar,forecast,journal,()=>performance(false),()=>performance(true),errors,evidence,market,health][page]();
    if(page===8)price();
    clocks();
    root.querySelectorAll("#fcRun,#fcWeather,#fcEnable,#fcAlerts,#fcRefresh,#fcDisable,#fcRestart,#fcBackup").forEach(b=>b.disabled=working);
  }
  async function load(mode="report"){
    if(working)return;
    working=true;
    const once=mode==="collect"||mode==="weather";
    message=once?"Checking public sources…":"Reading local status…";
    render();
    try {
      if(mode!=="report"){
        const result=await api("field55",{mode,confirm:mode==="checkpoint"?"checkpoint-public-journal":once?(mode==="weather"?"weather-once":"public-once"):mode+"-public-timer"});
        message=mode==="checkpoint"?result.entries+" receipts verified and backed up locally.":once?(result.checked?result.checked+" feeds checked. See Health for gaps.":"Cooldown · no requests sent."):"Timer · "+result.timer;
      }else message="";
      live=await api("field55",{mode:"report"});
    } catch {live=null;message="ABSTAIN · Local report unavailable. Check receipt integrity, storage and Linux timer access.";}
    finally {working=false;if(root.isConnected)render();}
  }
  root.onclick=async e=>{
    const b=e.target.closest("button");if(!b)return;
    if(b.id==="fcWeather")return load("weather");
    if(b.id==="fcRun")return load("collect");
    if(b.id==="fcRefresh")return load();
    if(b.id==="fcAlerts"){
      if(window.confirm("Enable NWS weather checks twice an hour, even overnight, with generic desktop alerts? Eligible forecasts are permanent. No account access."))return load("alerts");
      return;
    }
    if(b.id==="fcEnable"){
      if(window.confirm("Enable weather collection twice an hour, including overnight? Only NWS forecasts, climate reports and station readings. Eligible paper locks are permanent. No Kalshi access."))return load("enable");
      return;
    }
    if(b.id==="fcRestart"){
      if(window.confirm("Restart the existing NWS weather timer for this user session?"))return load("restart");
      return;
    }
    if(b.id==="fcBackup"){
      if(window.confirm("Replay the public forecast journal and make a local backup on this volume?"))return load("checkpoint");
      return;
    }
    if(b.id==="fcDisable")return load("disable");
    if(b.id==="fcAsk"){
      const note=$("#fcAnswer");b.disabled=true;
      try {
        const answer=await api("forwardReview");
        if(!note.isConnected)return;
        note.textContent=answer.model+" · "+answer.question+" · public summary "+answer.fingerprint.slice(0,12);
        view.querySelectorAll("article").forEach(el=>el.classList.toggle("fcChosen",el.id==="fc-"+answer.key));
      }catch{note.textContent="Local review unavailable. Evidence and explanations remain available.";}
      finally{b.disabled=false;}return;
    }
    if(b.dataset.fc)page=Number(b.dataset.fc);
    else if(b.dataset.day)chosen=b.dataset.day;
    else if(b.dataset.caseId){selected=b.dataset.caseId;page=2;}
    else if(b.dataset.shift){
      const d=new Date(month+"-01T00:00Z");d.setUTCMonth(d.getUTCMonth()+Number(b.dataset.shift));
      month=d.toISOString().slice(0,7);chosen=month+"-01";
    }else return;
    render();
  };
  root.onchange=e=>{
    const {id,value}=e.target;
    if(id==="fcLead")lead=value;
    else if(id==="fcCut")cut=value;
    else if(id==="fcMethod")method=value;
    else if(id==="fcSource")source=value;
    else if(id==="fcCase")selected=value;
    else if(id==="fcStatus"&&e.target.tagName==="SELECT")filter=value;
    else {if(page===8)price();return;}
    render();
    root.querySelector("select#"+id)?.focus();
  };
  root.oninput=e=>{
    if(page===8){
      if(e.target.name==="age")entered=performanceNow();
      price();
    }
  };
  let nextCheck=Date.now()+60000;
  async function refreshHealth(){
    if(!connected||working||!root.isConnected||document.hidden||![0,9].includes(page)||Date.now()<nextCheck)return;
    if(root.contains(document.activeElement)||view.querySelector("details[open]"))return;
    nextCheck=Date.now()+60000;
    const before=live, previous=page;
    try {
      const result=await api("field55",{mode:"report"});
      if(before===live&&!working&&root.isConnected&&page===previous&&!root.contains(document.activeElement)){
        live=result;message="Local status refreshed.";render();
      }
    }catch{if(root.isConnected&&page===previous&&before===live&&!working)
      status.textContent="Refresh failed. Showing the last snapshot. Verify Health before relying on it.";}
  }
  tick=setInterval(()=>{clocks();refreshHealth();if(root.isConnected&&page===8&&entered!=null)price();},1000);
  if(connected)load();else render();
}
