"use strict";

// All research comes from the verified public bundle. No automatic requests.
function eventDesk() {
  const data = globalThis.EquitAI.eventStudy;
  const models = {flat:"Fixed 50%",expanding:"All earlier",rolling:"Recent window",
    seasonal:"Same month",logistic:"Logistic",blend:"Equal blend"};
  const fmt = stamp => stamp ? stamp.slice(0,16).replace("T"," ")+" UTC" : "Unknown";
  const link = (href,label) => `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const labels = {cpi:"Inflation",fed:"Federal Reserve",nyc:"Central Park"};
  const short = {cpi:"CPI-U · Dec 2026",fed:"FOMC · Jan 2027",nyc:"NYC high · Dec 29"};
  const meta = {
    cpi: {
      question:"Will monthly CPI exceed +0.2%?", series:"KXCPI", clock:data.cpi?.next,
      clockName:"BLS release", last:"−0.1%", observed:"November 2026 · first print",
      rule:"US city average, all items, seasonally adjusted CPI-U. Use the first monthly change rounded to one decimal. Exactly +0.2% counts as No.",
      sources:[["https://www.bls.gov/bls/news-release/cpi.htm","BLS releases"],["https://www.bls.gov/schedule/news_release/cpi.htm","Calendar"]],
      window:"Eight of twelve prints cleared the threshold, compared with three of six. November’s decline pulled the recent window lower.",
      resolution:"Annual inflation and core CPI answer other questions. A contract can allow corrections before expiration. Check its wording.",
      validation:"The historical model uses prior headline and core rates. Its sample ends in 2015. The practice estimate uses only the latest twelve prints. More independent outcomes are needed.",
      baseline:"12 releases",other:"6 releases",gap:"October and November 2025 lack monthly changes. Both remain missing."
    },
    fed: {
      question:"Will the Fed ceiling exceed 4.25%?",series:"KXFED",clock:data.fed.scheduled,
      clockName:"Expected statement",last:"4.00–4.25%",observed:"Effective Dec 10, 2026",
      rule:"Use the upper endpoint announced at the January 26–27 meeting. Holding at 4.25% counts as No. An intervening rate change invalidates this comparison.",
      sources:[["https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm","Meetings"],["https://www.federalreserve.gov/monetarypolicy/openmarket.htm","Targets"],["https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm","Statement"]],
      window:"September and December were hikes. Two hikes in four decisions make a higher recent estimate than two in eight. Both windows are small.",
      resolution:"The target ceiling differs from the monthly effective funds rate. Dissenting votes do not determine the outcome. Check the statement and implementation note.",
      validation:"One change in the 32 older decisions cannot support a fitted classifier. No model score is reported. A longer, varied history is needed.",
      baseline:"8 decisions",other:"4 decisions",gap:"The historical and 2026 records are separate. Minute records give scheduled times. Actual delivery delays are unknown."
    },
    nyc: {
      question:"Will Central Park exceed 60°F?",series:"KXHIGHNY",clock:data.nyc.cutoff,
      clockName:"Research cutoff",last:"47°F",observed:"December 27 · CLINYC",
      rule:"Use the December 29 maximum from the first complete next-day Central Park CLINYC report. Exactly 60°F counts as No. The report is expected December 30, with no fixed publication time assumed.",
      sources:[["https://forecast.weather.gov/product.php?site=OKX&issuedby=NYC&product=CLI&format=CI","Daily report"],["https://forecast.weather.gov/product.php?site=OKX&issuedby=OKX&product=PFM&format=CI","Forecast matrix"],["https://www.weather.gov/wrh/Climate?wfo=okx","NWS archive"]],
      window:"December history includes mild days. The morning point forecast of 48°F is below the threshold. It was issued outside the afternoon window, so the model withholds a forecast.",
      resolution:"The matrix forecasts a daytime high. The climate report also counts overnight extremes. Afternoon reports are incomplete. Review corrections and expiration rules.",
      validation:"The historical test covers a single year. Independent seasons and an on-time station bulletin are needed before using a forecast probability.",
      baseline:"December history",other:"No matched bulletin",gap:"PFMOKX issued Dec 28 at 12:27 UTC · 48°F for Dec 29. Day-ahead model withheld."
    }
  };
  main.innerHTML = title("Event intelligence","Public releases · Local paper research",
    button("go:forward55","Forecast center") + button("go:forward","Forecast journal") + button("go:cpi","CPI forecast lab"))+
    `<div class="stack" id="eventDesk">
      <div id="eventFamilies" role="group" aria-label="Choose an event">
        ${Object.entries(labels).map(([k,v])=>`<button type="button" value="${k}">
          ${ico(k==="cpi"?"pulse":k==="fed"?"calendar":"kalshi")}<span>${v}<small>${short[k]}</small></span></button>`).join("")}
      </div><div class="stack" id="eventPanel"></div>
    </div>`;
  const root = $("#eventDesk"), panel = $("#eventPanel");
  let timer, active;
  function render(family) {
    active = family;
    clearInterval(timer);
    const spec = meta[family], pack = data[family];
    root.querySelectorAll("#eventFamilies button").forEach(b=>b.setAttribute("aria-pressed",String(b.value===family)));
    if (!pack) {
      panel.innerHTML = '<p class="note">ABSTAIN · Restore the verified public releases to enable this view.</p>';
      return;
    }
    const o = pack.odds, alt = o.alternative;
    const delta = alt==null ? "Unavailable" : num(Math.abs(alt-o.estimate)*100,1)+" points";
    panel.innerHTML = `<section class="card stack eventHero">
      <div class="split"><div class="eyebrow">${short[family]} · Research rule</div>${tag("ABSTAIN","gold")}</div>
      <h2>${spec.question}</h2>
      <div class="evGrid"><div class="evEstimate">
        <small>${family==="nyc"?"Seasonal reference only":"Unscored practice estimate"} · Yes</small>
        <strong>${pct(o.estimate,2)}</strong>
        <div class="evBand" role="img" aria-label="Observed frequency interval ${pct(o.interval[0],1)} to ${pct(o.interval[1],1)}">
          <i style="left:${o.interval[0]*100}%;width:${100*(o.interval[1]-o.interval[0])}%"></i>
          <b style="left:${o.estimate*100}%"></b></div>
        <small>${o.hits} of ${o.n} met the rule (${spec.baseline}). Observed 95% Wilson interval ${pct(o.interval[0],1)}–${pct(o.interval[1],1)}.
          The marker adds one Yes and one No. Related outcomes can narrow this interval artificially.</small>
      </div><div class="evClock">
        <small>${spec.clockName} · ${fmt(spec.clock)}</small>
        <strong id="evTimer"></strong><small id="evAge"></small>
        <small>Evidence snapshot · ${fmt(data.asOf)}</small>
      </div></div>
      <div class="labFacts">
        ${metric("Latest observation",spec.last,spec.observed)}
        ${metric("Comparison",pct(alt,2),spec.other)}
        ${metric("Estimate gap",delta,"Absolute difference")}
      </div>
      <p>${spec.rule}</p><div class="evWarning">${spec.gap}</div>
      <div class="row">${spec.sources.map(([url,name])=>link(url,name)).join(" · ")}</div>
    </section>
    <section class="card stack"><div class="split"><h2>Historical distribution</h2>${tag(family==="fed"?"Two periods":"Historical only")}</div>
      ${distribution(family,pack)}
      <details><summary>Inspect sources, timestamps and gaps</summary>${evidence(family,pack)}</details>
    </section>
    <section class="card stack" id="evStudy"></section>
    <section class="card stack">
      ${heading("Why abstain?",tag("Evidence review","gold"))}
      <div id="evReasons">${[["window","Supporting and contrary evidence"],["resolution","Resolution risk"],["validation","What would improve the evidence"]].map(([k,name])=>
        `<article data-lens="${k}"><h3>${name}</h3><p>${spec[k]}</p></article>`).join("")}</div>
      <div class="row">${connected?'<button id="evReview">Ask local Qwen to prioritize</button>':""}
      <small>Optional local selection from fixed questions. All explanations and calculations are deterministic.</small></div>
      <div role="status" id="evAnswer"></div>
    </section>
    <section class="card stack">
      ${heading("Prices and paper costs",tag("No orders","glow"))}
      <p>Compare the exact event, inequality, source and expiration before using any market. Quotes stay in the public market viewer.
      No automatic data request or transfer to the journal.</p>
      ${connected?`<div><button id="evMarkets">Open ${spec.series} market viewer</button></div>`:"<small>Live markets are unavailable offline.</small>"}
      <p>Try hypothetical inputs for one Yes contract paying $1. Include the applicable fee. Nothing here is saved.</p>
      <div class="labInputs" id="evCosts">
        ${["Bid","Ask","Fee","Slippage"].map((s,i)=>input(s+" (¢)",["bid","ask","fee","slip"][i],"",i<2?.01:0,i<2?99.99:100,.01)).join("")}
      </div><div id="evCostResult" role="status"></div>
    </section>
    <details class="card"><summary>Evidence fingerprints · SHA-256</summary>
      ${Object.entries({design:data.design,...data.pins}).map(([name,hash])=>`<p>${name}<br><code>${hash}</code></p>`).join("")}
    </details>`;
    const clock = $("#evTimer"), age = $("#evAge");
    function tick() {
      if (!clock.isConnected) return clearInterval(timer);
      const now = Date.now(), left = Math.floor((Date.parse(spec.clock)-now)/1000);
      const hours = Math.floor((now-Date.parse(data.asOf))/3600000);
      clock.textContent = left<=0 ? "Window closed" :
        `${Math.floor(left/86400)}d ${Math.floor(left/3600)%24}h ${Math.floor(left/60)%60}m ${left%60}s`;
      age.textContent = hours<0 ? "Check device clock" : left<=0?"Expired snapshot · do not reuse":
        `Snapshot age ${hours}h · ${hours>=24?"Stale · recheck source":"Recheck schedule before use"}`;
    }
    tick();
    timer=setInterval(tick,1000);
    showStudy(family,pack);
    const review = $("#evReview"), msg = $("#evAnswer");
    if (review) review.onclick = async () => {
      review.disabled = true;
      msg.textContent = "Checking local model…";
      try {
        const result = await api("eventReview",{family});
        if (!msg.isConnected || active!==family) return;
        for (const node of root.querySelectorAll("[data-lens]")) node.classList.toggle("evFocus",node.dataset.lens===result.key);
        msg.textContent = result.model+" · "+result.question;
      } catch {
        msg.textContent = "Local Qwen is disabled or unavailable. The evidence and scores are unchanged.";
      } finally {review.disabled=false;}
    };
    if ($("#evMarkets")) $("#evMarkets").onclick=async()=>{
      await navigate("kalshi");
      const preset = $("#ksForm select");
      if (preset) { preset.value=spec.series; preset.dispatchEvent(new Event("change")); preset.focus(); }
    };
    function cost() {
      const fields = [...$("#evCosts").querySelectorAll("input")], result = $("#evCostResult");
      const [bid,ask,fee,slip] = fields.map(el=>Math.round(el.valueAsNumber*100));
      const q = ContractMath.quote({bid,ask});
      if (!q || fields.some(el=>!el.validity.valid) || ask+slip>=10000) {
        result.textContent = "Provide a valid two-sided quote and both costs to compare.";
        return;
      }
      const total=(ask+fee+slip)/10000;
      result.innerHTML = `<div class="labFacts">${metric("Implied midpoint",pct(q.midpoint),"Price proxy")}
       ${metric("Spread",num(q.spread*100,2)+"¢","Before costs")}
       ${metric("Break-even",total>1?"Above 100%":pct(total),"Yes ask plus costs")}
       ${metric("If Yes / No",usd(1-total,4)+" / "+usd(-total,4),"Hypothetical")}</div>
       <p>Extra cost per contract · break-even probability</p>
       ${table(["Added costs","Break-even","Net if Yes","Net if No"],[0,.01,.02,.05].map(extra=>{
         const spent=total+extra;
         return [num(extra*100,0)+"¢",spent>1?"Above 100%":pct(spent,2),usd(1-spent,4),usd(-spent,4)];
       }))}
       <p>Each extra cent in fees or slippage raises break-even by one percentage point. ABSTAIN.</p>`;
    }
    $("#evCosts").oninput=cost;
    cost();
  }

  function distribution(family,p) {
    const values = family==="fed"?p.decisions.slice(0,32).map(r=>r[4]):p.rows.map(r=>r.actual);
    const cuts = family==="fed"?[25]:family==="nyc"?[32,45,60,75,90]:[-1,0,2,4,6];
    const unit = x=>family==="cpi"?num(x/10,1)+"%":family==="nyc"?x+"°F":num(x/100,2)+"%";
    const bars = [...cuts,Infinity].map((upper,i)=>{
      const count=values.filter(x=>x>(cuts[i-1]??-Infinity)&&x<=upper).length;
      const label = !i?"≤ "+unit(upper):!isFinite(upper)?"> "+unit(cuts[i-1]):unit(cuts[i-1]+1)+" to "+unit(upper);
      return `<div class="evBar"><span>${label}</span><div><i style="width:${count*100/values.length}%"></i></div><b>${count}</b></div>`;
    }).join("");
    return `<small>${family==="fed"?"Target ceiling · 32 decisions · 2012–2015":family==="nyc"?"Observed maximum · 361 days · 2015":"First monthly changes · 95 releases · 2008–2015"}</small>
      <div class="evBars">${bars}</div>`;
  }

  function evidence(family,p) {
    if (family==="fed") return `<p>Times are scheduled releases from meeting minutes (2012–2015) or statements (2026).
      Holds have no new effective date in the older sample. Modern dates use the implementation note.</p>
      ${table(["Decision","UTC time","Effective","Target","Action"],p.decisions.slice().reverse().map(([day,t,e,lo,hi,move])=>
        [link("https://www.federalreserve.gov/newsevents/pressreleases/monetary"+day.replaceAll("-","")+"a.htm",day),
        day<"2016"?link("https://www.federalreserve.gov/monetarypolicy/fomcminutes"+day.replaceAll("-","")+".htm",t.slice(11,16)):t.slice(11,16),e||"—",num(lo/100)+"–"+num(hi/100)+"%",move]))}
      <p>Earlier inflation and payroll readings before each meeting. Treasury yields lack verified publication clocks and stay excluded.</p>
      ${table(["Meeting","CPI period","Monthly CPI","3-month payroll change (thousands)"],
        p.indicators.map(([day,m,v,j])=>[day,m,num(v/10,1)+"%",j??"—"]))}`;
    if (family==="cpi") return table(["Month","Initial release","USDL","Monthly change"],p.recent.map(([day,t,id,v])=>
      [day,fmt(t),id||"—",v==null?"Missing":num(v/10,1)+"%"]));
    const revisions = p.rows.filter(r=>r.reports.length>1 || r.corrected);
    return `<p>${p.eligible} eligible pairs across warm-up and evaluation. Cutoff 18:00 Eastern the prior day.
      The first complete next-day report supplies the label. Later editions remain separate.</p>
      ${table(["Excluded day","Reason"],p.excluded)}
      ${table(["Repeated report","Editions in UTC · °F"],revisions.map(r=>[r.day,r.reports.map(([t,v,c])=>fmt(t)+" "+v+(c?" corrected":"")).join(" · ")]))}`;
  }

  function showStudy(family,p) {
    const box = $("#evStudy");
    if (family==="fed") {
      box.onchange = null;
      box.innerHTML = heading("Insufficient changes for a model",tag("Withheld","gold"))+
        "<p>The older panel has 32 meetings and only one hike. Require 60 prior meetings and at least 20 observations of each outcome. The eight 2026 decisions supply unscored context only.</p>"+
        "<p>A later test used 176 decisions from 1994 to 2015. Its model did not beat simply expecting what usually followed the last move. See docs/FED-HISTORY.md.</p>";
      return;
    }
    box.innerHTML = heading("Walk-forward comparison",tag("Historical test"))+
      `<div class="labInputs">
        <label>Period<select id="evPeriod"><option value="">Full test</option>${Object.keys(p.splits).map(k=>`<option>${k}</option>`).join("")}</select></label>
        <label>Score<select id="evMeasure"><option value="brier">Brier</option><option value="log">Log loss</option></select></label>
        <label>Inspect method<select id="evModel">${choose(Object.entries(models),"logistic")}</select></label>
      </div>
      <div class="stack" id="evScores" aria-live="polite"></div>
      <p>Lower loss is better. Brier averages squared errors. Log loss penalizes confident misses.
      The 95% intervals compare paired losses with 12 lags, using the selected simple baseline.
      Retest requires at least 0.01 less Brier loss and both interval upper bounds below zero against the strongest simple method and expanding history. Short subsets are descriptive. Stability is the mean absolute change between successive estimates.</p>
      <details><summary>Inspect individual outcomes</summary>
        <label class="labCheck"><input type="checkbox" id="evMiss">Only misses · Yes starts at 50%</label>
        <div id="evAudit"></div>
      </details>`;
    function scoreView() {
      const period=$("#evPeriod").value, kind=$("#evMeasure").value, method=$("#evModel").value;
      const g = period?p.splits[period]:p.total, m=g.scores[method], ref=m[kind+"Best"];
      const [diff,lo,hi]=m[kind+"Intervals"][ref];
      const comparison=m[kind+"Intervals"].expanding;
      const fmt=x=>num(x,4);
      $("#evScores").innerHTML=`<div class="labFacts">
        ${metric("Observed Yes",g.hits+" / "+g.n,"Matched cases")}
        ${metric("Best simple score",fmt(g.scores[ref][kind]),models[ref])}
        ${metric("Loss difference",fmt(diff),models[method]+" minus "+models[ref])}
        ${metric("95% interval",fmt(lo)+" to "+fmt(hi),"Negative favors selection")}
      </div>
      ${table(["Method","Brier","Log loss","Mean change","Full test"],Object.entries(models).map(([key,name])=>[
        key===method?tag(name,"glow"):name,fmt(g.scores[key].brier),fmt(g.scores[key].log),pct(g.scores[key].change,1),p.total.scores[key].screen||"Baseline"]))}
      <p>Against all earlier observations, the difference is ${fmt(comparison[0])} with interval ${fmt(comparison[1])} to ${fmt(comparison[2])}.</p>
      ${family==="nyc"?`<p>Full test · mean absolute error ${num(p.mae,2)}°F · average forecast minus observed high ${num(p.bias,2)}°F.</p>
        <p>Additional check after scoring · the simple forecast above 60°F missed ${p.audit.raw} days.
        Logistic at 50% missed ${p.audit.fitted}. It fixed ${p.audit.improved} calls and got ${p.audit.worse} previously correct calls wrong.
        This small difference needs another year of evidence.</p>`:""}
      <h3>Calibration · ${models[method]}</h3>
      ${m.bins.map(b=>`<div class="calBin"><strong>${b.i*20}–${b.i*20+20}%</strong>
        <div class="calTrack"><i style="left:${b.interval[0]*100}%;width:${(b.interval[1]-b.interval[0])*100}%"></i>
        <b style="left:${b.pred*100}%"></b><em style="left:${b.obs*100}%"></em></div>
        <span>${pct(b.pred,1)} / ${pct(b.obs,1)} · n=${b.n}</span></div>`).join("")}
        <small>Amber marks predictions. Green marks outcomes. Bands show 95% Wilson intervals. Only populated bins appear.</small>`;
      const season = m=>["Winter","Spring","Summer","Fall"][Math.floor(m%12/3)];
      const filtered = p.rows.filter(r=>{
        const group = family==="nyc"?season(Number(r.day.slice(5,7))):r.day<"2012"?"2008–11":"2012–15";
        return (!period || group===period) && (!$("#evMiss").checked || Number(r[method]>=.5)!==r.y);
      });
      $("#evAudit").innerHTML=`<p>${filtered.length} of ${g.n} cases</p>`+
        table(["Target","Yes","Outcome",family==="nyc"?"Forecast":"Prior headline / core","Actual","Input UTC","Cutoff UTC","Label UTC"],
          filtered.map(r=>[r.day,pct(r[method],1),r.y?"Yes":"No",family==="nyc"?r.forecast+"°F":r.x.map(v=>num(v,1)+"%").join(" / "),
            family==="nyc"?r.actual+"°F":num(r.actual/10,1)+"%",fmtTime(r.issue),fmtTime(r.cutoff),fmtTime(r.published)]));
    }
    const fmtTime=fmt;
    box.onchange=scoreView;
    scoreView();
  }
  root.querySelectorAll("#eventFamilies button").forEach(b=>b.onclick=()=>render(b.value));
  render("cpi");
}
