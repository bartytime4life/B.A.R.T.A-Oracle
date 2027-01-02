"use strict";

// The practice arena: quick public questions, the AI's record on them, and the owner's own guesses.
// The server keeps the AI's chance back until the owner has guessed or the question has closed.
const arenaNames = { ai: "The AI", ways: "The AI, three ways", usual: "Usual rate", simple: "Simple rule", agency: "Weather Service" };
const arenaFamilies = { weather: "Weather", rates: "Interest rates", fuel: "Fuel prices" };

// One plain sentence. It says "ahead" only where the locked rules allow it.
function arenaSentence(c) {
  if (!c || !c.settled) return "No question has settled yet.";
  const after = `After ${num(c.settled, 0)} ${c.settled === 1 ? "question" : "questions"}, `;
  if (c.state === "ahead") return `${after}the AI is better than both the usual rate and the simple rule. It passed at week ${c.judgedAt}.`;
  if (c.state === "behind") return `${after}the AI is worse than guessing by a fixed rule.`;
  const gap = Math.min(c.score.usual, c.score.simple) - c.score.ai;
  const far = Math.abs(gap) < 0.005 ? "about as good as the best fixed rule" : gap > 0 ? "a little ahead of the fixed rules" : "a little behind the best fixed rule";
  return c.state === "early" ? `${after}the AI is ${far}. That can still be luck. The first judgment comes after ${c.looks[0]} full weeks, and ${c.weeks} ${c.weeks === 1 ? "is" : "are"} done.`
    : `${after}the AI is ${far}. No skill was shown at week ${c.judgedAt}.`;
}

