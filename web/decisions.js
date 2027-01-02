"use strict";

// The first page. It shows what waits for the owner, and how Oracle got there. Everything comes from the
// saved record. The AI's words are always shown as plain text and labeled as the AI's.
const jobSteps = {
  prices: "Load prices, dividends and splits", scores: "Score forecasts whose day has come",
  evidence: "Load Treasury yields and Fed announcements", ai: "Ask the AI about each fund",
  plan: "Make a plan by the fixed rules", orders: "Write the orders for you to decide",
};
const runStates = { done: ["Done", "glow"], retry: ["Will try again", "gold"], stopped: ["Stopped", ""],
  halfway: ["Interrupted", "gold"], running: ["Working", "gold"] };
const missedWhy = { closed: "Oracle was not running, or the weekly work never started that day.",
  failed: "It started but could not finish.", stopped: "The account was stopped." };

function decisions() {
  main.innerHTML = title("Decisions", "Pretend money · Oracle prepares, you decide");
  if (!connected) {
    main.innerHTML += `<section class="card stack"><h2>Offline preview</h2>
      <p>Start the local Python app to see decisions. No account is bundled here.</p></section>`;
    return;
  }
  const real = document.body.dataset.kalshiBalance === "yes";  // The desktop app has the real price account.
  const ask = (action, payload = {}) => api(action, real && action.startsWith("managed") ? { ...payload, prices: "real" } : payload);
  main.insertAdjacentHTML("beforeend", `<div id="decisions" class="stack">
    <div id="deBar" class="split"></div><div id="deNeeds" role="status"></div><div id="deNew"></div>
    <p id="deNotice" class="note" role="status">Opening the account…</p>
    <div id="deLive" role="status"></div><div id="deBody" class="stack"></div><div id="deBack"></div></div>`);
  const view = $("#decisions"), bar = $("#deBar"), notice = $("#deNotice"), live = $("#deLive"), body = $("#deBody"), list = $("#deNeeds");
  const minute = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
    timeZone: "America/New_York" });
  const when = seconds => minute.format(new Date(seconds * 1000)) + " New York time";
  const cash = (cents, n = 2) => usd(cents / 100, n), shares = n => `${num(n, 0)} ${n === 1 ? "share" : "shares"}`;
  const open = new Set();
  let working = false, seen = "", keys = null, model = null, typed = null, copies = null, needs = null, status = null, worth = [], timer = 0, first = true, failed = false;

  function say(text, bad = false) {
    notice.textContent = text;
    notice.classList.toggle("red", bad);
    notice.hidden = !text;
  }
  const words = err => err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;

  async function send(action, payload, done) {
    if (working) return;
    working = true;
    seen = "";  // Draw again afterwards, whatever happened.
    view.querySelectorAll("button, input, select").forEach(el => { el.disabled = !el.closest("#deNew"); });
    delete list.dataset.html;
    let text, bad = false;
    try {
      const data = await (typeof action === "function" ? action() : ask(action, payload));
      text = done(data);
      if (action === "managedSetup") typed = null;
    } catch (err) {
      [text, bad] = [words(err), true];
    }
    working = false;
    await load(true);
    if (view.isConnected) say(text, bad);
  }

  // Redraws only when something changed, so an opened decision stays as it is.
  async function load(force = false) {
    clearTimeout(timer);
    if (!view.isConnected || working) return;
    let s;
    try {
      s = await ask("managedStatus");
    } catch (err) {
      if (!view.isConnected || working) return;
      say(words(err), true);
      failed = true;
      timer = setTimeout(load, 20000);
      return withoutAccount(force);
    }
    if (real) try { copies = await ask("recordCopies"); } catch { copies = null; }  // The list names it.
    if (!view.isConnected || working) return;
    clearTimeout(timer);
    timer = setTimeout(load, s.live ? 3000 : 20000);
    const now = JSON.stringify([{ ...s, now: 0, live: 0 }, { ...copies, now: 0 }]);
    status = s;
    if (failed) say("");
    failed = false;
    showLive(s);
    lookAround(force);
    if (force || now !== seen && !body.contains(document.activeElement?.closest("form"))) {
      if (first) say("");
      first = false;
      seen = now;
      render(s);
    }
    if (force && real && (missing(s).length || await modelMoved())) look();
  }

  // The account can't be read, perhaps because its file is damaged. Everything else is still shown, and so is the way back.
  async function withoutAccount(force) {
    if (!real) return;
    lookAround(force);
    if (status) return;
    let found = null;
    try { found = await ask("recordCopies"); } catch { /* The list names it. */ }
    const now = JSON.stringify({ ...found, now: 0 });
    if (!view.isConnected || working || status || now === seen || !force && body.contains(document.activeElement?.closest("form"))) return;
    [copies, seen] = [found, now];
    body.querySelectorAll("details[data-key]").forEach(el => open[el.open ? "add" : "delete"](el.dataset.key));
    body.innerHTML = second();
    body.querySelectorAll("details[data-key]").forEach(el => { el.open = open.has(el.dataset.key); });
    connectCopies();
  }

  // The list of what needs the owner. It has its own request, so a slow part never holds up the decisions.
  async function lookAround(fresh) {
    if (!real) return;
    let found;
    try { found = await api("needs", fresh ? { fresh: true } : {}); } catch (err) { found = { failed: words(err), rows: [], unknown: [], next: null }; }
    if (!view.isConnected || working) return;
    needs = found;
    showNeeds();
    try { worth = (await api("readingWorth")).rows; } catch { worth = []; }
    if (view.isConnected) showWorth();
  }

  // The third question of the page. A fixed rule picks, and it never says what to do.
  function showWorth() {
    const box = $("#deWorth"), html = worth.length ? `<section class="card stack"><h2>Worth reading</h2>${worth.map(a => readingLine(a, a.why)).join("")}
      <p><small>At most three unopened articles from the last seven days: Federal Reserve decisions first, then companies you follow. This is not advice.</small></p></section>` : "";
    if (!box || box.dataset.html === html) return;
    box.dataset.html = html;
    box.innerHTML = html;
    readingConnect(box);
  }

  // The second question, in one line. The full list is further down.
  function did(s) {
    const r = s.job?.runs[0];
    if (!r) return "";
    return `<section class="card" id="deDid"><p><b>What Oracle did:</b> ${r.kind === "week" ? "the weekly work" : "the daily price check"} on ${date(r.day, true)}. ${{ done: "It finished.", retry: "It did not finish and will be tried again.",
      stopped: "It was stopped.", halfway: "It was interrupted.", running: "It is running now." }[r.state]} <button type="button" class="link" id="deDidMore">See every step</button></p></section>`;
  }

  function showNeeds() {
    if (!needs || !status && !failed) return;
    const left = status ? missing(status) : [], waits = status ? status.waiting.length : 0;
    // A problem that the setup steps or the update note already show is not repeated.
    const rows = needs.rows.filter(r => r.kind === "version" ? !$("#apNote") : !(r.step && (left.includes(r.step) || r.step === "setup" && left.length)));
    const unknown = needs.failed || needs.unknown.length && `Oracle could not check ${needs.unknown.join(", ")} just now. It tries again by itself.`;
    const following = needs.next ? `Next: ${needs.next.what} on ${when(needs.next.at)}.` : "Oracle has nothing planned.";
    const html = rows.length || unknown ? `<section class="card stack" id="deNeedsCard"><div class="split"><h2>Needs you</h2>${rows.length ? tag(rows.length, "gold") : ""}</div>
        ${rows.map(r => `<article class="stack" data-need="${r.kind}"><p><b>${esc(r.text)}</b>${r.cost ? " " + esc(r.cost) : ""}${r.at ? ` <small>${esc(r.when || "Last good check")}: ${when(r.at)}.</small>` : ""}</p>
          <div><button type="button" ${waits ? "" : 'class="primary"'}>${esc(r.button)}</button></div></article>`).join("")}
        ${unknown ? `<p id="deUnknown" class="gold">${esc(unknown)}</p>` : ""}</section>`
      : failed || needs.rows.length || left.length ? "" : `<p id="deAllWell"><b>${waits ? "Nothing else needs you." : "Nothing needs you."}</b> ${esc(following)}</p>`;
    if (list.dataset.html === html) return;
    list.dataset.html = html;
    list.innerHTML = html;
    list.querySelectorAll("[data-need] button").forEach((el, i) => { el.onclick = () => fix(rows[i]); });
  }

  // Each button goes straight to what helps. None approves an order, or changes a limit or a lock.
  function fix(r) {
    const show = (el, focus) => { el?.scrollIntoView({ block: "start" }); focus?.focus(); };
    const checked = () => api("field55", { mode: "weather", confirm: "weather-once" });
    const does = {
      weatherOn: () => { say("Turning the weather checks on…"); send(async () => {
        await api("field55", { mode: "enable", confirm: "enable-public-timer" });
        try { await checked(); return true; } catch { return false; }  // The timer runs its own check soon.
      }, {}, ok => "The weather checks are on. " + (ok ? "One ran just now." : "The next one runs at 10 or 40 minutes past the hour.")); },
      weatherNow: () => { say("Checking the weather…"); send(checked, {}, () => "The check ran. If it was good, it leaves the list."); },
      paperRule: () => { say("Preparing tonight’s order…"); send(() => api("paperRule", { optIn: true }), {}, d => d.rule.why ? "Skipped. " + d.rule.why : "The order is written. It waits for your answer."); },
      paperOrders: () => guard(() => navigate("paperOrders")),
      connections: () => guard(() => navigate("connections")),
      arena: () => guard(() => navigate("arena")),
      key: () => send(() => api("connectionAdd", { service: r.service }), {}, () => "A separate window is open. Finish there."),
      again: () => { say("Looking again…"); lookAround(true).then(() => say("")); },
      copyAgain: () => { say("Copying…"); send(() => api("recordCopyAgain"), {}, d => d.problem || "The copies are up to date."); },
      folder: () => { const el = $('[data-key="second"]'); if (el) el.open = true; show($("#deCopies"), $("#deSecond input")); },
      setup: () => show($("#deSetup") || $("#deBar")),
      version: () => show($("#deNew")),
      week: async () => {
        const run = status?.job.runs.find(x => x.day === r.day);
        const el = run && $(`[data-key="run-${run.id}"]`);
        if (el) el.open = true;
        show($("#deActivity"));
        try { needs = await api("needsSeen", { day: r.day }); } catch (err) { return say(words(err), true); }
        if (view.isConnected) showNeeds();
      },
    };
    does[r.do]();
  }

  // Keys and the model are only looked at while the setup is unfinished.
  async function look() {
    try { keys = await api("connections"); } catch (err) { keys = { failed: words(err), services: [] }; }
    try { model = await ask("managedAI"); } catch (err) { model = { problem: words(err) }; }
    if (!view.isConnected || working) return;
    if (keys.window) setTimeout(() => { if (view.isConnected) look(); }, 1500);
    if (!body.contains(document.activeElement?.closest("form"))) {
      seen = "";
      load();
    }
  }

  // A changed or missing model would quietly leave every week to the plain mix, so check it on a finished setup too.
  async function modelMoved() {
    try { model = await ask("managedAI"); } catch { return false; }
    return view.isConnected && !working && Boolean(model.problem || model.changed);
  }

  const keyState = name => keys?.services.find(k => k.service === name);
  function missing(s) {
    const found = [], [test] = s.weekly.tests;
    if (keyState("alpaca")?.state !== "saved" && (keys || !s.marked)) found.push("alpaca");
    if (keyState("eodhd")?.state !== "saved" && (keys || !s.forecasts.rows.length)) found.push("eodhd");
    if (!s.setup) found.push("amount");
    if (model?.problem) found.push("model");
    if (!test || s.weekly.changed || model?.changed) found.push("test");
    if (!s.job.on) found.push("job");
    // Once everything is on, a missing key shows up in the list of runs instead.
    return s.setup && test && !s.weekly.changed && !model?.changed && !model?.problem && s.job.on && !keys ? [] : found;
  }

  function setup(s) {
    const left = missing(s);
    if (!left.length) return "";
    const v = typed || { dollars: 10000, goal: "balance", years: 10, maxLossPct: 30, reservePct: 5, funds: Object.keys(s.choices.funds) };
    const off = why => why ? `disabled data-off title="${esc(why)}"` : "", t = s.weekly.terms;
    const key = (name, about) => {
      const k = keyState(name);
      return `<p>${about}</p>${k?.state === "attention" ? `<p class="red">${esc(k.message)}</p>` : ""}
        ${keys?.window ? "<p>A separate window is open. Finish there.</p>" : ""}
        <div class="row"><button type="button" class="primary" data-add="${name}" ${off(!keys && "Checking" || keys?.window && "Finish the open window first")}>Add key</button>
        <a href="${stockKeys[name].site}" target="_blank" rel="noopener noreferrer">${stockKeys[name].open}</a></div>`;
    };
    const parts = {
      alpaca: ["Add the Alpaca paper key", key("alpaca", "Oracle uses it to read prices, and for practice orders if you connect that later. The key goes into a separate window, never on this page.")],
      eodhd: ["Add the EODHD key", key("eodhd", "The AI reads and is scored on these prices. The free plan is enough.")],
      amount: ["Choose a pretend amount and your limits", `<form id="deForm" class="stack"><div class="fields">
          ${input("Pretend amount ($)", "dollars", v.dollars, 1000, 1000000)}
          <label>Goal<select name="goal">${choose(Object.entries(s.choices.goals), v.goal)}</select></label>
          ${input("Years until you need it", "years", v.years, 1, 40)}
          ${input("Largest loss you could accept (%)", "maxLossPct", v.maxLossPct, 5, 60)}
          ${input("Always keep in cash (%)", "reservePct", v.reservePct, 1, 90)}</div>
        <p>Funds · ${Object.entries(s.choices.funds).map(([k, name]) => `${esc(name)} (${esc(s.names[k])})`).join(" · ")}</p>
        <p>The values here are a start, not advice. $10,000 is a round pretend amount, 10 years and a 30% loss are middle choices, and 5% in cash leaves room for small price moves. Change what does not fit you.</p>
        <p>Use an invented number, not your real balance. These stay fixed while the account runs. The loss limit guides the plan, but cannot promise that losses stop there.</p>
        <div><button class="primary">Create the account</button></div></form>`],
      model: ["Get the AI ready", `<p>${esc(model?.problem || "")}</p><div><button type="button" id="deModel">Check again</button></div>`],
      test: [s.weekly.tests.length ? "Lock a new test for the AI" : "Lock the AI’s test", `<p>This fixes what counts as success before the first forecast, so nobody can move the goal later. It needs ${t.periods} separate periods of ${t.horizon} trading days, about five years at best.
          To pass, the AI must beat both the usual rate and the plain mix after costs.</p>
          ${s.weekly.tests.length ? "<p>The AI or its rules changed, so the old test no longer fits. A new one starts from zero and is stricter.</p>" : ""}
          <form id="deLock" class="stack"><label class="labCheck"><input type="checkbox" required ${off(!s.setup && "Create the account first")}> I understand that this test cannot be changed afterwards.</label>
          <div><button class="primary" ${off(!s.setup && "Create the account first")}>Lock the test</button></div></form>`],
      job: ["Turn on the weekly work", `<p>From 10:00 AM New York time on the first trading day of each week, Oracle loads prices and evidence, asks the AI, makes a plan and writes orders. This also turns on the AI. It never approves anything.</p>
          <div><button type="button" class="primary" data-job="on" ${off(!s.setup && "Create the account first")}>Turn on weekly work</button></div>`],
    };
    return `<section class="card stack" id="deSetup"><div class="split"><h2>Finish the setup</h2>${tag(`${left.length} left`, "gold")}</div>
      <p>You do this once. Oracle remembers what is done, so you can stop and come back.</p>
      ${keys?.failed ? `<p class="red">${esc(keys.failed)}</p>` : ""}
      <ol class="deSteps">${left.map((k, i) => `<li class="stack" data-step="${k}"><h3>${i + 1}. ${parts[k][0]}</h3>${parts[k][1]}</li>`).join("")}</ol></section>`;
  }

  function showLive(s) {
    if (!s.live) {
      live.innerHTML = "";
      return;
    }
    const names = Object.keys(jobSteps), at = names.indexOf(s.live.step), d = s.live.detail;
    live.innerHTML = `<section class="card stack"><h2>Oracle is working</h2><ol class="deLive">${names.map((k, i) =>
      `<li ${i === at ? 'aria-current="step"' : ""} class="${i < at ? "green" : i > at ? "grey" : ""}">${jobSteps[k]}${i === at && d
        ? ` · ${d === "wait" ? "waiting for the weather study’s check to pass" : esc(s.choices.funds[d] || "")}` : ""}</li>`).join("")}</ol></section>`;
  }

  // Which part of the plan asked for this order: the plain mix, the AI, or both.
  function source(p, line) {
    const ai = line.target !== line.plain, mix = Math.abs(line.now - line.plain) >= p.small;
    return !ai ? "Plain mix" : mix ? "Plain mix and AI" : "AI";
  }

  function based(s, o) {
    const p = s.plans[o.plan?.saved], line = p?.lines.find(l => l.fund === o.fund);
    return { p, line, f: line && s.forecasts.rows.find(f => f.id === line.forecast), saved: p?.orders.find(x => x.fund === o.fund) };
  }

  function card(s, o) {
    const { p, line, f } = based(s, o), buying = o.side === "buy", q = s.quotes[o.fund];
    const total = o.shares * (q ? q[buying ? "ask" : "bid"] : o.limit), name = esc(s.choices.funds[o.fund]);
    const moved = line && line.target !== line.plain + line.tilt;
    const own = line?.tilt ? ` The AI sees a ${line.tilt > 0 ? "better" : "worse"} chance than usual${moved ? ", but room for the other funds or your limits also changed the target" : ""}.`
      : moved ? " The AI’s view on another fund, or your limits, moved the target." : "";
    const against = line?.tilt && f?.reply?.opposing ? `<b>The AI’s case against its own answer</b> · ${esc(f.reply.opposing)}`
      : `<b>The case against</b> · ${buying ? `Cash cannot fall, but this fund can. Oracle assumes up to ${s.falls[o.fund]}% in a very bad market.`
        : "If the fund rises after you sell, you miss that gain."}`;
    return `<section class="card stack deCard" data-id="${o.id}"><div class="split"><h2>${buying ? "Buy" : "Sell"} ${shares(o.shares)} of ${esc(s.names[o.fund])} for about ${cash(total, 0)}</h2>
        ${tag(line ? source(p, line) : "Your own order", "blue")}</div>
      <p><b>Why</b> · ${line ? `${name}: ${num(line.now, 1)}% of the account now, and the target is ${line.target}%. The plain mix alone would aim for ${line.plain}%.${own}` : esc(o.reason)}</p>
      <p>${against}</p>
      ${o.plan?.after ? `<p>The price moved past order ${o.plan.after}, so this card replaces it.</p>` : ""}
      <div>${lines([["Share of the account", num(total * 100 / s.equity, 1) + "%"],
        [buying ? "Pays at most" : "Accepts at least", `${cash(o.limit)} a share · ${cash(o.limit * o.shares)} in all`],
        ["In a very bad market", `${buying ? "This could lose about" : "Selling avoids a loss of about"} ${cash(total * s.falls[o.fund] / 100, 0)}`],
        ["Expires", when(o.expires)]])}</div>
      ${s.open ? "" : "<p>The market is closed. You can approve from 9:30 AM to 4 PM New York time on a trading day.</p>"}
      <div class="row"><button type="button" class="primary" data-do="approve" ${s.open ? "" : "disabled data-off"}>Approve</button>
        <button type="button" data-do="reject">Reject</button></div>
      ${how(s, o)}</section>`;
  }

  // Every step behind one decision. A step without a saved record says so.
  function how(s, o) {
    const { p, line, f, saved } = based(s, o), none = "<p>This step was not saved.</p>", rule = tag("Fixed rule"), ai = tag("AI", "blue");
    const run = p && s.job?.runs.find(r => r.id === p.run), why = run?.steps.find(x => x[0] === "ai" && x[1] !== "done") || run?.steps.find(x => x[0] === "evidence" && x[1] === "failed");
    const noAI = `<p>No AI answer shaped this plan.${why ? " " + esc(why[2]) : ""}</p>`, has = f && f.probability !== null;
    const caps = saved?.caps, limitNames = { order: "One order may use a quarter of the account", cash: "Cash on hand after your reserve", loss: "Your largest acceptable loss" };
    const cut = caps && Object.keys(limitNames).filter(k => caps[k] < caps.wanted);
    const [test] = s.weekly?.tests || [], { right, wrong } = s.forecasts.record;
    const exchange = f && s.exchanges?.[f.id];
    const exact = f ? `<details><summary>Exact AI question and returned reply</summary>${exchange
      ? `<p>Saved when the forecast was made. The request contains evidence only. The reply is the model's returned answer, not its private reasoning.</p>
        <h4>Request to the local model</h4><pre style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(JSON.stringify(exchange.request, null, 2))}</pre>
        <h4>Returned reply</h4><pre style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(exchange.raw)}</pre>`
      : "<p>The exact question and returned reply were not saved for this older forecast.</p>"}</details>` : "";
    const steps = [
      ["Prices used", rule, p ? table(["Fund", "Sell at", "Buy at", "Time"], Object.entries(p.quotes).map(([k, q]) =>
        [esc(s.names[k]), cash(q.bid), cash(q.ask), when(q.time)])) + `<p>${esc(s.source)}</p>` : none],
      ["Evidence the AI was given", rule, f ? lines(f.evidence.map(e => [`${date(e.date)} · ${esc(e.source)}${f.reply?.sources.includes(e.id) ? " · <b>used</b>" : ""}`, esc(e.text)])) : p ? noAI : none],
      ["The AI’s answer", ai, f ? `<p>${has ? `<b>${f.probability}% chance</b> of a gain by ${date(f.due, true)}. The usual rate is ${f.usual}%.`
          : `<b>No view.</b> ${esc(f.note)}${f.reply?.said ? ` It said ${f.reply.said}%, and the usual rate is ${f.usual}%.` : ""}`}</p>
        ${f.reply?.reason ? `<p><b>Its reason</b> · ${esc(f.reply.reason)}</p>` : ""}${f.reply?.opposing ? `<p><b>Its case against itself</b> · ${esc(f.reply.opposing)}</p>` : ""}
        <p><small>${esc(f.by.model)} · ${esc(f.by.digest.slice(0, 8))}</small></p>${exact}` : p ? noAI : none],
      ["The rule", rule, line ? `${lines([["Plain mix", line.plain + "%"], ["Points from the AI", `${line.tilt > 0 ? "+" : ""}${line.tilt}`], ["Target", line.target + "%"]])}
        <p>Each point above or below the usual rate moves the target by half a point, 10 at most.${line.target !== line.plain + line.tilt ? " Making room for the other funds, or your limits, changed the rest." : ""}</p>` : none],
      ["The limits", rule, !caps ? none : o.side === "sell" ? "<p>Sales lower risk, so no limit cut this order.</p>" : `<p>To reach the target takes ${shares(caps.wanted)}. The limits allowed:</p>
        ${lines(Object.entries(limitNames).map(([k, name]) => [name, `${num(Math.max(0, caps[k]), 0)}${cut.includes(k) ? " · cut this order" : ""}`]))}
        ${cut.length ? "" : "<p>None of them cut it.</p>"}`],
      ["The order", rule, lines([["Written", when(o.written)], ["Order", `${o.side === "buy" ? "Buy" : "Sell"} ${shares(o.shares)}, limit ${cash(o.limit)}`],
        ...(o.plan?.after ? [["Replaces", `Order ${o.plan.after}, because the price moved`]] : [])]) + `<p>${esc(o.reason)}</p>`],
      ["The record so far", rule, `<p><b>${test?.state === "passed" ? "The AI passed its locked test." : "Not shown to beat the plain mix."}</b></p>
        ${lines([["Forecasts scored", `${right + wrong ? `${right} right · ${wrong} wrong` : "None yet"}`],
          ...(test ? [["Locked test", `${test.done} of ${test.periods} periods`]] : [])])}`],
    ];
    return `<details class="deHow" data-key="how-${o.id}"><summary>See how Oracle got here</summary><ol class="deSteps">${steps.map(([name, by, text], i) =>
      `<li class="stack"><div class="split"><h3>${i + 1}. ${name}</h3>${by}</div>${text}</li>`).join("")}</ol></details>`;
  }

  const next = s => `Oracle looks again on ${date(s.job.next, true)} at 10:00 AM New York time, 9:00 AM Central.`;
  function nothing(s) {
    if (!s.setup) return "";
    const last = s.job?.runs.find(r => r.kind === "week"), p = last && s.plans[last.plan];
    const why = s.stopped ? "The account is stopped. Only you can resume it." : !s.job ? "Weekly work needs the Linux desktop app and real prices. You can practice with invented prices under Managed account."
      : !s.job.on ? "The weekly work is off." : last?.state === "retry" ? "Something could not be loaded, so Oracle tries again in half an hour."
      : p && !p.orders.length ? p.notes.length ? p.notes.join(" ") : `Every fund is within ${p.small} points of its target.`
      : last ? "You have dealt with this week’s orders." : "The first week has not run yet.";
    return `<section class="card" id="deNothing"><p><b>Nothing to decide.</b> ${esc(why)} ${s.job?.on && !s.stopped && last?.state !== "retry" ? next(s) : ""}</p></section>`;
  }

  function compare(s) {
    const c = s.compare, start = s.setup.dollars * 100;
    return `<section class="card stack" id="deCompare"><div class="split"><h2>Your account</h2>${real ? tag("Real prices, pretend money") : tag("Invented prices", "gold")}</div>
      ${table(["", "Worth now", "Result", "Largest drop"], Object.keys(yardsticks).filter(k => c.rows[k]).map(k => [esc(yardsticks[k]), cash(c.rows[k].end),
        `<b class="${tone(c.rows[k].end - start)}">${cash(c.rows[k].end - start)}</b>`, num(c.rows[k].drop, 1) + "%"]))}
      <p>All start with ${cash(start, 0)} at the same prices.${c.span < 365 ? " Under a year says very little." : ""} ${s.marked ? `Prices from ${when(s.marked)}.` : ""}</p></section>`;
  }

  function past(s) {
    const rows = s.history.slice(0, 40).map(o => `<article class="stack"><div class="split">
      <p>${o.side === "buy" ? "Buy" : "Sell"} ${shares(o.shares)} of ${esc(s.names[o.fund])} · ${when(o.written)}</p>${tag(...managedStates[o.state])}</div>
      ${o.note ? `<p><small>${esc(o.note)}</small></p>` : o.filled ? `<p><small>${shares(o.filled)} at ${cash(o.price)}</small></p>` : ""}${how(s, o)}</article>`);
    return rows.length ? `<section class="card stack" id="dePast"><h2>Past decisions</h2>${rows.slice(0, 5).join("")}
      ${rows.length > 5 ? `<details data-key="past"><summary>Earlier · ${rows.length - 5}</summary><div class="stack">${rows.slice(5).join("")}</div></details>` : ""}</section>` : "";
  }

  // Where the second copies of all records are, and which one is furthest behind.
  function second() {
    if (!copies) return "";
    const d = copies, last = d.behind || d.records.reduce((a, r) => r.at < a.at ? r : a, d.records[0]);
    const line = !d.folder ? "Not set up. If this computer’s disk fails, every record is lost."
      : d.problem ? d.problem : d.behind ? "" : "Nothing was saved since the last copies.";
    const age = d.folder ? last.at === null ? `The ${last.name} has no copy there yet.` : `${d.behind ? "Furthest behind" : "The oldest"}: the ${last.name}, copied ${when(last.at)}.` : "";
    return `<section class="card stack" id="deCopies"><h2>Copies of your records</h2>
      <p class="${d.problem ? "red" : ""}">${esc(line)} ${esc(age)}</p>
      <details data-key="second"><summary>Second copy · ${d.folder ? esc(d.folder) : "not set up"}</summary>
        <p>Choose a folder on another drive or a connected share, once. Oracle copies every record there: ${esc(d.records.map(r => r.name).join(", "))}. It looks every half hour and copies what changed, at most every six hours.</p>
        <p>The copies are not encrypted, and the main ledger may hold notes you wrote. Anyone who can open that folder can read them. They never hold a key.</p>
        <form id="deSecond" class="row"><label>Folder <input name="folder" maxlength="1000" required autocomplete="off" spellcheck="false" placeholder="/media/you/drive/oracle" value="${esc(d.folder || "")}"></label>
          <button type="submit">Save and copy now</button>${d.folder ? '<button type="button" id="deSecondOff">Stop second copies</button>' : ""}</form>
        <h3>After a lost or damaged disk</h3>
        <p>Oracle can bring all records back from such a folder. A window asks for the folder first. Nothing here is deleted.</p>
        <div><button type="button" id="deRestore">Bring records back…</button></div></details></section>`;
  }

  function activity(s) {
    if (!s.job || !s.job.on && !s.job.runs.length && !s.job.missed.length) return "";
    const said = r => r.steps.map(([step, result, text]) => {
      const p = s.plans[r.plan], more = step === "scores" && result === "done" ? text === "0" ? "none due" : `${text} scored`
        : step === "orders" && result === "done" ? text === "0" ? p?.notes.join(" ") || `none needed, every fund is within ${p?.small ?? 2} points of its target` : `${text} written` : text;
      return [jobSteps[step], `${{ done: "Done", failed: "Failed", skipped: "Skipped" }[result]}${more ? " · " + esc(more) : ""}`];
    });
    const rows = [...s.job.runs.map(r => [r.day + r.id.toString().padStart(9, "0"), `<details data-key="run-${r.id}"><summary>${date(r.day, true)} · ${r.kind === "week" ? "Weekly work" : "Daily price check"} · ${runStates[r.state][0]}</summary>
        <p><small>Started ${when(r.started)}${r.ended ? `, ended ${when(r.ended)}` : ""}</small></p>${r.steps.length ? lines(said(r)) : "<p>No steps were saved, because Oracle closed before the end.</p>"}</details>`]),
      ...s.job.missed.map(m => [m.day + "~", `<p><b>${date(m.day, true)} · Missed week</b> · ${missedWhy[m.why]} It is never filled in.</p>`])]
      .sort((a, b) => a[0] < b[0] ? 1 : -1).map(r => r[1]);
    return `<section class="card stack" id="deActivity"><h2>What Oracle did</h2>
      <p>${s.job.copied ? `Last automatic copy of this record: ${when(s.job.copied)}.` : "No automatic copy of this record yet."}</p>
      ${rows.slice(0, 6).join("")}
      ${rows.length > 6 ? `<details data-key="older"><summary>Earlier · ${rows.length - 6}</summary>${rows.slice(6).join("")}</details>` : ""}</section>`;
  }

  function render(s) {
    body.querySelectorAll("details[data-key]").forEach(el => open[el.open ? "add" : "delete"](el.dataset.key));
    bar.innerHTML = s.setup ? `<div class="row">${s.stopped ? tag("Stopped", "red") : s.job ? tag(s.job.on ? "Weekly work on" : "Weekly work off", s.job.on ? "glow" : "") : ""}
        ${s.job?.on ? '<button type="button" data-job="off">Turn off</button>' : ""}</div>
      <button type="button" id="deStop" class="${s.stopped ? "" : "danger"}">${s.stopped ? "Resume account" : "Stop"}</button>` : "";
    body.innerHTML = `${real ? setup(s) : ""}
      ${!real && !s.setup ? '<section class="card stack"><h2>No account yet</h2><p>Practice with invented prices under Managed account. Real prices and weekly work need the Linux desktop app.</p></section>' : ""}
      ${s.waiting.length ? [...s.waiting].reverse().map(o => card(s, o)).join("") : nothing(s)}
      ${did(s)}<div id="deWorth"></div>
      ${s.setup ? compare(s) + past(s) + activity(s) : ""}
      ${second()}
      <details class="card stack" data-key="self"><summary>Do it yourself</summary>
        <p>Check prices, ask the AI, make a plan, write your own order, back up or start over.</p>
        <div><button type="button" id="deManual">Open Managed account</button></div></details>`;
    body.querySelectorAll("details[data-key]").forEach(el => { el.open = open.has(el.dataset.key); });
    connect(s);
    showWorth();
    if ($("#deDidMore")) $("#deDidMore").onclick = () => {
      const el = $(`[data-key="run-${s.job.runs[0].id}"]`);
      if (el) el.open = true;
      $("#deActivity").scrollIntoView({ block: "start" });
    };
  }

  function connectCopies() {
    if ($("#deSecond")) $("#deSecond").onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      send("recordCopyFolder", { folder: e.target.elements.folder.value }, () => "Second copies saved and checked. Oracle now keeps that folder up to date.");
    };
    if ($("#deRestore")) $("#deRestore").onclick = () => send("recordRestore", {}, () => "A separate window is open. Choose the folder there.");
    if ($("#deSecondOff")) $("#deSecondOff").onclick = () => send("recordCopyFolder", { folder: "" }, () => "Second copies are off. Copies already there were left alone.");
  }

  function connect(s) {
    $("#deManual").onclick = () => {
      managedReal = real;
      guard(() => navigate("managed"));
    };
    if ($("#deStop")) $("#deStop").onclick = () => send("managedStop", { stopped: !s.stopped }, d => d.stopped ? "Account stopped. Waiting orders were cancelled." : "Account resumed.");
    view.querySelectorAll("[data-job]").forEach(el => {
      const on = el.dataset.job === "on";
      el.onclick = () => send("managedJob", { on }, () => on ? "Weekly work is on. It only prepares. You decide." : "Weekly work is off. The AI stays on, but answers only when you ask.");
    });
    body.querySelectorAll("[data-add]").forEach(el => {
      el.onclick = async () => {
        el.disabled = true;
        try { keys = await api("connectionAdd", { service: el.dataset.add }); } catch (err) { say(words(err), true); }
        look();
      };
    });
    if ($("#deModel")) $("#deModel").onclick = look;
    const form = $("#deForm"), lock = $("#deLock");
    if (form) form.onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      typed = { funds: Object.keys(s.choices.funds), goal: form.elements.goal.value };
      for (const k of ["dollars", "years", "maxLossPct", "reservePct"]) typed[k] = Number(form.elements[k].value);
      send("managedSetup", { setup: typed, restart: false }, () => "Account ready. Nothing is invested yet.");
    };
    if (lock) lock.onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      send("managedLock", { confirm: "lock" }, () => "Test locked. It cannot be changed.");
    };
    connectCopies();
    body.querySelectorAll(".deCard").forEach(el => {
      const id = Number(el.dataset.id);
      el.querySelector('[data-do="approve"]').onclick = () => {
        say("Checking the current price…");
        send("managedApprove", { id, approved: true }, d => {
          const o = d.history.find(x => x.id === id);
          return (d.waiting.some(x => x.plan?.after === id) ? "The price moved, so nothing was traded. A fresh card shows the new price."
            : o.state !== "filled" ? "Nothing was traded. " + o.note : o.filled < o.shares ? `Traded ${o.filled} of ${o.shares}. No more were on offer.` : "Done. The pretend order was filled.") + practiceWords(d);
        });
      };
      el.querySelector('[data-do="reject"]').onclick = () => send("managedReject", { id }, () => "Rejected. Nothing was traded.");
    });
  }

  load(true);
  lookBack($("#deBack"));
  new MutationObserver(showNeeds).observe($("#deNew"), { childList: true });
  versionNote($("#deNew"));
}
