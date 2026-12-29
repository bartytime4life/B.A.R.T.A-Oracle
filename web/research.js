"use strict";

// This panel lives only in the market view. It has no ledger or account methods.
function contractPanel(host, market, received, candidates, when) {
  const current = {...market, received};
  const others = candidates.filter(row => row.ticker !== current.ticker);
  const label = row => row.label || row.ticker;
  const implied = row => ContractMath.quote(row);
  const prices = row => [esc(label(row)), pct(implied(row)?.midpoint, 3),
    implied(row) ? num(implied(row).spread * 100, 2) + "¢" : "—", when(row.close)];
  host.innerHTML = `<div class="split"><div><div class="eyebrow">Public data · No orders</div>
    <h2>Contract lab</h2></div>${tag("Hypothetical", "blue")}</div>
    <div class="labFacts"><div>${metric("Yes midpoint",pct(implied(current)?.midpoint,3),"Bid / ask proxy")}</div>
    <div>${metric("Spread",implied(current) ? num(implied(current).spread*100,2)+"¢" : "—","Before fees")}</div>
    <div id="ksClock"></div></div>
    <p id="ksAge"></p>
    ${others.length ? `<details><summary>Compare contracts in this event</summary>
      <label>Compare with<select id="ksCompare">${choose(others.map(r => [r.ticker,label(r)]),others[0].ticker)}</select></label>
      <div id="ksPair"></div></details>` : ""}
    <div class="labInputs">
      <label>Side<select name="side"><option value="yes">Yes</option><option value="no">No</option></select></label>
      ${input("Contracts","count",1,1,10000)}
      ${input("Your Yes probability (%)","yes","",0,100,.01)}
      ${input("Uncertainty (± points)","error",5,0,100,.01)}
      ${input("Taker multiplier","multiplier","",0,10,.01)}
    </div>
    <label class="labCheck"><input type="checkbox" name="fees" autocomplete="off">
      I checked the general taker formula and multiplier for this contract.</label>
    <p>Use the <a target="_blank" rel="noopener noreferrer" href="https://kalshi.com/fee-schedule">current schedule ↗</a>.
      Direct members only. Leave blank for unknown or special pricing.</p>
    <div id="ksEstimate" aria-live="polite" class="stack"></div>
    <details><summary>How these estimates work</summary>
      <p>The midpoint averages the listed Yes bid and ask. It is a price proxy.
      The hypothetical buyer takes the opposite bids at $1 minus their prices. The calculation
      walks up to five levels, treating each level as one fill. The general taker fee is
      0.07 × multiplier × size × price × (1 − price), rounded up to microdollars.
      The estimate includes direct-member rounding and accumulated rebates at $0.0001 precision.</p>
      <p>Break-even probability equals total cost divided by the number of $1 contracts.
      Expected net equals the selected side’s probability times payout minus total cost.
      Slippage is the extra cost beyond the best price and is already included. Assumes
      binary settlement with no early exit. Fill sizes, fees and settlement may differ.</p>
    </details>`;
  const el = name => host.querySelector(`[name="${name}"]`);
  const compare = host.querySelector("#ksCompare");
  if (compare) {
    compare.onchange = () => {
      const other = others.find(row => row.ticker === compare.value);
      host.querySelector("#ksPair").innerHTML = table(["Contract","Yes midpoint","Spread","Close"],
        [prices(current), prices(other)]);
    };
    compare.onchange();
  }
  let book = null, timer, lastMarkup;
  function redraw() {
    clearTimeout(timer);
    if (!host.isConnected) return;
    const now = Date.now(), age = at => Math.max(0, Math.floor((now - Date.parse(at))/1000));
    const left = Math.ceil((Date.parse(market.close)-now)/60000);
    const duration = left <= 0 ? "Closed" : left < 60 ? left+"m" : left < 1440 ?
      Math.floor(left/60)+"h "+left%60+"m" : Math.floor(left/1440)+"d "+Math.floor(left%1440/60)+"h";
    host.querySelector("#ksClock").innerHTML = metric("Time to close",duration,"Scheduled");
    const resolution = Math.ceil((Date.parse(market.expected) - now) / 60000);
    const expiry = !market.expected ? "unavailable" : when(market.expected) +
      (resolution > 0 ? " (about " + (resolution < 60 ? resolution+"m" :
        resolution < 1440 ? Math.ceil(resolution/60)+"h" : Math.ceil(resolution/1440)+"d") + " left)" : " (time passed)");
    const stale = ContractMath.freshness(received, market.close, now) ||
      (book && ContractMath.freshness(book.received,market.close,now));
    const info = host.querySelector("#ksAge");
    info.className = stale ? "gold" : "";
    info.textContent = `Listing received ${age(received)}s ago · ${book ? "Book received "+age(book.received)+"s ago" : "Book not loaded"} · Estimated resolution ${expiry}. Quotes may be cached.`;
    const number = name => el(name).validity.valid ? el(name).valueAsNumber : NaN;
    const result = ContractMath.evaluate(current, book, {
      side: el("side").value, count: number("count"), yes: number("yes"), error: number("error"),
      multiplier: el("fees").checked ? Math.round(number("multiplier")*100) : null
    }, now);
    const output = host.querySelector("#ksEstimate");
    const render = result.reason ? `<p class="note gold">ABSTAIN · ${esc(result.reason)}</p>` :
      `<div class="labFacts">
        ${metric("Break-even",pct(result.breakEven,3),"Selected side")}
        ${metric("Maximum loss",usd(result.loss,4),"Includes fees","red")}
        ${metric("Net if correct",usd(result.gain,4),"At settlement",tone(result.gain))}
      </div>
      <div>${lines([["Average price",usd(result.average,5)],["Depth used",result.fills+(result.fills === 1 ? " level" : " levels")],
        ["Slippage",usd(result.slippage,6)],["Estimated fees",usd(result.fees,6)]])}</div>
      ${heading("Expected net by probability")}
      ${result.range.map((p,i) => `<div class="labRange">
        <span>${pct(p,2)}</span><div><i style="width:${100*p}%"></i><b style="left:${Math.min(100,100*result.breakEven)}%"></b></div>
        <strong class="${tone(result.expected[i])}">${usd(result.expected[i],4)}</strong></div>`).join("")}
      <p>Low, central and high estimates for the selected side. The amber line marks break-even, capped at 100% on the chart.
      ${result.expected[0] <= 0 && result.expected[2] >= 0 ? "The sign changes or reaches zero inside this range." : ""}</p>`;
    if (lastMarkup !== render) {
      output.innerHTML = render;
      lastMarkup = render;
    }
    timer = setTimeout(redraw, 1000);
  }
  host.addEventListener("input", event => {
    if (event.target === el("multiplier")) el("fees").checked = false;
    redraw();
  });
  redraw();
  return fresh => { book = fresh; redraw(); };
}

