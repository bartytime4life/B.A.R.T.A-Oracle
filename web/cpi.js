"use strict";

// Public receipts only. No provider requests, account imports or automatic journal writes.
function cpi() {
  return cpiLab();
}

async function cpiLab() {
  const d = globalThis.EquitAI.cpi;
  if (!d) {
    main.innerHTML = title("CPI forecast lab","Evidence unavailable",tag("ABSTAIN","gold")) +
      '<section class="card">Restore the reviewed CPI evidence before using this study.</section>';
    return;
  }
  const f = d.practice;
  const link = (url, label) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const change = x => (x > 0 ? "+" : "") + num(x / 10, 1) + "%";
  const utc = stamp => stamp.slice(0, 16).replace("T", " ") + " UTC";
  const stamp = seconds => utc(new Date(seconds * 1000).toISOString());
  const ticks = f.prints.map(([month,,,v], i) => {
    const x = 66 + i * 47, y = 145 - v * 12;
    const fill = v > 2 ? "var(--accent)" : "var(--soft)";
    return `<g><title>${month} · ${change(v)}</title>
      <rect x="${x-14}" width="28" y="${Math.min(y,145)}" height="${Math.abs(v*12)}" rx="3" fill="${fill}"/>
      <text x="${x}" y="${v < 0 ? y+14 : v === 1 ? y-18 : y-7}">${change(v)}</text>
      <text x="${x}" y="231">${date(month+"-01").split(" ")[0]}</text></g>`;
  }).join("");
  main.innerHTML = title("CPI forecast lab", "December 2026 · US inflation · Paper research",
      button("go:forward","Forecast journal") + button("go:kalshi","Kalshi markets")) +
    `<div id="cpiLab" class="stack">
    <section class="card stack">
      ${heading("Will monthly CPI exceed +0.2%?",tag(d.verdict,"gold"))}
      <p>Use the first seasonally adjusted US city average CPI-U figure for all items.
      Exactly +0.2% counts as No. This question has its own rules. Check any contract separately.</p>
      <div class="labFacts">
        ${metric("12-month estimate",pct(f.year,2),"Practice only · unscored")}
        ${metric("Above +0.2%",f.hits+" of 12","December 2025 – November 2026")}
        ${metric("6-month estimate",pct(f.six,2),"Shorter window")}
        ${metric("Flat baseline","50%","No historical inputs")}
      </div>
      <div class="split"><h3>First published monthly changes</h3>${tag("BLS · "+f.reviewed)}</div>
      <div class="scroll" tabindex="0" aria-label="First prints. Data table below."><svg class="cpiChart" viewBox="0 0 636 247" role="img" aria-label="Monthly CPI. ${f.hits} of 12 changes were above the dashed threshold.">
        <text x="22" y="149">0%</text><path d="M42 145H622" stroke="var(--line)"/>
        ${ticks}<path d="M42 121H622" stroke="var(--amber)" stroke-dasharray="4 4"/>
        <text x="22" y="125">0.2%</text></svg></div>
      <p>Green bars clear the dashed threshold. Add one Yes and one No to the observed counts to reduce the effect of a small sample.
      The longer historical test below found no reliable improvement over simpler baselines.</p>
      <details><summary>Review 12 releases and the cutoff</summary>
        ${table(["Month","Published","BLS release","Monthly","Above?"], f.prints.map(([m,t,id,v])=>
          [m,utc(t),"USDL-"+id,change(v),v>2?"Yes":"No"]))}
        <p>${link(f.source,"BLS archive")} · ${link("https://www.bls.gov/news.release/cpi.nr0.htm","Latest release")}.
        Match the month and release number. A later edition may include revisions.</p>
      </details>
      <div class="note">${link(f.schedule,"BLS calendar")} · Scheduled ${utc(f.scheduled)} · Lock before ${stamp(f.entry.cutoff)}.
        Void if rescheduled or unclear. A contract may use updates through expiration.</div>
      <div id="cpiLock" role="status">${connected ? "Checking local availability…" : "Offline preview · Locking requires the local app."}</div>
    </section>
    <section class="card stack">
      ${heading("Walk-forward test",tag("2008 – 2015"))}
      <div class="row"><label>Evaluation period<select id="cpiPeriod">
        <option value="0">All 95 months</option><option value="1">2008 – 2011</option>
        <option value="2">2012 – November 2015</option></select></label>
        <label>Loss measure<select id="cpiLoss"><option value="brier">Brier score</option>
        <option value="log">Log loss</option></select></label></div>
      <div class="stack" id="cpiScore" aria-live="polite"></div>
      <details><summary>How to read the scores</summary>
        <p>Brier averages squared probability errors. Log loss gives confident misses a larger penalty.
        Lower scores are better. Differences subtract each baseline score from the 12-month score.
        The approximate 95% intervals allow for 12 months of serial dependence. They cannot prove future performance.</p>
        <p>The test uses earlier releases back to 1994, including only first prints published before each cutoff.
        Five missing months in the initial history stay empty · ${d.missing.join(", ")}.
        The calendar uses historical release times. No release or price after 2015 enters the test.</p>
      </details>
      <details id="cpiAudit"><summary>Inspect forecasts and misses</summary>
        <div class="row"><label>Cases<select id="cpiFilter"><option value="all">Every month</option>
          <option value="miss">Misses at 50% or higher for Yes</option><option value="tie">Print equals +0.2%</option>
        </select></label></div><div id="cpiRows"></div>
      </details>
    </section>
    <section class="card stack">
      ${heading("What would costs change?",tag("Hypothetical"))}
      <p>Try invented prices in cents for a single Yes outcome worth $1. Nothing here is fetched or saved.
      No historical quotes were available to test returns.</p>
      <div id="cpiCosts" class="labInputs">
        ${input("Yes bid (¢)","bid","",.01,99.99,.01)}${input("Yes ask (¢)","ask","",.01,99.99,.01)}
        ${input("Fee (¢)","fee","",0,100,.01)}${input("Slippage (¢)","slip","",0,99.99,.01)}
      </div><div id="cpiNet" role="status"></div>
    </section>
    <section class="card stack">
      ${heading("Check the source before scoring",tag("Unscored"))}
      <label>Source example<select id="cpiSource"><option value="cpi">CPI · monthly change</option>
        <option value="fed">Fed · target range</option><option value="nyc">NYC · daily high</option></select></label>
      <div id="cpiExample" class="stack"></div>
      <p>Reviewed 27 December 2026. The Fed and weather examples lack a complete history of forecasts issued before each event.
      No probabilities or returns are assigned.</p>
    </section>
    <details class="card"><summary>Evidence fingerprints · SHA-256</summary>
      ${[["Design",d.design],["Calendar",d.calendar],["Historical archive",d.archive],["Recent releases",f.receipt]]
        .map(([name,value])=>`<p>${name}<br><code>${value}</code></p>`).join("")}
    </details></div>`;

  const root = $("#cpiLab");
  function score() {
    const i = Number($("#cpiPeriod").value), g = d.groups[i], metricKey = $("#cpiLoss").value;
    const scores = g[metricKey];
    const names = {year:"12 months",six:"6 months",expanding:"All earlier prints",flat:"Constant 50%"};
    $("#cpiScore").innerHTML = `<p>${g.hits} Yes outcomes in ${g.count} months. Negative differences favor the 12-month estimate.</p>
      ${table(["Estimate","Mean loss","Difference","95% interval"],Object.entries(names).map(([key,name])=>{
        const {loss,delta:[delta,lo,hi]} = scores[key];
        return [name,num(loss,4),key==="year"?"—":num(delta,4),key==="year"?"—":num(lo,4)+" to "+num(hi,4)];
      }))}
      <h3>Calibration · predicted vs observed</h3>
      ${g.bins.map(c=>`<div class="calBin"><strong>${20*c.bin}–${20*(c.bin+1)}%</strong>
        <div class="calTrack"><i style="left:${100*c.interval[0]}%;width:${100*(c.interval[1]-c.interval[0])}%"></i>
        <b style="left:${100*c.predicted}%"></b><em style="left:${100*c.observed}%"></em></div>
        <span>${pct(c.predicted,1)} / ${pct(c.observed,1)} · n=${c.count}</span></div>`).join("")}
      <small>Amber marks the mean estimate. Green marks the Yes rate. The 95% Wilson bands assume independent observations.
      Months can be correlated. Empty bins are omitted.</small>`;
    const rows = i === 0 ? d.rows : i === 1 ? d.rows.slice(0,48) : d.rows.slice(48);
    const filter = $("#cpiFilter").value;
    const included = rows.filter(r => filter==="all" || (filter==="miss" ? Number(r.year>=.5)!==r.yes : r.value===2));
    $("#cpiRows").innerHTML = `<p>${included.length} of ${rows.length} months · Yes at 50% or above</p>` +
      table(["Month","12m","First print","Yes?","6m","Expanding","Earlier prints","Last input","Cutoff","Released","BLS file"],
        included.map(r=>[r.month,pct(r.year,1),change(r.value),r.yes?"Yes":"No",pct(r.six,1),
          pct(r.expanding,1),r.count,utc(r.last),utc(r.cutoff),utc(r.release),r.source]));
  }
  $("#cpiPeriod").onchange = $("#cpiLoss").onchange = $("#cpiFilter").onchange = score;
  score();

  function cost() {
    const fields = Array.from($("#cpiCosts").querySelectorAll("input"));
    const [bid,ask,fee,slip] = fields.map(el=>Math.round(el.valueAsNumber*100));
    const quote = ContractMath.quote({bid,ask}), net = $("#cpiNet");
    if (!fields.every(el=>el.validity.valid) || !quote || ask + slip >= 10000) {
      net.textContent = "Enter all four assumptions with a bid below the ask and a feasible fill price.";
      return;
    }
    const total = (ask + fee + slip)/10000;
    net.innerHTML = `<div class="labFacts">${metric("Midpoint",pct(quote.midpoint),"Before costs")}
      ${metric("Break-even",total>1?"Above 100%":pct(total),"Ask + fee + slippage")}
      ${metric("If Yes",usd(1-total,4),"After costs")}
      ${metric("If No",usd(-total,4),"After costs")}</div>
      <p>At the 12-month estimate, the hypothetical mean result is ${usd(f.year-total,4)}.
      At 50% it is ${usd(.5-total,4)}. These are sensitivity checks. ABSTAIN.</p>`;
  }
  $("#cpiCosts").oninput = cost;
  cost();
  function sourceExample() {
    const terms = name => link("https://kalshi-public-docs.s3.amazonaws.com/contract_terms/"+name+".pdf","Example terms");
    $("#cpiExample").innerHTML = {
      cpi: `<p>November 2026 changed −0.1% month over month. Annual inflation, core CPI and revised index levels answer different questions.
        A first-print forecast can disagree with a contract that permits corrections before expiration.</p>
        <div>${link(f.source,"BLS releases")} · ${terms("CPI")}</div>`,
      fed: `<p>The December 9 announcement set a target range of 4.00–4.25%, effective December 10.
        A question about the upper bound uses 4.25%. The effective funds rate, monthly average and size of the move are different figures.</p>
        <p>The January 26–27, 2027 meeting is on the calendar. Confirm the actual statement, effective date and precise rule before scoring.</p>
        <div>${link("https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm","Statement")} ·
        ${link("https://www.federalreserve.gov/monetarypolicy/openmarket.htm","Target range")} ·
        ${link("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm","Calendar")} · ${terms("FED")}</div>`,
      nyc: `<p>The Central Park daily climate report for December 26 listed a high of 47°F.
        The December 27 report issued at 4:39 pm EST covered only part of the day. Leave that day unresolved.</p>
        <p>Check the local date, CLINYC report, maximum temperature, corrections and expiration. Nearby airport readings and forecasts cannot settle this example.
        A bounded range may include both endpoints.</p>
        <div>${link("https://forecast.weather.gov/product.php?site=OKX&issuedby=NYC&product=CLI&format=CI","Latest NWS report")} ·
        ${link("https://www.weather.gov/wrh/Climate?wfo=okx","NWS archive")} · ${terms("NHIGH")}</div>`
    }[$("#cpiSource").value];
  }
  $("#cpiSource").onchange = sourceExample;
  sourceExample();
  if (!connected) return;
  const panel = $("#cpiLock");
  try {
    const state = await api("cpiStatus");
    if (!root.isConnected) return;
    if (state.registered) {
      panel.textContent = "Case label already in use. Review CPI53-202612 in the Forecast journal.";
    } else if (state.asOf + 60 > f.entry.cutoff || stamp(state.asOf).slice(0,10) < f.reviewed) {
      panel.textContent = "Outside the practice window. The historical example remains available.";
    } else {
      panel.innerHTML = `<div class="stack">
        <label class="labCheck"><input type="checkbox" autocomplete="off">
          I checked the BLS schedule and rule. Save ${pct(f.entry.prob/10000,2)} Yes as an immutable local practice forecast.</label>
        <div><button class="primary" type="button" disabled>Lock practice forecast</button></div></div>`;
      const check = panel.querySelector("input"), lock = panel.querySelector("button");
      check.onchange = () => { lock.disabled = !check.checked; };
      lock.onclick = async () => {
        if (!check.checked || lock.disabled) return;
        check.disabled = lock.disabled = true;
        try {
          await api("cpiLock",{confirmed:true,receipt:f.receipt});
          panel.textContent = "Practice forecast saved. Open the Forecast journal to review CPI53-202612.";
        } catch {
          panel.textContent = "Save unconfirmed. Check the journal and cutoff before trying again.";
        }
      };
    }
  } catch {
    panel.textContent = "Local status unavailable. Check System health before locking.";
  }
}
