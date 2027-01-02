"use strict";

// The Sunday letter and the time machine. The server replays the saved records only up to the chosen day.
const fundWords = { us: "the US stock fund", world: "the world stock fund", bonds: "the bond fund" };
const lookBackTo = { day: null };  // Set by Ask Oracle, used once by the first page
const wholeCash = cents => `${cents < 0 ? "−" : ""}$${num(Math.abs(cents) / 100, 0)}`;
const signed = v => `${v > 0 ? "+" : ""}${num(v, 1)}%`;
const chanceWords = f => f.probability === null ? `no view on ${fundWords[f.fund]}`
  : `a ${f.probability}% chance that ${fundWords[f.fund]} gains by ${date(f.due, true)}, where ${f.usual}% is usual`;
const offline = err => err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;

function letterText(d) {
  const say = [], list = rows => `<ul>${rows.map(r => `<li>${r}</li>`).join("")}</ul>`;
  const part = (name, html) => say.push(`<h3>${name}</h3>${html}`);
  const moved = v => Math.abs(v) < 100 ? "did not change" : `${v > 0 ? "gained" : "lost"} ${wholeCash(Math.abs(v))}`;
  if (d.quiet) say.push("<p>It was a quiet week. No forecast was made and none came due.</p>");
  if (d.work === "missed") say.push("<p><b>The weekly work was missed.</b> It is never filled in.</p>");
  if (d.expected.length) part("What Oracle expected", list(d.expected.map(f => `It gave ${chanceWords(f)}.`)));
  if (d.happened.length) {
    part("What happened", list(d.happened.map(f => {
      const name = fundWords[f.fund][0].toUpperCase() + fundWords[f.fund].slice(1);
      const said = f.probability === null ? "Oracle had no view." : `Oracle had said ${f.probability}%, on ${date(f.day, true)}.`;
      return `${name} ${f.up ? "gained" : "did not gain"} (${signed(f.change)}). ${said}`;
    })));
  }
  if (d.wrong) part("What it got most wrong", `<p>It gave ${fundWords[d.wrong.fund]} a ${d.wrong.probability}% chance of a gain. The result was ${signed(d.wrong.change)}.</p>`);
  if (d.arena.length) {
    part("In the practice arena", d.arena.map(a => `<p>${a.current ? "" : "With the earlier model or rules: "}${num(a.n, 0)} ${a.n === 1 ? "question" : "questions"} settled. The AI scored ${num(a.ai, 3)}, the usual rate ${num(a.usual, 3)} and the simple rule ${num(a.simple, 3)}. Lower is better.</p>
      ${a.worst ? `<p>Its worst call: ${esc(a.worst.text)} It said ${a.worst.said}%, and the answer was ${a.worst.won ? "Yes" : "No"}.</p>` : ""}`).join(""));
  }
  if (d.account) {
    const a = d.account;
    part("Your pretend account", `<p>It ${moved(a.account.week)} this week and is worth ${wholeCash(a.account.now)}. Since the start it ${moved(a.account.start)}.
      ${a.mix ? `The plain mix ${moved(a.mix.week)} this week. Since the start it ${moved(a.mix.start)}.` : ""}</p>`);
  }
  part("What comes next", d.next.length ? list(d.next.map(([kind, day, fund]) => kind === "work" ? `Weekly work on ${date(day, true)}.`
    : `The forecast about ${fundWords[fund]} is due on ${date(day, true)}.`)) : "<p>Nothing is planned.</p>");
  return say.join("");
}

function letter() {
  main.innerHTML = title("Sunday letter", "One page about each week · Written by code from the saved records");
  if (!connected) {
    main.innerHTML += '<section class="card stack"><h2>Offline preview</h2><p>Start the local Python app to read the letters.</p></section>';
    return;
  }
  main.insertAdjacentHTML("beforeend", '<div id="letter" class="stack"><p id="leNotice" class="note" role="status">Opening the letters…</p><div id="leBody" class="stack"></div></div>');
  const view = $("#letter"), notice = $("#leNotice"), body = $("#leBody"), full = day => date(day, true);

  function say(text, bad = false) {
    notice.textContent = text;
    notice.classList.toggle("red", bad);
    notice.hidden = !text;
  }

  async function show(day) {
    try {
      const d = await api("letter", { day });
      if (!view.isConnected || $("#leWeek").value !== day) return;
      say("");
      $("#lePage").innerHTML = `<h2>${full(d.day)}</h2><p>The week from ${full(d.from)} to ${full(d.to)}.</p>${letterText(d)}<p><small>This letter stays on this computer.</small></p>`;
    } catch (err) {
      if (view.isConnected) say(offline(err), true);
    }
  }

  async function open() {
    try {
      const s = await api("letters");
      if (!view.isConnected) return;
      say("");
      if (!s.weeks.length) {
        body.innerHTML = '<section class="card"><p><b>No letter yet.</b> The first one comes on the first Sunday after your account starts.</p></section>';
        return;
      }
      body.innerHTML = `<label>Week<select id="leWeek">${s.weeks.map(w => `<option value="${w}">${full(w)}</option>`).join("")}</select></label><section class="card stack" id="lePage"></section>`;
      $("#leWeek").onchange = e => show(e.target.value);
      show(s.weeks[0]);
    } catch (err) {
      if (view.isConnected) say(offline(err), true);
    }
  }
  open();
}