async function forwardLab() {
  main.innerHTML = title("Forecast journal", "Binary events · Local paper research",
    button("go:forward55","Prospective forecasts") + button("go:journal","Decision journal") + button("go:data","Backup & integrity")) +
    '<div id="forwardLab" class="stack"></div>';
  const root = $("#forwardLab");
  if (!connected) {
    root.innerHTML = '<section class="card"><h2>Offline preview</h2><p>Open the local app to lock and score a paper forecast. No forecasts are bundled.</p></section>';
    return;
  }
  const time = seconds => new Date(seconds * 1000).toISOString().slice(0,16).replace("T"," ") + " UTC";
  const fields = `<div class="labInputs">
    ${input("Yes bid (¢)","bid","",.01,99.99,.01)}${input("Yes ask (¢)","ask","",.01,99.99,.01)}
    ${input("Fee (¢)","fee","",0,100,.01)}${input("Slippage (¢)","slip","",0,99.99,.01)}
    </div>`;
  function rowCard(row, now) {
    const resolved = row.outcome != null, open = now < row.cutoff;
    const status = resolved ? row.outcome.toUpperCase() : open ? "Locked" : "Awaiting evidence";
    const benchmark = row.benchmarked ? `<p>Benchmark ${pct((row.bid+row.ask)/20000,3)} · ${time(row.benchmarked)}
      · Yes cost ${usd((row.ask+row.slip+row.fee)/10000,4)}</p>` :
      open && !resolved ? `<form data-step="benchmark" data-case="${esc(row.case)}" class="stack">
        <p>Optional benchmark for one hypothetical Yes contract. Enter a contemporaneous two-sided quote
        and your cost assumptions. This snapshot cannot be edited later.</p>${fields}
        <button>Lock benchmark</button></form>` : "<p>No pre-cutoff benchmark</p>";
    const resolve = resolved ? `<p>${esc(row.evidence)} · ${time(row.resolved)}</p>` :
      open ? "" : `<form data-step="resolve" data-case="${esc(row.case)}" class="stack">
        <label>Observed outcome<select name="outcome" required><option value="">Choose…</option>
        <option value="yes">Yes</option><option value="no">No</option><option value="void">Void or indeterminate</option></select></label>
        <label>Public resolution source<input name="evidence" required minlength="3" maxlength="180"></label>
        <button>Record final outcome</button></form>`;
    const reject = open && !resolved && row.case!=="CPI53-202612" ?
      `<details><summary>Reject an invalid entry</summary>
        <form data-step="reject" data-case="${esc(row.case)}" class="stack">
        <label>Reason<select required name="reason"><option value="">Choose…</option>
          <option value="bad-rule">Invalid resolution rule</option><option value="bad-input">Input error</option>
          <option value="duplicate">Duplicate case</option><option value="wrong-version">Incorrect version</option>
        </select></label><p>Only before cutoff. This permanently closes the entry and keeps its history.</p>
        <button>Record rejection</button></form></details>` : "";
    const yes = row.outcome==="yes";
    const error = yes || row.outcome==="no" ? `<p>${(row.prob>=5000)===yes?"Correct side":"Miss"} at 50% ·
      ${pct(Math.abs(row.prob/10000-Number(yes)),2)} away from the outcome.
      ${yes?"A higher probability would reduce this loss.":"A lower probability would reduce this loss."}
      Review the original rule and evidence before attributing a cause.</p>` : "";
    return `<details class="card forwardCase"><summary>${esc(row.case)} · ${pct(row.prob/10000)} Yes · ${status}</summary>
      <div class="stack"><strong>${esc(row.rule)}</strong><p>${esc(row.model)} · Locked ${time(row.locked)} · Cutoff ${time(row.cutoff)}</p>
      ${benchmark}${resolve}${error}${reject}<p role="alert" class="red"></p></div></details>`;
  }
  function progress(group) {
    const values=group.history;
    if (!values.length) return "";
    const x=i=>values.length===1?160:5+310*i/(values.length-1);
    const y=(field,v)=>5+90*(field==="bias"?(1-v)/2:1-v);
    function plot(field,label) {
      const points=values.map((v,i)=>x(i)+","+y(field,v[field])).join(" ");
      return `<div><h3>${label}</h3><svg viewBox="0 0 320 100" role="img" aria-label="${label} over ${values.length} results. Values in the table below.">
        <path d="M5 5H315 M5 ${y(field,0)}H315 M5 95H315" stroke="currentColor" opacity=".3"/>
        <polyline points="${points}" fill="none" stroke="var(--accent,currentColor)" stroke-width="2"/>
        <circle cx="${x(values.length-1)}" cy="${y(field,values.at(-1)[field])}" r="3" fill="currentColor"/></svg></div>`;
    }
    return `<h3>Cumulative results · ${values.length} settled</h3>
      <div class="labInputs">${plot("brier","Brier · 0 to 1")}${plot("bias","Forecast bias · −1 to 1")}</div>
      <p>Read left to right in settlement order. A positive bias means Yes was overestimated. Both charts favor values close to zero.</p>
      <details><summary>Scores by version and settlement</summary>
        ${table(["Version","Resolved","Brier","Log loss","Rejected"],Object.entries(group.versions).map(([k,v])=>
          [esc(k),v.resolved,num(v.brier,4),num(v.logLoss,4),v.rejected]))}
        ${table(["Through","Brier","Bias","Log loss","Matched","Paper net"],values.map(v=>
          [esc(v.case),num(v.brier,4),num(v.bias,4),num(v.log,4),v.matched,v.net==null?"—":usd(v.net/10000,4)]))}
      </details>`;
  }
  function summary(group) {
    return `<section class="card stack">
      ${heading("Forecast performance",tag("Paper only","blue"))}
      <div class="labFacts">
        ${metric("Brier score",num(group.brier,4),group.resolved+" resolved")}
        ${metric("Log loss",num(group.logLoss,4),"Natural logarithm")}
        ${metric("Matched score",num(group.paired,4),group.matched+" paired")}
        ${metric("Midpoint score",num(group.midpoint,4),"Same cases")}
        ${metric("Paper net",group.netUnits == null ? "—" : usd(group.netUnits/10000,4),"One Yes per pair")}
      </div>
      <p>Log loss penalizes confident misses. Probabilities are clipped to 0.000001–0.999999 for this score.
      Matched log loss · forecast ${num(group.pairedLog,4)} · midpoint ${num(group.midpointLog,4)}.</p>
      <p>Brier score is the mean squared difference between the forecast and the outcome (Yes = 1, No = 0).
      Lower is better. The matched columns compare the same cases. Paper net buys one Yes at the entered ask
      plus slippage and fee, then holds to settlement. This is a cost illustration, independent of your forecasts.</p>
      <div class="split"><h3>Calibration · 95% intervals</h3><small>${group.pending} pending · ${group.void} void · ${group.rejected} rejected</small></div>
      ${group.calibration.length ? group.calibration.map(c => `<div class="calBin">
        <strong>${20*c.bin}–${20*(c.bin+1)}%</strong>
        <div class="calTrack"><i style="left:${100*c.interval[0]}%;width:${100*(c.interval[1]-c.interval[0])}%"></i>
          <b style="left:${100*c.predicted}%"></b><em style="left:${100*c.observed}%"></em></div>
        <span>${pct(c.predicted,1)} / ${pct(c.observed,1)} · n=${c.count}</span></div>`).join("") :
        '<p class="note">No resolved cases in this cohort. Pending and void outcomes do not count.</p>'}
      <p>Amber ticks show mean forecasts. Green dots show observed Yes rates. Bands are Wilson intervals for
      independent observations. Related events can make them too narrow. Results are descriptive only.</p>${progress(group)}
    </section>`;
  }
  root.innerHTML = `<section class="card stack">
    <div class="split"><div><div class="eyebrow">Before seeing the result</div><h2>Lock a Yes probability</h2></div>
    ${tag("Append only","glow")}</div>
    <p>Define a measurable rule before reviewing a quote. Reserve holdout cases for a frozen method.
    Use only your own non-sensitive research. These notes enter the local paper journal and its backups.</p>
    <form class="stack" id="forecastLock" data-step="lock" autocomplete="off">
      <div class="labInputs">
      <label>Case label<input name="case" required maxlength="32" pattern="[A-Z][A-Z0-9_\\-]{1,31}" placeholder="STUDY-01"></label>
      ${input("Yes probability (%)","prob","",0,100,.01)}
      <label>Model version<input name="model" value="manual-v1" required minlength="2" maxlength="36" placeholder="manual-v1"></label>
      <label>Cohort<select name="cohort"><option value="practice">Practice</option><option value="holdout">Holdout</option></select></label>
      <label>Cutoff in UTC<input type="datetime-local" name="cutoff" required></label></div>
      <label>Resolution rule<input required name="rule" minlength="3" maxlength="180" placeholder="Specify the measure, threshold, date and public source"></label>
      <div class="row"><button class="primary">Lock forecast</button><small>Time is recorded by your local server. Entries cannot be edited.</small></div>
      <p role="alert" class="red"></p>
    </form></section>
    <div class="split"><div class="segment" id="forwardCohorts">
      <button type="button" value="practice">Practice</button><button type="button" value="holdout">Holdout</button>
    </div><button id="forwardRefresh">Refresh journal</button></div>
    <p role="status" id="forwardStatus"></p><div class="stack" id="forwardResult"></div>`;
  let cohort = "practice", generation = 0;
  const result = $("#forwardResult"), status = $("#forwardStatus");
  async function refresh(note = "") {
    const id = ++generation;
    result.replaceChildren();
    status.textContent = "Checking ledger…";
    try {
      const report = await api("forwardReport");
      if (!root.isConnected || id !== generation) return;
      const rows = report.rows.filter(r => r.cohort === cohort);
      status.textContent = note + " " + rows.length + (rows.length === 1 ? " case · " : " cases · ") + time(report.asOf);
      root.querySelectorAll("#forwardCohorts button").forEach(el => {
        el.classList.toggle("active", el.value === cohort);
        el.setAttribute("aria-pressed", String(el.value === cohort));
      });
      result.innerHTML = summary(report.cohorts[cohort]) + heading("Locked forecasts") +
        '<p>Open a case to add a benchmark before cutoff. Refresh after cutoff to record a final result with its source.</p>' +
        rows.map(row => rowCard(row, report.asOf)).join("");
    } catch {
      if (id === generation) status.textContent = "Could not read the journal. Check storage before continuing.";
    }
  }
  root.querySelectorAll("#forwardCohorts button").forEach(el => el.onclick = () => {
    cohort = el.value; refresh();
  });
  $("#forwardRefresh").onclick = () => refresh();
  root.onsubmit = async event => {
    event.preventDefault();
    event.stopPropagation();
    const form = event.target, submit = form.querySelector("button");
    if (submit.disabled) return;
    const step = form.dataset.step;
    const data = Object.fromEntries(new FormData(form));
    if (step !== "lock") data.case = form.dataset.case;
    if (step === "lock") data.cutoff = Date.parse(data.cutoff + "Z") / 1000;
    for (const key of ["prob","bid","ask","slip","fee"]) {
      if (key in data) data[key] = Math.round(Number(data[key])*100);
    }
    submit.disabled = true;
    try {
      await api("forwardEntry", {step, input:data});
      if (!root.isConnected) return;
      if (step === "lock") {
        cohort = data.cohort;
        form.reset();
      }
      await refresh("Saved " + data.case + ".");
    } catch (error) {
      form.closest(".card").querySelector('[role="alert"]').textContent =
        error instanceof TypeError ? "Refresh before retrying to check whether the entry was saved." : error.message;
    } finally {
      submit.disabled = false;
    }
  };
  await refresh();
}