function arena() {
  main.innerHTML = title("Practice arena", "Quick public questions · No money, not even pretend");
  if (!connected || document.body.dataset.kalshiBalance !== "yes") {
    main.innerHTML += `<section class="card stack"><h2>Only in the Linux desktop app</h2>
      <p>There, Oracle’s local AI answers public questions every evening and keeps score.</p></section>`;
    return;
  }
  main.insertAdjacentHTML("beforeend", '<div id="arena" class="stack"><p id="arNotice" class="note" role="status">Opening the arena…</p><div id="arBody" class="stack"></div></div>');
  const view = $("#arena"), notice = $("#arNotice"), body = $("#arBody");
  const minute = new Intl.DateTimeFormat("en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  const when = seconds => minute.format(new Date(seconds * 1000));
  const points = v => v === null || v === undefined ? "–" : num(v, 3);
  const open = new Set(), known = new Set(), typed = {};
  let working = false, seen = "", timer = 0;

  function say(text, bad = false) {
    notice.textContent = text;
    notice.classList.toggle("red", bad);
    notice.hidden = !text;
  }

  async function send(action, payload = {}, done = "") {
    if (working) return;
    working = true;
    clearTimeout(timer);
    view.querySelectorAll("button, input").forEach(el => { el.disabled = true; });
    let text = done, bad = false;
    try {
      render(await api(action, payload), true);
    } catch (err) {
      [text, bad] = [err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message, true];
      view.querySelectorAll("button, input").forEach(el => { el.disabled = false; });
    }
    working = false;
    if (!view.isConnected) return;
    if (action !== "arena" || bad || !notice.hidden && notice.textContent.startsWith("Opening")) say(text, bad);
    timer = setTimeout(() => { if (view.isConnected && !body.contains(document.activeElement?.closest("form"))) send("arena"); else if (view.isConnected) timer = setTimeout(() => send("arena"), 60000); }, 60000);
  }

  function rules(s, start) {
    return `<${start ? "div" : 'details data-key="rules"'}>${start ? "" : "<summary>The rules</summary>"}<dl class="arRules">${s.rules.map(([name, text]) => `<dt>${esc(name)}</dt><dd>${esc(text)}</dd>`).join("")}</dl></${start ? "div" : "details"}>`;
  }

  function lock(s) {
    const c = s.counts[0];
    return `<section class="card stack" id="arLock"><h2>${c ? "The rules changed" : "Read this once, then lock it"}</h2>
      ${c ? "<p>An update changed the arena’s rules, so the old count has ended. It stays below. A new one starts from zero.</p>" : ""}${rules(s, true)}
      <form class="stack"><label class="labCheck"><input type="checkbox" required> I understand that these rules cannot be changed for this count.</label>
      <div><button class="primary">Lock the rules</button></div></form></section>`;
  }

  function offer(q, i) {
    const value = typed[q.id] ?? 50;
    return `<article class="stack" data-q="${esc(q.id)}"><h3>${esc(q.text)}</h3>
      <details data-key="facts-${esc(q.id)}"><summary>What the AI was given</summary>${lines(q.facts.map(([d, t]) => [date(d, true), esc(t)]))}</details>
      <form class="stack"><label for="arGuess${i}"><span>Chance of Yes · <output>${value}%</output></span></label>
        <input id="arGuess${i}" type="range" min="1" max="99" value="${value}"><div class="row"><button class="primary">Lock my guess</button><small>Closes ${when(q.closes)}</small></div></form></article>`;
  }

  function you(s, c) {
    const y = c.you, waits = s.open.filter(q => q.guess !== null);
    return `<section class="card stack" id="arYou"><h2>You against Oracle</h2>
      ${s.offers.length ? `<p>Up to three a day. Skipping costs nothing. The AI’s answer appears once you have locked yours.</p>${s.offers.map(offer).join("")}` : "<p>No question is open for you right now.</p>"}
      ${waits.length ? `<details data-key="waits" open><summary>Your guesses that wait for an answer · ${waits.length}</summary>${table(["Question", "You", "The AI", "Settles"], waits.map(q =>
        [esc(q.text), q.guess + "%", q.ai ? q.ai + "%" : q.answered ? "No usable answer" : "Not asked yet", when(q.settles)]))}</details>` : ""}
      ${y.n ? `${table(["On the same " + y.n + (y.n === 1 ? " question" : " questions"), "Score"], [["You", points(y.you)], ["The AI", points(y.ai)], ["Your average", points(y.both)]])}
        <p>Lower is better. You can guess later in the evening than the AI, so you may know a little more.</p>
        <details data-key="mine"><summary>Your last guesses</summary>${table(["Question", "You", "The AI", "Answer"], y.rows.map(q => [esc(q.text), q.guess + "%", q.said + "%", q.won ? "Yes" : "No"]))}</details>` : ""}</section>`;
  }

  const measured = q => q.unit === "$" ? "$" + num(q.value, 3) : num(q.value, q.unit === "%" ? 2 : 0) + esc(q.unit);
  function call(name, q) {
    return q ? `<div><h3>${name}</h3><p>${esc(q.text)} It said <b>${q.said}%</b>, and the answer was <b>${q.won ? "Yes" : "No"}</b> (${measured(q)}).</p>
      ${q.reason ? `<p><small>The AI’s reason · ${esc(q.reason)}</small></p>` : ""}</div>` : "";
  }

  function count(c, now) {
    const who = Object.keys(arenaNames).filter(k => k in c.score || Object.values(c.families).some(f => k in f)), next = now.open[0];
    return `<section class="card stack"><h2>Scores</h2>${c.settled ? table(["", "Questions", ...who.map(k => arenaNames[k])],
        [...Object.entries(c.families).map(([f, r]) => [arenaFamilies[f], num(r.n, 0), ...who.map(k => points(r[k]))]), ["All", num(c.settled, 0), ...who.map(k => `<b>${points(c.score[k])}</b>`)]])
        + `<p>0 is perfect. Always saying 50% scores 0.25. The Weather Service answers only the weather questions, so compare it there.</p>` : "<p>The first weather questions settle two mornings after they are asked.</p>"}
      ${next ? `<p><b>Settles next</b> · ${esc(next.text)} ${when(next.settles)}.</p>` : ""}</section>
      ${c.bands.length ? `<section class="card stack"><h2>Can you trust its numbers?</h2><ul>${c.bands.map(b => `<li>When it said about ${b.said}%, it happened ${b.won}% of the time (${num(b.n, 0)} ${b.n === 1 ? "question" : "questions"}).</li>`).join("")}</ul></section>` : ""}
      ${c.best ? `<section class="card stack"><div class="columns equal">${call("Best call", c.best)}${call("Worst call", c.worst)}</div></section>` : ""}
      <section class="card stack"><h2>What is missing</h2><p>${c.missed.length ? `${num(c.missed.length, 0)} ${c.missed.length === 1 ? "day has" : "days have"} no weather questions, because Oracle was off or a source failed the evening before.` : "No day is missing."}
        ${c.voids ? `${num(c.voids, 0)} void.` : "No question is void."} ${c.silent ? `The AI gave no usable answer to ${num(c.silent, 0)}, which score the usual rate.` : ""} ${c.thin ? `${num(c.thin, 0)} ${c.thin === 1 ? "week" : "weeks"} had too few questions to be judged.` : ""}</p>
        ${c.missed.length || c.voids ? `<details data-key="void"><summary>Show them</summary><ul>${c.missed.map(d => `<li>${date(d, true)} · no questions</li>`).join("")}${c.void.map(v => `<li>${esc(v.text)} ${esc(v.why)}</li>`).join("")}</ul></details>` : ""}
        ${c.minutes !== null ? `<p>The AI’s longest evening took ${c.minutes < 1 ? "under a minute" : c.minutes === 1 ? "1 minute" : num(c.minutes, 0) + " minutes"}.</p>` : ""}</section>`;
  }

  function render(s, force) {
    const mark = JSON.stringify({ ...s, now: 0 });
    if (!view.isConnected || !force && mark === seen || mark === seen && body.childElementCount && !body.querySelector(":disabled")) return;
    seen = mark;
    body.querySelectorAll("details[data-key]").forEach(el => { known.add(el.dataset.key); open[el.open ? "add" : "delete"](el.dataset.key); });
    const c = s.counts[0], locked = c && !s.changed;
    body.innerHTML = `${c ? `<section class="card stack" id="arTop"><div class="split"><h2>${esc(arenaSentence(c))}</h2>${tag(s.on ? "On" : "Off", s.on ? "glow" : "")}</div>
        <p>Doing well here is not proof of skill with investments.</p>
        ${s.problems.length ? `<p class="gold">${s.problems.includes("ai") ? "The local AI is not available or has changed. If you replaced it, lock the rules again. " : ""}${s.problems.some(p => p !== "ai") ? "A public source could not be read. Oracle tries again in half an hour." : ""}</p>` : ""}
        <div class="row"><button type="button" id="arSwitch" class="${s.on ? "" : "primary"}" ${locked ? "" : "disabled"}>${s.on ? "Turn off" : "Turn on"}</button>${s.problems.includes("ai") ? '<button type="button" id="arAgain">Lock again for the new model</button>' : ""}
          <small>${s.on ? "Oracle works on this between 6:00 and 11:30 PM New York time." : "Off. Nothing is read or asked."}</small></div></section>` : ""}
      ${locked ? "" : lock(s)}${locked ? you(s, c) + count(c, s) : ""}
      ${s.counts.slice(locked ? 1 : 0).map(o => `<details class="card" data-key="count-${o.number}"><summary>Earlier count ${o.number}, from ${when(o.since)}</summary><p>${esc(arenaSentence(o))}</p></details>`).join("")}
      ${locked ? `<section class="card">${rules(s)}</section>` : ""}`;
    body.querySelectorAll("details[data-key]").forEach(el => { if (known.has(el.dataset.key)) el.open = open.has(el.dataset.key); });
    connect(s);
  }

  function connect(s) {
    const form = $("#arLock form");
    if (form) form.onsubmit = e => { e.preventDefault(); e.stopPropagation(); send("arenaLock", { understood: true }, "The rules are locked. Turn the arena on when you like."); };
    if ($("#arSwitch")) $("#arSwitch").onclick = () => send("arenaSwitch", { on: !s.on }, s.on ? "The arena is off." : "The arena is on. The first questions come this evening.");
    if ($("#arAgain")) $("#arAgain").onclick = () => send("arenaLock", { understood: true }, "A new count started.");
    body.querySelectorAll("[data-q]").forEach(el => {
      const slider = el.querySelector("input"), id = el.dataset.q;
      slider.oninput = () => { typed[id] = Number(slider.value); el.querySelector("output").textContent = slider.value + "%"; };
      el.querySelector("form").onsubmit = e => { e.preventDefault(); e.stopPropagation(); send("arenaGuess", { q: id, chance: Number(slider.value) }, "Locked. The AI’s answer is below."); };
    });
  }
  send("arena");
}