// At the end of the first page: any past day, exactly as it stood that evening.
function lookBack(el) {
  const asked = lookBackTo.day, funds = f => fundWords[f] || esc(f);
  lookBackTo.day = null;
  el.innerHTML = `<section class="card"><details id="lbBox"><summary>Look back to a day</summary><div class="stack">
    <form class="row"><label>Day <input type="date" name="day" required></label><button>Show that evening</button></form>
    <div class="stack" id="lbShown" role="status"></div></div></details></section>`;
  const out = $("#lbShown"), form = el.querySelector("form");

  function accountThen(a) {
    if (!a) return "<p>The account was not set up yet.</p>";
    const held = a.positions.filter(p => p.shares).map(p => `${num(p.shares, 0)} of ${funds(p.fund)}`).join(", ") || "No funds were held";
    return `<h3>Your account</h3><p>Worth ${wholeCash(a.equity)}, with ${wholeCash(a.cash)} in cash.${a.stopped ? " It was stopped." : ""} ${held}.</p>
      ${a.compare.mix ? `<p>The plain mix stood at ${wholeCash(a.compare.mix)}.</p>` : ""}`;
  }

  function forecastThen(f) {
    return `<article class="stack"><p>${date(f.day, true)} · Oracle gave ${chanceWords(f)}. ${f.result ? `It ${f.result.up ? "gained" : "did not gain"}.` : "The result was not known yet."} ${esc(f.note)}</p>
      <details><summary>What it knew</summary>${f.reason ? `<p><b>Its reason</b> · ${esc(f.reason)}</p>` : ""}${f.opposing ? `<p><b>Its case against itself</b> · ${esc(f.opposing)}</p>` : ""}
      ${lines(f.evidence.map(([day, source, text]) => [`${date(day)} · ${esc(source)}`, esc(text)]))}</details></article>`;
  }

  function shown(d) {
    const orders = d.orders.map(o => [`${o.side === "buy" ? "Buy" : "Sell"} ${num(o.shares, 0)} of ${funds(o.fund)}`, managedStates[o.state][0]]);
    const a = d.arena;
    const read = d.articles.length ? `<h3>Articles that had arrived that week</h3>${d.articles.map(r => readingLine(r)).join("")}<p><small>Articles you deleted are not listed.</small></p>` : "";
    return `<h2>The evening of ${date(d.day, true)}</h2><p>Nothing learned later is shown.</p>${accountThen(d.account)}
      ${d.forecasts.length ? `<h3>Forecasts</h3>${d.forecasts.map(forecastThen).join("")}` : ""}
      ${orders.length ? `<h3>Orders</h3>${lines(orders)}` : ""}
      ${a ? `<h3>Practice arena</h3><p>${num(a.settled, 0)} ${a.settled === 1 ? "question" : "questions"} settled${a.settled ? `, and the AI scored ${num(a.score.ai, 3)}` : ""}.</p>
        ${a.open.length ? lines(a.open.map(q => [esc(q.text), q.ai ? `It said ${q.ai}%` : "No answer"])) : ""}` : ""}${read}`;
  }

  async function show() {
    out.innerHTML = "<p>Reading the record…</p>";
    try {
      const d = await api("lookBack", { day: form.elements.day.value });
      if (!el.isConnected) return;
      out.innerHTML = shown(d);
      readingConnect(out, d.day);
    } catch (err) {
      if (el.isConnected) out.innerHTML = `<p class="red">${esc(offline(err))}</p>`;
    }
  }
  form.onsubmit = e => { e.preventDefault(); e.stopPropagation(); show(); };
  if (asked) {
    $("#lbBox").open = true;
    form.elements.day.value = asked;
    show().then(() => { if (el.isConnected) el.scrollIntoView({ block: "start" }); });
  }
}
