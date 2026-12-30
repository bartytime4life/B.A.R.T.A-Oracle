"use strict";

// The managed account. The server keeps the limits, the prices and the records. This page only asks.
function managed() {
  main.innerHTML = title("Managed account", "Pretend money · You approve every order", '<span id="maTop" class="row"></span>');
  if (!connected) {
    main.innerHTML += `<section class="card stack"><h2>Offline preview</h2>
      <p>Start the local Python app to set up a pretend account. No account is bundled here.</p></section>`;
    return;
  }
  main.insertAdjacentHTML("beforeend", `<div id="managed" class="stack">
    <p id="maNotice" class="note" role="status">Opening the account…</p>
    <div id="maBody" class="stack"></div></div>`);
  const view = $("#managed"), notice = $("#maNotice"), body = $("#maBody"), top = $("#maTop");
  const clock = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" });
  const day = seconds => clock.format(new Date(seconds * 1000));
  const cash = cents => usd(cents / 100);
  let working = false, again = false, draft = null;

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
      const data = await api(action, payload);
      if (!view.isConnected) return null;
      working = false;
      if (action === "managedSetup") {
        again = false;
        draft = null;
      }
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

  function past(s) {
    return s.past.length ? `<section class="card stack"><h2>Closed accounts</h2>${table(["Dates", "Started with", "Ended with", "Result"],
      s.past.map(p => [day(p.started) + " to " + day(p.ended), cash(p.start), cash(p.end),
        `<b class="${tone(p.end - p.start)}">${cash(p.end - p.start)}</b>`]))}</section>` : "";
  }

  function render(s) {
    if (!s.setup || again) {
      top.innerHTML = "";
      body.innerHTML = form(s) + past(s);
      connectForm(s);
      return;
    }
    top.innerHTML = `<button type="button" id="maStop" class="${s.stopped ? "" : "danger"}">${s.stopped ? "Resume account" : "Stop account"}</button>`;
    body.innerHTML = `
      ${s.stopped ? '<div class="note red" id="maStopped">The account is stopped. Only you can resume it.</div>' : ""}
      <div class="metrics">${metric("Pretend account", cash(s.equity), "Started with " + cash(s.setup.dollars * 100))}
        ${metric("Cash", cash(s.cash))}</div>
      <div class="columns equal">${limits(s)}
        <section class="card stack"><h2>What comes next</h2>
          <p>Oracle can hold your goal and limits. It cannot propose or place investments yet.</p></section></div>
      ${past(s)}
      <section class="card stack"><div class="row"><button type="button" id="maBackup">Back up this account</button>
        <button type="button" id="maAgain">Start over</button></div>
        <p>Saved only on this computer. Oracle cannot place a real order.</p></section>`;
    connect(s);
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
      d => d.stopped ? "Account stopped." : "Account resumed.");
    $("#maAgain").onclick = () => { again = true; render(s); say(""); };
    $("#maBackup").onclick = async () => {
      if (working) return;
      working = true;
      try {
        const file = await api("managedBackup");
        if (view.isConnected) say("Backup saved in Oracle’s backups folder as " + file.name + ".");
      } catch (err) {
        if (view.isConnected) say(err.message, true);
      } finally {
        working = false;
      }
    };
  }

  send("managedStatus");
}
