"use strict";

// Paper orders on real contracts. The server fetches prices itself and never takes them from this page.
let paperPick = null;
const paperStates = {
  settled: ["Settled", "glow"], rejected: ["Rejected", ""], expired: ["Expired", ""],
  missed: ["Not filled", "gold"], stopped: ["Cancelled", ""],
};
const paperProof = {
  collecting: ["Collecting results", "gold"], unproven: ["Not proven", ""],
  failed: ["Failed", "red"], passed: ["Passed on paper", "glow"],
};

function paperOrders() {
  main.innerHTML = title("Kalshi paper orders", "Real prices · Pretend money · You approve every order",
    '<span id="kpTop" class="row"></span>');
  if (!connected) {
    main.innerHTML += `<section class="card stack"><h2>Offline preview</h2>
      <p>Start the local Python app to write and approve paper orders. No orders or prices are bundled here.</p></section>`;
    return;
  }
  main.insertAdjacentHTML("beforeend", `<div id="kalshiPaper" class="stack">
    <p id="kpNotice" class="note" role="status">Checking paper orders…</p>
    <div id="kpBody" class="stack"></div></div>`);
  const view = $("#kalshiPaper"), notice = $("#kpNotice"), body = $("#kpBody"), top = $("#kpTop");
  const clock = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", hour: "numeric",
    minute: "2-digit", timeZone: "America/Chicago", timeZoneName: "short" });
  const when = value => clock.format(new Date(typeof value === "number" ? value * 1000 : value));
  const cash = micros => usd(micros / 1e6);
  // Round a cost up, so the page never shows less than the order can cost.
  const most = micros => usd(Math.ceil(micros / 1e4) / 100);
  const cents = units => units == null ? "—" : (units / 100).toFixed(2).replace(/\.?0+$/, "") + "¢";
  const side = value => value === "yes" ? "Yes" : "No";
  const name = m => esc(m.label || m.title || m.ticker);
  // A forecast gives the chance of Yes. Show the chance that this order pays.
  const percent = units => (units / 100).toFixed(2).replace(/\.?0+$/, "") + "%";
  const pays = t => percent(t.side === "yes" ? t.forecast.chance : 10000 - t.forecast.chance);
  const beside = t => (t.forecast ? "Forecast " + pays(t) : "No forecast linked")
    + (t.filled ? " · Paid " + cents(Math.round((t.paid - t.fees) / t.filled / 100)) : "");
  let busyHere = false, evening = null;

  function say(text, bad = false) {
    notice.textContent = text;
    notice.classList.toggle("red", bad);
    notice.hidden = !text;
  }

  async function send(action, payload = {}, done = () => "") {
    if (busyHere) return null;
    busyHere = true;
    view.querySelectorAll("button, input, select, textarea").forEach(el => { el.disabled = true; });
    try {
      const data = await api(action, payload);
      if (!view.isConnected) return null;
      busyHere = false;
      render(data);
      say(done(data));
      return data;
    } catch (err) {
      busyHere = false;
      if (!view.isConnected) return null;
      const message = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
      if (action === "paperStatus") {
        body.innerHTML = "";
        top.innerHTML = "";
      } else {
        // The order may have been saved before the reply was lost, so show the ledger as it is.
        await send("paperStatus");
      }
      if (view.isConnected) say(message, true);
      return null;
    }
  }

  function form(s) {
    if (!paperPick) return `<section class="card stack"><h2>New paper order</h2>
      <p>Open Kalshi markets, load a series and pick a contract. Then choose <b>Write paper order</b>.</p>
      <div>${button("go:kalshi", "Choose a contract", "primary")}</div></section>`;
    const m = paperPick.market, noAsk = m.bid == null ? null : 10000 - m.bid;
    const off = s.blocked ? "disabled" : "";
    return `<section class="card stack"><div><div class="eyebrow">${esc(m.ticker)}</div><h2>${esc(m.title || m.ticker)}</h2>
        ${m.label ? `<p>${esc(m.label)}</p>` : ""}</div>
      <p>Prices when you opened it · Yes ${cents(m.ask)} · No ${cents(noAsk)}. Oracle checks again when you approve.</p>
      <form id="kpForm" class="stack">
        <div class="fields">
          <label>Buy<select name="side" ${off}><option value="yes">Yes</option><option value="no">No</option></select></label>
          <label>Contracts<input type="number" name="count" min="1" max="10000" step="1" value="1" required ${off}></label>
          <label>Most you’d pay each (¢)<input type="number" name="limit" min="0.01" max="99.99" step="0.01" required ${off}></label>
          <label>Your chance it pays (%)<input type="number" name="chance" min="0" max="100" step="0.01" placeholder="Optional" ${off}></label>
        </div>
        <label>Forecast behind it<select name="forecast" ${off}><option value="">None</option></select></label>
        <p id="kpLinks" class="small"></p>
        <label>Why this order?<textarea name="reason" maxlength="500" required ${off}></textarea></label>
        <label>Strategy<input name="strategy" maxlength="60" value="My own idea" list="kpStrategies" required ${off}></label>
        <datalist id="kpStrategies">${s.scoreboard.map(x => `<option value="${esc(x.strategy)}"></option>`).join("")}</datalist>
        <div class="row"><button class="primary" ${off}>Write order</button>${button("go:kalshi", "Choose another contract")}</div>
      </form>
      <p>Nothing is bought yet. The order waits for your approval for up to 24 hours, or until the contract closes.</p></section>`;
  }

  function ticket(t) {
    return `<section class="card stack kpTicket" data-id="${t.id}">
      <div class="split"><div><div class="eyebrow">Order ${t.id} · ${esc(t.market.ticker)}</div>
        <h2>Buy ${t.count} ${side(t.side)} · ${name(t.market)}</h2></div>${tag("Waiting for you", "gold")}</div>
      <p>${esc(t.market.title)}</p>
      <div>${lines([["Most you’d pay each", cents(t.limit)], ["Most it can cost, with fees", most(t.maxCost)],
        ["Pays if right", usd(t.count)], ["Your chance it pays", t.chance == null ? "Not given" : num(t.chance / 100, 2) + "%"],
        ["Forecast chance it pays", t.forecast ? `${pays(t)}<br><small>${esc(t.forecast.about)} · locked ${when(t.forecast.locked)}</small>` : "No forecast linked"],
        ["Strategy", esc(t.strategy)], ["Expires", when(t.expires)]])}</div>
      <p>Reason · ${esc(t.reason)}</p>
      <details><summary>Contract rules</summary><p>${esc(t.market.primary)}</p>
        ${t.market.secondary ? `<p>${esc(t.market.secondary)}</p>` : ""}</details>
      <div class="row"><button type="button" class="primary" data-do="approve">Approve paper order</button>
        <button type="button" data-do="reject">Reject</button></div>
    </section>`;
  }

  function rule(s) {
    const r = s.rule;
    const text = {
      early: "The afternoon forecast locks between 2 and 6 PM New York time. Come back then.",
      open: "Oracle can apply the rule now. It writes one order for you to approve, or records why it skipped the day.",
      late: "It is past 8 PM in New York. Record the day as skipped.",
      done: r.why ? "Skipped · " + esc(r.why) : "Order written. Its result appears below.",
    }[r.state];
    return `<section class="card stack" id="kpRule"><div class="split"><h2>New York high for ${esc(r.day)}</h2>
        ${tag(r.locked ? "Rules locked" : "Practice", r.locked ? "glow" : "")}</div>
      <p>${text}</p>
      ${r.locked ? "" : `<p>Orders count toward the paper test only after you lock the rules for ${esc(r.strategy)}.</p>`}
      ${r.state === "open" || r.state === "late" ? `<div><button type="button" id="kpApply" class="primary">${r.state === "late" ? "Record skipped day" : "Apply the rule"}</button></div>` : ""}
      <div id="kpEvening" class="stack"></div>
      ${s.skips.length ? `<details><summary>Skipped days · ${r.skipped}</summary>
        ${lines(s.skips.map(x => [esc(x.event), esc(x.why)]))}</details>` : ""}</section>`;
  }

  // The switch exists only in the desktop app, and only after the owner locked the rules.
  async function eveningSwitch(change) {
    if (document.body.dataset.kalshiBalance !== "yes") return;
    try {
      evening = change === undefined ? evening || await api("evening") : await api("eveningSwitch", { on: change });
      if (change !== undefined) say(change ? "Oracle prepares the order each evening. You still approve or reject it." : "The evening switch is off. Use the button each evening.");
    } catch (err) {
      return say(err.message, true);
    }
    const box = $("#kpEvening");
    if (!box) return;
    if (!evening.locked) { evening = null; return; }
    box.innerHTML = `<p>${evening.on ? "Oracle applies the rule by itself once each evening while it is running. If that fails, it does not try again, and the first page shows the button."
      : "Oracle can apply the rule by itself once each evening, after the afternoon forecast locks. It reads Kalshi’s prices once and writes the order or the skip. You still approve or reject every order."}</p>
      <div><button type="button" id="kpEveningSwitch">${evening.on ? "Turn off evening orders" : "Turn on evening orders"}</button></div>`;
    $("#kpEveningSwitch").onclick = () => eveningSwitch(!evening.on);
  }

  function proof(x) {
    const t = x.test, p = t.proof;
    const mark = ok => ok ? "Met" : "Not met";
    return `<details class="kpProof"><summary>${esc(x.strategy)} · ${t.events} of ${p.events} events</summary>
      <div>${lines([
        [`Settled results on ${p.events} different events`, t.checks.events ? "Met" : t.events + " so far"],
        ["Average result per event, after fees", t.mean == null ? "Needs 2 events" : cash(t.mean)],
        ["Likely range of that average", t.low == null ? "—" : cash(t.low) + " to " + cash(t.high)],
        ["Low end of the range is above zero", t.low == null ? "—" : mark(t.checks.profit)],
        [`Largest drop, up to ${cash(t.dropLimit)}`, cash(t.drop) + " · " + mark(t.checks.drop)]])}</div>
      <p>The range uses ${p.confidencePct}% certainty${t.tries > 1 ? `, made stricter because rules have been locked ${t.tries} times` : ""}. Counts only orders written after ${when(t.locked)}.</p>
      <p>Locked rules · ${esc(t.rules)}</p>
      ${t.state === "passed" ? "<p>Passing does not turn on real orders. That needs your separate decision.</p>" : ""}</details>`;
  }

  function board(s) {
    const extra = c => [["filled", "open"], ["waiting", "waiting"], ["missed", "not filled"], ["rejected", "rejected"],
      ["expired", "expired"], ["stopped", "cancelled"]].filter(([k]) => c[k]).map(([k, word]) => c[k] + " " + word).join(" · ");
    const average = micros => micros == null ? "—" : cents(Math.round(micros / 100));
    return `<section class="card stack" id="kpBoard"><h2>Scoreboard by strategy</h2>
      ${s.scoreboard.length ? table(["Strategy", "Settled", "Won", "Average price paid", "Average paid out", "Fees", "Result after fees", "Paper test"],
        s.scoreboard.map(x => [esc(x.strategy) + (extra(x.counts) ? "<br><small>" + extra(x.counts) + "</small>" : ""),
          x.counts.settled, x.won, average(x.implied), average(x.actual), cash(x.fees),
          `<b class="${x.counts.settled ? tone(x.net) : ""}">${cash(x.net)}</b>`,
          x.test ? tag(...paperProof[x.test.state]) : tag("Practice")]))
        : "<p>Each strategy appears here after its first order.</p>"}
      <p>The average price paid is the chance the market gave you, before fees. A strategy earns money only when the average paid out is higher by more than the fees.</p>
      ${s.scoreboard.filter(x => x.test).map(proof).join("")}
      <details id="kpLock"><summary>Lock a strategy’s rules</summary>
        <form id="kpRules" class="stack">
          <p>Write exactly when it buys, which side, how many and at what price. Only orders written after you lock the rules count toward the paper test. Locking again restarts the count and makes the test stricter for every strategy.</p>
          <label>Strategy<input name="strategy" maxlength="60" list="kpStrategies" required></label>
          <label>Rules<textarea name="rules" maxlength="2000" required></textarea></label>
          <p>To pass: results on ${s.proof.events} different events, a ${s.proof.confidencePct}% range that stays above zero after fees, and no drop over ${s.proof.dropPct}% of the starting account.</p>
          <div><button>Lock rules</button></div>
        </form></details></section>`;
  }

  const outcome = t => t.state === "settled" ? `<b class="${tone(t.net)}">${cash(t.net)}</b>` : esc(t.note || "—");

  function render(s) {
    const used = s.limits;
    top.innerHTML = `<button type="button" id="kpStop" class="${s.stopped ? "" : "danger"}">${s.stopped ? "Resume paper trading" : "Stop paper trading"}</button>`;
    body.innerHTML = `
      ${s.blocked ? `<div class="note red" id="kpBlocked">${esc(s.blocked)}</div>` : ""}
      <div class="metrics">${metric("Paper account", cash(s.equity), "Open positions counted at cost")}
        ${metric("Paper cash", cash(s.cash), cash(s.start) + " to start")}
        ${metric("In open positions", cash(s.invested), s.positions.length + (s.positions.length === 1 ? " contract" : " contracts"))}
        ${metric("Settled result", cash(s.net), "After fees", tone(s.net))}</div>
      ${rule(s)}
      ${s.waiting.map(ticket).join("")}
      <div class="columns equal">${form(s)}
        <section class="card stack"><h2>Limits</h2>
          <div>${lines([["One order", "up to " + cash(used.order)], ["One event", "up to " + cash(used.event)],
            ["All open positions", "up to " + cash(used.total)],
            ["Lost today", cash(used.dayUsed) + " of " + cash(used.day)],
            ["Lost in 7 days", cash(used.weekUsed) + " of " + cash(used.week)]])}</div>
          <p>New orders switch off when a loss limit is reached. Days follow UTC. Results still settle.</p></section></div>
      <section class="card stack"><div class="split"><h2>Open positions</h2>
          ${s.positions.length ? '<button type="button" id="kpSettle">Check results</button>' : ""}</div>
        ${s.positions.length ? table(["Contract", "Side", "Contracts", "Cost", "Pays if right", "Closes"],
          s.positions.map(p => [name(p) + "<br><small>" + esc(p.ticker) + p.orders.map(t => "<br>" + beside(t)).join("") + "</small>", side(p.side), p.count, cash(p.paid), usd(p.count), when(p.close)]))
          : "<p>No open positions.</p>"}
        <p>Positions are held until Kalshi settles the contract. Selling early is not available yet.</p></section>
      ${board(s)}
      <section class="card stack"><div class="split"><h2>Past orders</h2><button type="button" id="kpBackup">Back up paper orders</button></div>
        ${s.history.length ? table(["Order", "Contract", "Contracts", "Strategy", "Outcome", "Result"],
          s.history.map(t => [t.id, side(t.side) + " · " + name(t.market) + "<br><small>" + esc(t.market.ticker) + "<br>" + beside(t) + "</small>",
            t.filled ?? t.count, esc(t.strategy), tag(...paperStates[t.state]), outcome(t)]))
          : "<p>Settled, rejected, expired and unfilled orders appear here. Losses stay visible.</p>"}
        ${s.denied.length ? `<details><summary>Refused by your limits · ${s.denied.length}</summary>
          ${lines(s.denied.map(d => [when(d.time) + " · " + esc(d.ticker), esc(d.reason)]))}</details>` : ""}</section>
      <p>For your own trading under Kalshi’s <a href="https://kalshi.com/developer-agreement" target="_blank" rel="noopener noreferrer">Developer Agreement</a>.
        Saved only on this computer. Oracle cannot place a real order.</p>`;
    connect(s);
  }

  function connect(s) {
    $("#kpStop").onclick = () => send("paperStop", { stopped: !s.stopped },
      d => d.stopped ? "Paper trading stopped. Waiting orders were cancelled." : "Paper trading resumed.");
    $("#kpBackup").onclick = async () => {
      if (busyHere) return;
      busyHere = true;
      try {
        const file = await api("paperBackup");
        if (view.isConnected) say("Backup saved in Oracle’s backups folder as " + file.name + ".");
      } catch (err) {
        if (view.isConnected) say(err.message, true);
      } finally {
        busyHere = false;
      }
    };
    view.querySelectorAll(".kpTicket").forEach(el => {
      const id = Number(el.dataset.id);
      el.querySelector('[data-do="approve"]').onclick = () => {
        say("Checking the current price…");
        send("paperApprove", { id, approved: true, optIn: true }, d => {
          const missed = d.history.find(t => t.id === id && t.state === "missed");
          if (missed) return "Not filled. " + missed.note;
          const ordered = s.waiting.find(t => t.id === id).count;
          const got = d.filledNow;
          return got < ordered ? `Bought ${got} of ${ordered}. No more were on offer at your price.` : "Paper order filled.";
        });
      };
      el.querySelector('[data-do="reject"]').onclick = () => send("paperReject", { id }, () => "Order rejected.");
    });
    const apply = $("#kpApply");
    if (apply) apply.onclick = () => {
      say("Reading the forecast and today’s prices…");
      send("paperRule", { optIn: true }, d => d.rule.why ? "Day skipped. " + d.rule.why : "Order written. It needs your approval below.");
    };
    eveningSwitch();
    const rules = $("#kpRules");
    rules.onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      if (busyHere) return;
      const v = Object.fromEntries(new FormData(rules));
      send("paperRules", v, () => "Rules locked. New orders for this strategy count from now.").then(d => {
        const again = $("#kpRules");
        if (d || !again) return;
        $("#kpLock").open = true;
        for (const [key, value] of Object.entries(v)) again.elements[key].value = value;
      });
    };
    const settle = $("#kpSettle");
    if (settle) settle.onclick = async () => {
      let paid = 0, open = 0;
      for (const p of s.positions) {
        say("Asking Kalshi for results…");
        const d = await send("paperSettle", { ticker: p.ticker, optIn: true });
        if (!d) return;
        if (d.pending) open++; else paid++;
      }
      say(`${paid} settled. ${open} still waiting for Kalshi’s final result.`);
    };
    const f = $("#kpForm");
    if (!f) return;
    const m = paperPick.market, { side: pick, limit } = f.elements;
    const price = () => {
      const ask = pick.value === "yes" ? m.ask : m.bid == null ? null : 10000 - m.bid;
      limit.value = ask == null ? "" : ask / 100;
    };
    pick.onchange = price;
    price();
    const links = $("#kpLinks"), choice = f.elements.forecast;
    links.textContent = "Looking for locked forecasts…";
    api("paperForecasts", { event: m.event }).then(d => {
      if (!choice.isConnected) return;
      for (const x of d.forecasts) {
        const label = x.source === "weather" ? x.about : `${x.case} · ${percent(x.chance)} Yes · ${x.about}`;
        choice.add(new Option(label, JSON.stringify([x.source, x.case])));
      }
      choice.value = f.dataset.forecast || "";
      if (choice.selectedIndex < 0) choice.value = "";
      links.textContent = d.forecasts.length ? "Only forecasts locked before this order are listed. For a journal entry, check that its rule matches this contract and that its chance is for Yes."
        : "No locked forecast is waiting for an outcome. You can still write the order.";
    }).catch(err => {
      if (choice.isConnected) links.textContent = "Forecasts are unavailable. " + err.message;
    });
    f.onsubmit = e => {
      e.preventDefault();
      e.stopPropagation();
      if (busyHere) return;
      const v = Object.fromEntries(new FormData(f));
      const saved = { ...v };
      const picked = v.forecast ? JSON.parse(v.forecast) : null;
      say("Asking Kalshi about this contract…");
      send("paperTicket", { ticker: m.ticker, side: v.side, count: Number(v.count),
        limit: Math.round(Number(v.limit) * 100), reason: v.reason, strategy: v.strategy,
        chance: v.chance === "" ? null : Math.round(Number(v.chance) * 100),
        forecast: picked && { source: picked[0], case: picked[1] }, optIn: true },
      () => "Order written. It needs your approval below.").then(d => {
        const again = $("#kpForm");
        if (d || !again) return;
        again.dataset.forecast = saved.forecast;  // Chosen again once the list has loaded.
        for (const [key, value] of Object.entries(saved)) again.elements[key].value = value;
      });
    };
  }

  send("paperStatus");
}
