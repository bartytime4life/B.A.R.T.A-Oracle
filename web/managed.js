"use strict";

const managedStates = {
  filled: ["Filled", "glow"], rejected: ["Rejected", ""], expired: ["Expired", ""],
  missed: ["Not filled", "gold"], cancelled: ["Cancelled", ""],
};

const yardsticks = { account: "This account", mix: "Plain mix", index: "S&P 500 style index fund" };

let managedReal = false;  // Which of the two accounts is shown

// What Alpaca's practice account did with an approved order, in a few words. `d.practice` is there only while it is connected.
function practiceWords(d) {
  const p = d.practice;
  if (!p) return "";
  if (p.problem) return " Alpaca: " + p.problem;
  return { filled: " Alpaca’s practice account filled it too.", open: " Alpaca’s practice account has it and is still working on it.",
    cancelled: " Alpaca cancelled it.", expired: " It expired at Alpaca.", rejected: " Alpaca rejected it." }[p.order] || "";
}

const practiceStates = { filled: ["Filled", "glow"], open: ["Working", "gold"], sending: ["Not sure", "gold"], unsure: ["Not sure", "gold"],
  unsent: ["Not sent", "red"], cancelled: ["Cancelled", ""], expired: ["Expired", ""], rejected: ["Rejected", "red"] };