async function systemHealth() {
  main.innerHTML = title("System health","Local checks · No provider requests",button("go:health","Refresh checks")) +
    '<div id="localHealth" class="stack"></div>';
  const root = $("#localHealth");
  if (!connected) {
    root.innerHTML = '<p class="note">Offline preview · No ledger or private account is available.</p>';
    return;
  }
  root.innerHTML = '<p role="status">Verifying paper receipts and datasets…</p>';
  try {
    const state = await api("verify");
    if (!root.isConnected) return;
    if (!state.verified) throw Error();
    root.innerHTML = `<div class="labFacts">
      ${metric("Paper ledger","Verified",state.events+(state.events === 1 ? " event" : " events"),"green")}
      ${metric("Live orders","Disabled","Paper only")}
      ${metric("Private reader",document.body.dataset.kalshiBalance === "yes" ? "Opted in" : "Off","No authentication test")}
    </div>
    <div class="columns equal"><section class="card stack">${heading("Evidence and storage")}
      <p>Receipt chain and imported data passed a deep check. This does not establish the accuracy of third-party sources.</p>
      <div class="row">${button("go:data","Data & integrity")}${button("go:journal","Journal")}</div>
      <hr>${heading("Backup and recovery")}
      <p>Create a verified copy, save the digest separately and stop the server before restoring.
      Restore into an unused directory and verify it before switching. Never overwrite your original.</p>
      <div class="row">${button("backup","Create backup","primary")}${button("verify","Verify again")}</div>
    </section><section class="card stack">${heading("Market research")}
      <p>Review public contracts and manual quotes. Private checks require a confirmed read-only key.
        The forecast journal accepts independent paper estimates. No automatic account imports.</p>
      <div class="row">${button("go:kalshi","Kalshi markets")}${button("go:forward","Forecast journal")}</div>
      <hr>${heading("Simulation")}
      <p>The paper desk uses its own fictional LAB instrument and cash. It cannot submit a live order.
        Kalshi paper orders keep a separate ledger with its own backup button.</p>
      <div class="row">${button("go:desk","Paper desk")}${button("go:paperOrders","Kalshi paper orders")}</div></section></div>`;
  } catch {
    root.innerHTML = '<p role="alert" class="note red">Verification unavailable. Preserve the original ledger and check a separate backup before continuing.</p>';
  }
}