// The managed account. The server keeps the limits, the prices and the records. This page only asks.
function managed() {
  main.innerHTML = title("Managed account", "Pretend money · You approve every order", '<span id="maTop" class="row"></span>');
  if (!connected) {
    main.innerHTML += `<section class="card stack"><h2>Offline preview</h2>
      <p>Start the local Python app to set up a pretend account. No account is bundled here.</p></section>`;
    return;
  }
  const desktop = document.body.dataset.kalshiBalance === "yes", real = desktop && managedReal;
  // Each kind of price has its own account, so results never mix.
  const ask = (action, payload = {}) => api(action, real ? { ...payload, prices: "real" } : payload);
  main.insertAdjacentHTML("beforeend", `<div class="stack">${desktop ? `<div class="row" id="maWhich" role="group" aria-label="Which account">
      <button type="button" data-prices="invented" aria-pressed="${!real}" class="${real ? "" : "primary"}">Invented prices</button>
      <button type="button" data-prices="real" aria-pressed="${real}" class="${real ? "primary" : ""}">Real prices</button>
      ${real ? button("go:connections", "Add or change price keys") : ""}</div>` : ""}
    <div id="managed" class="stack">
    <p id="maNotice" class="note" role="status">Opening the account…</p>
    <div id="maBody" class="stack"></div></div></div>`);
  const view = $("#managed"), notice = $("#maNotice"), body = $("#maBody"), top = $("#maTop");
  const clock = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" });
  const day = seconds => clock.format(new Date(seconds * 1000));
  const cash = cents => usd(cents / 100);
  const minute = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", hour: "numeric",
    minute: "2-digit", timeZone: "America/Chicago", timeZoneName: "short" });
  const when = seconds => minute.format(new Date(seconds * 1000));
  const side = value => value === "buy" ? "Buy" : "Sell";
  let working = false, again = false, draft = null, typed = null, asking = "", proposal = null, aiProblem = null, aiNew = false, shown = null;

  function say(text, bad = false) {
    notice.textContent = text;
    notice.classList.toggle("red", bad);
    notice.hidden = !text;
  }

  async function send(action, payload = {}, done = () => "") {
    if (working) return null;
    working = true;
    $("#maTop").querySelectorAll("button").forEach(el => { el.disabled = true; });
    view.querySelectorAll("button, input, select, textarea").forEach(el => { el.disabled = true; });
    try {
      const data = await ask(action, payload);
      if (!view.isConnected) return null;
      working = false;
      proposal = data.plan || null;  // Any other change makes the shown plan out of date.
      if (action === "managedSetup") {
        again = false;
        draft = null;
      }
      if (action === "managedOrder") typed = null;
      render(data);
      say(done(data));
      return data;
    } catch (err) {
      working = false;
      if (!view.isConnected) return null;
      const message = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
      if (action === "managedStatus") {
        body.innerHTML = "";
        top.innerHTML = "";
      } else {
        // The record may have been saved before the reply was lost, so show the ledger as it is.
        await send("managedStatus");
      }
      if (view.isConnected) say(message, true);
      return null;
    }
  }

  function form(s) {
    const v = draft || s.setup || { dollars: 10000, goal: "balance", years: 10, maxLossPct: 30, reservePct: 5,
      funds: Object.keys(s.choices.funds) };
    return `<section class="card stack"><h2>${s.setup ? "Start over" : "Set up a pretend account"}</h2>
      <p>${s.setup ? "This closes the account below and starts a new one. The old result stays on this page."
        : "Choose an amount, a goal and your limits. Only you can change them."}</p>
      <form id="maForm" class="stack">
        <div class="fields">
          ${input("Pretend amount ($)", "dollars", v.dollars, 1000, 1000000)}
          <label>Goal<select name="goal">${choose(Object.entries(s.choices.goals), v.goal)}</select></label>
          ${input("Years until you need it", "years", v.years, 1, 40)}
          ${input("Largest loss you could accept (%)", "maxLossPct", v.maxLossPct, 5, 60)}
          ${input("Always keep in cash (%)", "reservePct", v.reservePct, 1, 90)}
        </div>
        <fieldset class="row"><legend>Allowed investments</legend>${Object.entries(s.choices.funds).map(([k, name]) =>
          `<label class="row"><input type="checkbox" name="funds" value="${esc(k)}" ${v.funds.includes(k) ? "checked" : ""}>${esc(name)}</label>`).join("")}</fieldset>
        <div class="row"><button class="primary">${s.setup ? "Close it and start over" : "Create account"}</button>
          ${s.setup ? '<button type="button" id="maKeep">Keep this account</button>' : ""}</div>
      </form>
      <p>Use invented numbers, not your real balance. The loss limit guides the plan. It cannot promise that losses stop there.</p></section>`;
  }

  function limits(s) {
    const v = s.setup;
    return `<section class="card stack"><h2>Your goal and limits</h2><div>${lines([
      ["Goal", esc(s.choices.goals[v.goal])], ["Years until you need it", v.years],
      ["Largest loss you could accept", v.maxLossPct + "% · " + cash(v.dollars * v.maxLossPct)],
      ["Always in cash", v.reservePct + "%"],
      ["Allowed", v.funds.map(k => esc(s.choices.funds[k])).join("<br>")], ["Started", day(s.started)]])}</div>
      <p>These stay fixed while the account runs, so results stay comparable.</p></section>`;
  }

  const fund = (s, key) => `${esc(s.choices.funds[key])} <small>${esc(s.names[key])}</small>`;

  const listed = s => Object.keys(s.choices.funds).filter(k => s.quotes[k]);

  // Shown wherever a price is, so an invented one is never taken for real.
  const invented = s => s.real ? `<div class="note" id="maReal"><b>Real prices, pretend money.</b>
    From Alpaca. While the market is open they come from one exchange, IEX, so other exchanges may have better prices.
    Otherwise this shows the last closing price.</div>` : `<div class="note" id="maInvented"><b>Invented prices.</b>
    Oracle makes these up for practice. They are not market prices, and results here say nothing about real investing.</div>`;

  function prices(s) {
    return `<section class="card stack"><div class="split"><h2>${s.real ? "Prices" : "Invented prices"}</h2>
        ${tag(s.open ? "Market open" : "Market closed", s.open ? "glow" : "")}</div>
      ${table(["Fund", "Sell at", "Buy at"], listed(s).map(k => [fund(s, k), cash(s.quotes[k].bid), cash(s.quotes[k].ask)]))}
      <div class="split"><p>${s.marked ? "Checked " + when(s.marked) : "Not checked yet"}</p>
        <button type="button" id="maCheck">Check prices</button></div></section>`;
  }

  function holdings(s) {
    return `<section class="card stack"><h2>What you hold</h2>${s.positions.length ? table(["Fund", "Shares", "Cost", "Worth now", "Gain or loss"],
      s.positions.map(p => [fund(s, p.fund), num(p.shares, 0), cash(p.cost), cash(p.value),
        `<b class="${tone(p.value - p.cost)}">${cash(p.value - p.cost)}</b>`])) : "<p>Only cash.</p>"}
      <p>Dividends received ${cash(s.income)} · Fees paid ${cash(s.fees)} · Result from sales ${cash(s.realized)}</p></section>`;
  }

  const lineColors = { account: "accent", mix: "blue", index: "amber" };

  function compare(s) {
    const c = s.compare, start = s.setup.dollars * 100;
    const has = Object.keys(yardsticks).filter(k => c.rows[k]);
    return `<section class="card stack" id="maCompare"><h2>Is it beating the simple choices?</h2>
      ${table(["", "Worth now", "Result", "Largest drop"], has.map(k => [esc(yardsticks[k]), cash(c.rows[k].end),
        `<b class="${tone(c.rows[k].end - start)}">${cash(c.rows[k].end - start)}</b>`, num(c.rows[k].drop, 1) + "%"]))}
      ${has.length < 3 ? "<p>One comparison is missing, because a share split was reported late.</p>" : ""}
      ${c.days.length > 1 ? chart("maChart", "Account, plain mix and index fund") + legend(has.map(k => [esc(yardsticks[k]), lineColors[k]])) : ""}
      <p>All start with ${cash(start)} at the same prices, and include dividends, fees and the gap between buying and selling prices.
        ${c.span < 365 ? `This covers ${c.span} ${c.span === 1 ? "day" : "days"}. Under a year says very little.` : ""}</p>
      <p>Your plain mix · ${Object.entries(s.choices.funds).filter(([k]) => c.weights[k]).map(([k, name]) => `${esc(name)} ${c.weights[k]}%`).join(" · ")}
        · cash ${100 - Object.values(c.weights).reduce((a, b) => a + b, 0)}%. It rebalances when a fund is ${c.drift} points off.</p></section>`;
  }

  function draw(s) {
    const c = s.compare;
    if (c.days.length < 2) return;
    plot("maChart", c.days.map(d => date(d)), Object.keys(yardsticks).filter(k => c.rows[k]).map(k => ({
      label: k === "index" ? "Index fund" : yardsticks[k], data: c.rows[k].line.map(v => v / 100), c: lineColors[k] })), v => usd(v, 0));
  }

  // The newest date of each kind of evidence, so stale facts are easy to see.
  const dated = f => [["prices", "prices"], ["rates", "Treasury yields"], ["news", "Fed announcements"]].map(([kind, name]) =>
    [name, f.evidence.filter(e => e.kind === kind).map(e => e.date).sort().pop()]).map(([name, last]) =>
    `${name} ${last ? date(last) : "none recent"}`).join(" · ");

  // The AI wrote part of this. It is shown as plain text and labeled as the AI's.
  function opinion(s, f) {
    const has = f.probability !== null, said = f.reply;
    return `<article class="stack maForecast"><div class="split"><h3>${fund(s, f.fund)}</h3>
        ${tag(has ? `${f.probability}% chance of a gain` : "No view", has ? "glow" : "")}</div>
      <p>${has ? `By ${date(f.due)}, dividends included. It usually gains ${f.usual}% of the time.` : esc(f.note)}</p>
      ${said ? `${said.reason ? `<p><b>The AI’s reason</b> · ${esc(said.reason)}</p>` : ""}
        ${said.opposing ? `<p><b>The case against</b> · ${esc(said.opposing)}</p>` : ""}` : ""}
      <p><small>Newest evidence · ${dated(f)}</small></p>
      <details><summary>Evidence it was given · ${f.evidence.length}</summary>${lines(f.evidence.map(e =>
        [`${date(e.date)} · ${esc(e.source)}${said?.sources.includes(e.id) ? " · used" : ""}`, esc(e.text)]))}</details></article>`;
  }

  function forecasts(s) {
    const { rows, scores } = s.forecasts, latest = Object.keys(s.choices.funds).map(k => rows.find(f => f.fund === k)).filter(Boolean);
    const w = s.weekly;  // Only with real prices
    const why = w && !w.tests.length ? "Lock the AI’s test first. Then turn the AI on." : !s.ai.on ? "The AI is off. Only you can turn it on." : s.stopped ? "The account is stopped."
      : w && !s.toAsk.length ? `With real prices the AI is asked only on the first trading day of each week, so nobody can pick the good days. Next · ${date(w.next)}, 9:30 AM to 4 PM New York time.`
      : !s.toAsk.length ? "The AI has looked at every fund today." : !s.open ? "Ask from 9:30 AM to 4 PM New York time on a trading day." : "";
    const points = v => v === null ? "—" : num(v, 1);
    return `<section class="card stack" id="maAI"><div class="split"><h2>What the AI expects</h2>
        <div class="row"><button type="button" id="maSwitch">Turn the AI ${s.ai.on ? "off" : "on"}</button>
          <button type="button" id="maAsk" ${why || asking ? "disabled data-off" : ""}>Ask the AI</button></div></div>
      <p id="maAIState" role="status" ${s.ai.on ? "" : "hidden"}></p>
      <p id="maAsking" role="status">${esc(asking || why || `This first loads current yields from the US Treasury and announcements from the Federal Reserve, then can take a few minutes. The AI runs on this computer and never sees your account.${s.real ? " It reads EODHD’s daily closing prices, not the Alpaca prices your orders use." : ""}`)}</p>
      ${w && w.missed.length ? `<details id="maMissed"><summary>Missed weeks · ${w.missed.length}</summary>${lines(w.missed.map(m =>
        [date(m.day), m.funds.map(k => esc(s.choices.funds[k])).join(", ")]))}<p>These are never filled in later.</p></details>` : ""}
      ${latest.map(f => opinion(s, f)).join("")}
      ${scores.length ? `<h3>Has it been right?</h3>${table(["Version", "Asked", "Gave a view", "Scored", "AI error", "Usual rate’s error", "Against the plain mix"],
        scores.map((v, i) => [`${esc(v.by.model)} <small>${esc(v.by.digest.slice(0, 8))} · ${esc(v.by.rules.slice(0, 8))}</small>${i ? "" : "<br><small>Current</small>"}`,
          v.asked, v.views, `${v.scored}<br><small>${v.separate} separate</small>`, points(v.error), points(v.usualError),
          v.overMix === null ? "—" : `<b class="${tone(v.overMix)}">${v.overMix > 0 ? "+" : ""}${num(v.overMix, 2)}%</b>`]))}
        <p>Lower error is better, and 25 is a coin flip. The last column is what following the AI would have added to the plain mix, after trading costs. It counts separate tests only.
          Funds asked on the same day, and forecasts with overlapping dates, count as one separate test. ${s.real ? "" : "Prices are invented, so this proves nothing about the AI."}</p>` : ""}
      ${rows.length > latest.length || rows.some(f => f.result) ? `<details><summary>Every forecast · ${rows.length}</summary>${table(["Asked", "Fund", "Chance", "Usual", "Outcome"],
        rows.map(f => [date(f.day), fund(s, f.fund), f.probability === null ? "No view" : f.probability + "%", f.usual + "%",
          f.result ? `${f.result.up ? "Gained" : "Did not gain"} <small>${num(f.result.change, 1)}% by ${date(f.result.day)}</small>` : "Due " + date(f.due)]))}</details>` : ""}</section>`;
  }

  // The AI's test, with real prices only. Its terms come from the saved record once it is locked.
  function test(s) {
    const w = s.weekly;
    if (!w) return "";
    const states = { running: ["Running", "gold"], passed: ["Passed", "glow"], failed: ["Not passed", "red"] };
    const terms = t => lines([["Length", `${t.periods} separate periods of ${t.horizon} trading days`],
      ["To pass, both must be better than luck", `Smaller error than the usual rate<br>More than the plain mix, after costs of ${t.costPct}% each way`],
      ["How sure", `${t.sure}%${t.tries > 1 ? `, shared by ${t.tries} tries, so this one is stricter` : ""}`],
      ["Usual rate of a gain", Object.entries(t.usual).map(([k, v]) => `${esc(s.choices.funds[k])} ${v}%`).join("<br>")]]);
    const [now, ...old] = w.tests, again = now && (w.changed || aiNew || now.state !== "running");
    const version = t => `${esc(t.by.model)} ${esc(t.by.digest.slice(0, 8))} · ${esc(t.by.rules.slice(0, 8))}`;
    const lock = `<form id="maLock" class="stack"><label class="labCheck"><input type="checkbox" required> I understand that this test cannot be changed afterwards.</label>
      <div><button class="primary">Lock ${now ? "a new" : "this"} test</button></div></form>
      <p>If a period starts at every chance, it could end on ${date(w.earliest, true)} at the earliest. Weeks without a view make it longer.</p>`;
    return `<section class="card stack" id="maTest"><div class="split"><h2>The AI’s test</h2>${now ? tag(...states[now.state]) : ""}</div>
      ${now ? `<p><b>${now.state === "passed" ? "Passed. It beat the usual rate and the plain mix by more than luck." : "Not shown to beat the plain mix."}</b>
        ${now.state === "passed" ? "" : now.state === "failed" ? "The test is over." : "The result is read once, after the last period."}</p>
        <div>${lines([["Periods finished", `${now.done} of ${now.periods}`], ["Locked", day(now.time)], ["Version", version(now)],
          ...(now.earliest ? [["Earliest end", date(now.earliest, true)]] : []),
          ...(now.done ? [["Average so far", `Error ${num(Math.abs(now.edge), 1)} ${now.edge > 0 ? "smaller" : "larger"} than the usual rate’s<br>${now.gain > 0 ? "+" : ""}${num(now.gain, 2)}% against the plain mix`]] : [])])}</div>
        <details><summary>What was locked</summary>${terms(now)}</details>
        ${again ? `<div class="note">${w.changed || aiNew ? "The AI model or Oracle’s rules for it changed, so this test no longer fits." : "You can start another try."} A new test starts from zero and is stricter.</div>${lock}` : ""}`
      : `<p>Lock what counts as success before the first forecast, so nobody can move the goal later.</p>${terms(w.terms)}${lock}`}
      ${old.length ? `<details><summary>Earlier tests · ${old.length}</summary>${lines(old.map(t => [version(t),
        `${t.state === "running" ? "Replaced" : states[t.state][0]} · ${t.done} of ${t.periods}`]))}</details>` : ""}
      <p>Passing approves no real order.</p></section>`;
  }

  // Says whether the model is installed and running. Asked once after each change, not on every redraw.
  async function checkAI(s) {
    const show = () => {
      const el = $("#maAIState");
      if (!el) return;
      el.textContent = aiProblem ? `Not ready · ${aiProblem}` : `Ready · ${s.ai.model} is installed and Ollama is running.`;
      el.classList.toggle("red", Boolean(aiProblem));
    };
    if (!s.ai.on) return;
    if (aiProblem !== null) return show();
    try {
      const found = await ask("managedAI"), before = aiNew;
      if (s !== shown) return;  // The account changed meanwhile, and its own check follows.
      aiProblem = found.problem;
      if (!aiProblem) aiNew = found.changed;
      if (aiNew !== before && view.isConnected && !working) return render(s);  // Offer a new test, or stop offering one.
    } catch {
      return;  // Asking the AI will say what is wrong.
    }
    if (view.isConnected) show();
  }

  // The AI is slow, so the rest of the page, and the stop button, keep working meanwhile.
  async function askAI(s) {
    let failed = "";
    for (const [i, key] of s.toAsk.entries()) {
      asking = `The AI is reading about ${s.choices.funds[key]} · ${i + 1} of ${s.toAsk.length}`;
      if ($("#maAsking")) $("#maAsking").textContent = asking;
      if ($("#maAsk")) $("#maAsk").disabled = true;
      try {
        await ask("managedForecast", { fund: key });
      } catch (err) {
        failed = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
        aiProblem = null;
        break;
      }
      if (!view.isConnected) return;
    }
    asking = "";
    if (!view.isConnected) return;
    await send("managedStatus");
    if (view.isConnected) say(failed || "Forecasts saved. They will be scored when their day comes.", Boolean(failed));
  }

  function plan(s) {
    const p = proposal, held = s.waiting.length > 0;
    const head = `<div class="split"><h2>Proposed plan</h2><button type="button" id="maPlan" ${s.stopped || held ? "disabled data-off" : ""}>${p ? "Update plan" : "Make a plan"}</button></div>`;
    if (!p) return `<section class="card stack" id="maPlanCard">${head}
      <p>${held ? "Approve or reject the waiting orders first." : "Fixed rules turn your goal, limits and any recent AI forecast into orders. You see the reason, cost and risk first."}</p></section>`;
    const views = p.lines.map(l => s.forecasts.rows.find(f => f.id === l.forecast)).filter(f => f && f.tilt);
    return `<section class="card stack" id="maPlanCard">${head}
      <h3>What would change</h3>
      ${p.orders.length ? table(["Order", "Shares", "About", "Limit each", "Cost of trading"], p.orders.map(o =>
        [`${side(o.side)} ${fund(s, o.fund)}`, num(o.shares, 0), cash(o.amount), cash(o.limit), cash(o.cost)]))
        : `<p>${p.notes.length ? "No order can be written now." : `Nothing. Every fund is within ${p.small} points of its target.`}</p>`}
      <h3>Why</h3>
      ${table(["Fund", "Now", "Plain mix", "AI", "Target", "After this plan"], p.lines.map(l => [fund(s, l.fund), num(l.now, 1) + "%", l.plain + "%",
        l.tilt ? `${l.tilt > 0 ? "+" : ""}${l.tilt}` : "—", l.target + "%", num(l.after, 1) + "%"]))}
      <p>${p.tilted ? "The AI’s chance moved the plain mix by a fixed rule, 10 points at most. Other funds make room, and your limits can reduce it."
        : "No recent AI forecast changes anything, so this follows the plain mix."}</p>
      <h3>What it costs</h3><p>About ${cash(p.cost)} in fees and the gap between buying and selling prices.</p>
      <h3>What could go wrong</h3>
      <ul><li>In a very bad market this could lose ${cash(p.bad)}. You accepted ${cash(p.badMost)}. A real fall could be worse.</li>
        ${views.map(f => `<li>${esc(s.choices.funds[f.fund])} · the AI’s own case against: ${esc(f.reply.opposing)}</li>`).join("")}
        ${p.tilted ? "<li>The AI has not been shown to beat the plain mix.</li>" : ""}
        <li>You can approve one order and reject another. Then the result is a different mix.</li></ul>
      ${p.notes.map(n => `<div class="note">${esc(n)}</div>`).join("")}
      ${p.orders.length ? `<div><button type="button" class="primary" id="maPlanWrite">${p.orders.length === 1 ? "Write this order" : `Write these ${p.orders.length} orders`}</button></div>
        <p>This buys and sells nothing. Each order then waits for your own approval.</p>` : ""}</section>`;
  }

  function order(s, o) {
    const total = o.shares * o.limit;
    return `<section class="card stack maOrder" data-id="${o.id}"><div class="split"><div><div class="eyebrow">Order ${o.id}</div>
        <h2>${side(o.side)} ${num(o.shares, 0)} ${esc(s.choices.funds[o.fund])}</h2></div>${tag("Waiting for you", "gold")}</div>
      <div>${lines([[o.side === "buy" ? "Most you’d pay each" : "Least you’d accept each", cash(o.limit)],
        [o.side === "buy" ? "Most it can cost" : "Least it brings in, before fees", cash(total)],
        ["Expires", when(o.expires)]])}</div>
      <p>Reason · ${esc(o.reason)}</p>
      ${s.open ? "" : "<p>The market is closed. You can approve from 9:30 AM to 4 PM New York time on a trading day.</p>"}
      <div class="row"><button type="button" class="primary" data-do="approve" ${s.open ? "" : "disabled data-off"}>Approve paper order</button>
        <button type="button" data-do="reject">Reject</button></div></section>`;
  }

  // The connection to Alpaca's practice account. It is read on its own, so a problem there never hides the account.
  let practicing = false;
  async function practice(s, action = "practice", payload = {}, done = "") {
    const box = $("#maAlpaca");
    if (!box || practicing) return;
    practicing = true;
    box.querySelectorAll("button").forEach(el => { el.disabled = true; });
    let d = null, problem = "";
    try {
      d = await api(action, payload);
      problem = d.problem || "";
    } catch (err) {
      problem = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
      try { d = await api("practice"); } catch { /* The problem above says it. */ }
    }
    practicing = false;
    const now = $("#maAlpaca");  // The page may have been drawn again meanwhile.
    if (!now || !view.isConnected) return;
    now.innerHTML = d ? practiceCard(s, d, problem || done, Boolean(problem)) : `<h2>Alpaca practice account</h2><p class="red">${esc(problem)}</p>`;
    now.querySelectorAll("[data-practice]").forEach(el => {
      el.onclick = () => {
        const [what, id] = el.dataset.practice.split(":");
        const [name, sent, words] = { on: ["practiceSwitch", { on: true }, "Connected. Orders you approve from now on go to Alpaca too."],
          off: ["practiceSwitch", { on: false }, "The connection is off."], check: ["practiceCheck", {}, "Checked with Alpaca."],
          send: ["practiceSend", { id: Number(id) }, "Sent to Alpaca."], cancel: ["practiceCancel", { id: Number(id) }, "Alpaca was asked to cancel it."] }[what];
        practice(shown, name, sent, words);
      };
    });
    if (action === "practice" && d?.on && !d.paused && d.orders.some(o => ["open", "sending", "unsure"].includes(o.state))) practice(s, "practiceCheck");
  }

  function practiceCard(s, d, said, bad) {
    const act = (what, words, css = "") => `<button type="button" data-practice="${what}" class="${css}">${words}</button>`;
    const note = said ? `<p role="status" class="${bad ? "red" : ""}">${esc(said)}</p>` : "";
    const steps = `<ol class="maFlow"><li><b>You approve</b><small>One order at a time</small></li><li><b>Oracle’s record</b><small>Keeps the score</small></li><li class="${d.on ? d.paused ? "bad" : "on" : ""}"><b>Alpaca</b><small>${d.on ? d.paused ? "On hold" : "Gets the same order" : "Not connected"}</small></li></ol>`;
    if (!d.on) return `<div class="split"><h2>Alpaca practice account</h2>${tag("Off")}</div>${steps}
      <p>Connect it, and each order you approve here is also placed at Alpaca with pretend money. Nothing is sent without your approval, and the connection cannot reach a real-money account.</p>${note}
      ${d.left ? `<div class="note red">${d.left === 1 ? "One order" : d.left + " orders"} may still be open at Alpaca and could be filled. Oracle asks Alpaca to cancel before it connects again.</div>` : ""}
      <div class="row">${act("on", "Connect", "primary")}${d.left ? act("off", "Cancel what is still open") : ""}</div>`;
    const words = { buy: "Buy", sell: "Sell" }, count = n => num(Number(n), Number.isInteger(Number(n)) ? 0 : 3);
    return `<div class="split"><h2>Alpaca practice account</h2>${d.paused ? tag("On hold", "red") : tag("Connected", "glow")}</div>${steps}
      ${d.paused ? `<div class="note red">${esc(d.paused)}</div>` : ""}${note}
      ${d.unsent.map(o => `<div class="note split"><span>Alpaca does not have order ${o.id} · ${words[o.side]} ${num(o.shares, 0)} ${esc(s.choices.funds[o.fund])}</span>
        ${d.paused ? "" : `<button type="button" data-practice="send:${o.id}" ${d.open ? "" : "disabled data-off"}>Send it now</button>`}</div>`).join("")}
      <h3>What both sides hold</h3>
      <ul class="maRows">${d.holdings.map(h => { const same = Number(h.alpaca) === Number(h.expected); return `<li><span>${fund(s, h.fund)}</span>
        <span>${count(h.alpaca)} at Alpaca <small>${same ? "" : `${count(h.expected)} expected · `}${num(h.oracle, 0)} in Oracle’s record</small></span>
        ${same ? tag("As expected", "glow") : tag(d.paused ? "Different" : "Not final", d.paused ? "red" : "gold")}</li>`; }).join("")}</ul>
      <p><small>“As expected” means Alpaca holds what it held when you connected, plus what it filled for Oracle since. Shares Oracle held before then are not at Alpaca.</small></p>
      <h3>Orders sent</h3>
      ${d.orders.length ? `<ul class="maRows">${d.orders.map(o => `<li><span>${words[o.side]} ${num(o.shares, 0)} ${fund(s, o.fund)} <small>· order ${o.id}</small></span>
        <span><span class="maFill" aria-hidden="true"><i style="width:${100 * o.filled / o.shares}%"></i></span>${num(o.filled, 0)} of ${num(o.shares, 0)}${o.price ? ` <small>at ${usd(Number(o.price))}</small>` : ""}</span>
        ${tag(...practiceStates[o.state])}${o.state === "open" ? `<button type="button" data-practice="cancel:${o.id}">Cancel it</button>` : ""}
        ${o.note ? `<small class="maWide">${esc(o.note)}</small>` : ""}</li>`).join("")}</ul>` : "<p>No order sent yet.</p>"}
      <div class="row">${act("check", "Check with Alpaca")}${d.paused ? act("on", "Start the connection again") : ""}${act("off", "Disconnect")}</div>
      <p><small>Checked ${when(d.checked)} · Pretend cash at Alpaca ${cash(d.cash)}. Alpaca’s practice service ignores dividends, fees and how many shares are on offer, so Oracle’s own record keeps the score.</small></p>`;
  }

  function write(s) {
    const off = s.stopped ? "disabled" : "";
    return `<section class="card stack"><h2>Write your own order</h2>
      <form id="maWrite" class="stack"><div class="fields">
        <label>Fund<select name="fund" ${off}>${choose(listed(s).map(k => [k, s.choices.funds[k]]))}</select></label>
        <label>Order<select name="side" ${off}><option value="buy">Buy</option><option value="sell">Sell</option></select></label>
        <label>Shares<input type="number" name="shares" min="1" max="100000" step="1" value="1" required ${off}></label>
        <label>Limit price ($)<input type="number" name="limit" min="0.01" max="100000" step="0.01" required ${off}></label></div>
        <label>Why this order?<textarea name="reason" maxlength="500" required ${off}></textarea></label>
        <div><button ${off}>Write order</button></div></form>
      <p>Nothing happens until you approve it. Oracle checks the price again then, and fills nothing past your limit.</p></section>`;
  }

  function rules(s) {
    const l = s.limits;
    return `<section class="card stack"><h2>Limits right now</h2>
      ${l.blocked ? `<div class="note red" id="maBlocked">${esc(l.blocked)}</div>` : ""}<div>${lines([
      ["One buy order", "up to " + cash(l.order)], ["Always in cash", cash(l.reserve)],
      ["Possible loss in a very bad market", cash(l.stress) + " of " + cash(l.stressMost)],
      ["Lost since the last trading day you checked", `${cash(l.day)} of ${cash(Math.floor(l.dayFrom * l.dayPct / 100))}`],
      ["Lost in a week", `${cash(l.week)} of ${cash(Math.floor(l.weekFrom * l.weekPct / 100))}`]])}</div>
      <p>A loss limit turns off buying. You can always sell unless you stopped the account.</p></section>`;
  }

  function history(s) {
    return `<section class="card stack"><h2>Past orders</h2>${s.history.length ? table(["Order", "What", "Shares", "Price", "Outcome"],
      s.history.map(o => [o.id, `${side(o.side)} ${fund(s, o.fund)}`, o.filled ? `${num(o.filled, 0)} of ${num(o.shares, 0)}` : num(o.shares, 0),
        o.price ? cash(o.price) : "—", tag(...managedStates[o.state]) + (o.note ? `<br><small>${esc(o.note)}</small>` : "")]))
      : "<p>Filled, rejected, expired and unfilled orders stay here.</p>"}
      ${s.denied.length ? `<details><summary>Refused by your limits · ${s.denied.length}</summary>${lines(s.denied.map(d => [when(d.time), esc(d.reason)]))}</details>` : ""}</section>`;
  }

  function past(s) {
    return s.past.length ? `<section class="card stack"><h2>Closed accounts</h2>${table(["Dates", "Started with", "Ended with", "Result"],
      s.past.map(p => [day(p.started) + " to " + day(p.ended), cash(p.start), cash(p.end),
        `<b class="${tone(p.end - p.start)}">${cash(p.end - p.start)}</b>`]))}</section>` : "";
  }

  function render(s) {
    shown = s;
    if (!s.setup || again) {
      top.innerHTML = "";
      body.innerHTML = invented(s) + form(s) + past(s);
      connectForm(s);
      return;
    }
    top.innerHTML = `<button type="button" id="maStop" class="${s.stopped ? "" : "danger"}">${s.stopped ? "Resume account" : "Stop account"}</button>`;
    body.innerHTML = `
      ${s.stopped ? '<div class="note red" id="maStopped">The account is stopped. Only you can resume it.</div>' : ""}
      ${invented(s)}
      <div class="metrics">${metric("Pretend account", cash(s.equity), "Started with " + cash(s.setup.dollars * 100))}
        ${metric("Result", cash(s.equity - s.setup.dollars * 100), "After costs, with dividends", tone(s.equity - s.setup.dollars * 100))}
        ${metric("Cash", cash(s.cash))}${metric("In funds", cash(s.equity - s.cash))}</div>
      ${s.waiting.map(o => order(s, o)).join("")}
      ${s.real ? `<section class="card stack" id="maAlpaca"><h2>Alpaca practice account</h2><p>Reading…</p></section>` : ""}
      ${plan(s)}
      ${test(s)}
      ${forecasts(s)}
      ${compare(s)}
      <div class="columns equal">${holdings(s)}${prices(s)}</div>
      <div class="columns equal">${rules(s)}${limits(s)}</div>
      ${write(s)}
      ${history(s)}
      ${past(s)}
      <section class="card stack"><div class="row"><button type="button" id="maBackup">Back up this account</button>
        <button type="button" id="maAgain">Start over</button></div>
        <p>Saved on this computer. Oracle cannot place a real order.</p></section>`;
    connect(s);
    if (s.real) practice(s);
    draw(s);
    redraw = () => { if (view.isConnected && $("#maChart")) draw(s); };
  }

  function connectForm(s) {
    const f = $("#maForm");
    f.onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      const whole = name => Number(f.elements[name].value);
      const setup = { dollars: whole("dollars"), years: whole("years"), maxLossPct: whole("maxLossPct"),
        reservePct: whole("reservePct"), goal: f.elements.goal.value,
        funds: [...f.querySelectorAll('[name="funds"]:checked')].map(el => el.value) };
      draft = setup;  // Kept if the server refuses it.
      send("managedSetup", { setup, restart: Boolean(s.setup) }, () => "Account ready. Nothing is invested yet.");
    };
    if (s.setup) $("#maKeep").onclick = () => { again = false; draft = null; render(s); };
  }

  function connect(s) {
    $("#maStop").onclick = () => send("managedStop", { stopped: !s.stopped },
      d => (d.stopped ? "Account stopped." : "Account resumed.") + practiceWords(d));
    $("#maPlan").onclick = () => send("managedPlan", {}, () => "Plan ready. Nothing is ordered.");
    if ($("#maPlanWrite")) $("#maPlanWrite").onclick = () => send("managedPlanOrders", { plan: proposal.id },
      () => "Orders written. Each one needs your approval.");
    $("#maAsk").onclick = () => askAI(s);
    $("#maSwitch").onclick = () => {
      aiProblem = null;
      send("managedAISwitch", { on: !s.ai.on }, d => d.ai.on ? "The AI is on. It answers only when you ask." : "The AI is off.");
    };
    if ($("#maLock")) $("#maLock").onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      aiProblem = null;
      aiNew = false;
      send("managedLock", { confirm: "lock" }, () => "Test locked. It cannot be changed.");
    };
    checkAI(s);
    $("#maCheck").onclick = () => send("managedCheck", {}, d => (d.open ? "Prices checked." : "Prices checked. The market is closed.") + (d.note ? " A forecast could not be scored yet. " + d.note : ""));
    view.querySelectorAll(".maOrder").forEach(el => {
      const id = Number(el.dataset.id);
      el.querySelector('[data-do="approve"]').onclick = () => {
        say("Checking the current price…");
        send("managedApprove", { id, approved: true }, d => {
          const o = d.history.find(x => x.id === id);
          return (o.state !== "filled" ? "Not filled. " + o.note
            : o.filled < o.shares ? `Filled ${o.filled} of ${o.shares}. No more were on offer.` : "Paper order filled.") + practiceWords(d);
        });
      };
      el.querySelector('[data-do="reject"]').onclick = () => send("managedReject", { id }, () => "Order rejected.");
    });
    const f = $("#maWrite"), { fund: pick, side: way, limit } = f.elements;
    const price = () => { limit.value = (s.quotes[pick.value]?.[way.value === "buy" ? "ask" : "bid"] / 100 || 0).toFixed(2); };
    pick.onchange = way.onchange = price;
    price();
    if (typed) for (const [key, value] of Object.entries(typed)) f.elements[key].value = value;
    f.onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      typed = Object.fromEntries(new FormData(f));  // Kept if a limit refuses it.
      send("managedOrder", { fund: typed.fund, side: typed.side, shares: Number(typed.shares),
        limit: Math.round(Number(typed.limit) * 100), reason: typed.reason }, () => "Order written. It needs your approval.");
    };
    $("#maAgain").onclick = () => { again = true; render(s); say(""); };
    $("#maBackup").onclick = async () => {
      if (working) return;
      working = true;
      try {
        const file = await ask("managedBackup");
        if (view.isConnected) say("Backup saved in Oracle’s backups folder as " + file.name + ".");
      } catch (err) {
        if (view.isConnected) say(err.message, true);
      } finally {
        working = false;
      }
    };
  }

  main.querySelectorAll("[data-prices]").forEach(el => {
    el.onclick = () => { managedReal = el.dataset.prices === "real"; managed(); };
  });
  send("managedStatus");
}
