"use strict";

// News beside stock prices. Code measures what happened after the news. It never says that the news caused it.
const movesMemory = { cik: null, months: 12, data: null, at: -1 };
const MOVES_NORMAL = 0.9;  // A normal day is one of the middle 90 in 100.
const MOVES_ENOUGH = 60;   // Days without news needed to say what is normal

// One row for each trading day with news: how far the price moved, and how far beyond the market.
function measureMoves(d, from = "") {
  const base = d.base && new Map(d.base), days = d.days.filter(([day]) => !base || base.has(day));
  // A session that one of the two has and the other lacks is a gap. A change across it is not the change of one day.
  const sessions = new Map([...new Set([...d.days, ...(d.base || [])].map(([day]) => day))].sort().map((day, k) => [day, k])), order = days.map(([day]) => sessions.get(day));
  const place = new Map(days.map(([day], i) => [day, i]));
  const change = (i, j) => 100 * (days[j][1] / days[i][1] - 1);
  const market = (i, j) => base ? 100 * (base.get(days[j][0]) / base.get(days[i][0]) - 1) : 0;
  const news = new Map();
  for (const e of d.events) {
    if (!news.has(e.day)) news.set(e.day, []);
    news.get(e.day).push(e);
  }
  const quiet = [];
  for (let i = 1; i < days.length; i++) if (!news.has(days[i][0]) && order[i] - order[i - 1] === 1) quiet.push(change(i - 1, i) - market(i - 1, i));
  quiet.sort((a, b) => a - b);
  const edge = (1 - MOVES_NORMAL) / 2, at = q => quiet[Math.min(quiet.length - 1, Math.max(0, Math.round(q * (quiet.length - 1))))];
  const normal = quiet.length >= MOVES_ENOUGH ? [at(edge), at(1 - edge)] : null;
  const rows = [], last = days.at(-1)?.[0] || "";
  let waiting = 0, missing = 0;
  for (const [day, events] of [...news].sort(([a], [b]) => a < b ? -1 : 1)) {
    if (day < from) continue;
    if (day > last) { waiting += events.length; continue; }
    const i = place.get(day);
    if (!i || order[i] - order[i - 1] !== 1) { missing += events.length; continue; }  // No price that day, or none the day before
    const own = change(i - 1, i), all = market(i - 1, i), beyond = own - all, end = order[i] + 4, j = order.indexOf(end);
    rows.push({ day, i, events, own, all, beyond, big: normal ? beyond < normal[0] ? -1 : beyond > normal[1] ? 1 : 0 : 0,
      late: end >= sessions.size, week: j > 0 ? { own: change(i - 1, j), all: market(i - 1, j), beyond: change(i - 1, j) - market(i - 1, j) } : null });
  }
  const kinds = new Map();
  for (const r of rows) for (const kind of new Set(r.events.map(e => e.kind))) kinds.set(kind, [...(kinds.get(kind) || []), r]);
  const middle = list => { const s = [...list].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const solid = days.map((_, i) => i > 0 && order[i] - order[i - 1] === 1);  // Whether the day before is there too
  return { days, solid, base: base && days.map(([day]) => base.get(day)), normal, rows, waiting, missing, big: rows.filter(r => r.big).length, chance: rows.length * (1 - MOVES_NORMAL),
    kinds: [...kinds].map(([kind, r]) => ({ kind, n: r.length, size: middle(r.map(x => Math.abs(x.beyond))), big: r.filter(x => x.big).length })).sort((a, b) => b.size - a.size) };
}

// Every day of the period as a square: weeks across, Monday to Friday down.
function moveCalendar(days, first, solid = null) {
  const cells = [], monday = iso => { const d = new Date(iso + "T12:00:00Z"); return Math.round(d.getTime() / 864e5) - (d.getUTCDay() + 6) % 7; };
  for (let i = Math.max(1, first); i < days.length; i++) if (!solid || solid[i]) cells.push({ i, day: days[i][0], change: 100 * (days[i][1] / days[i - 1][1] - 1), week: monday(days[i][0]), row: (new Date(days[i][0] + "T12:00:00Z").getUTCDay() + 6) % 7 });
  const sizes = cells.map(c => Math.abs(c.change)).sort((a, b) => a - b), most = sizes[Math.floor(0.95 * (sizes.length - 1))] || 1;
  const full = [0.5, 1, 2, 3, 4, 6, 8, 10, 15, 20, 30].find(v => v >= most) || 50;
  return { full, cells: cells.map(c => ({ ...c, week: (c.week - cells[0].week) / 7, level: Math.sign(c.change) * Math.min(4, Math.ceil(4 * Math.abs(c.change) / full)) })) };
}

// Insiders' own trades in the shares on the open market, one row for each person and day, newest first.
function insiderTrades(rows, from = "") {
  const found = new Map();
  for (const r of rows) {
    if (!r.insider || r.insider.otherIssuer || r.amendment) continue;  // An amendment repeats trades of the report before it.
    for (const [side, list] of [["buy", r.insider.purchases], ["sell", r.insider.sales]]) for (const t of list) {
      if (!t.date || t.date < from || !Number(t.shares)) continue;
      const key = [r.accession, t.date, side].join(), e = found.get(key) || { day: t.date, side, who: r.insider.owners.map(o => o.name).join(", "), role: r.insider.owners.flatMap(o => o.roles).join(", "), shares: 0, value: 0, plan: r.insider.plan, url: r.url };
      e.shares += Number(t.shares);
      e.value = e.value === null || !Number(t.price) ? null : e.value + t.shares * t.price;  // One missing price leaves the sum unknown.
      found.set(key, e);
    }
  }
  return [...found.values()].sort((a, b) => a.day < b.day ? 1 : a.day > b.day ? -1 : 0);
}

// An invented company, so the page shows what it does before anything is loaded.
function movesExample() {
  let seed = 11;
  const random = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; };
  const wobble = () => random() + random() + random() + random() - 2;
  const news = [[12, "Earnings results", 6.1], [31, "Leadership change", -3.9], [52, "Shareholder vote", 0.2], [74, "Earnings results", -7.4], [96, "Major agreement signed", 2.9],
    [118, "New debt or obligation", -0.5], [137, "Earnings results", 4.6], [161, "Other event", 0.4], [183, "Acquisition or sale completed", -2.1], [200, "Earnings results", 1.1], [228, "Public disclosure (Regulation FD)", 3.3]];
  const day = new Date("2026-01-05T12:00:00Z"), days = [], base = [], events = [];
  let price = 84, index = 560;
  for (let i = 0; i < 250; i++) {
    const own = news.find(n => n[0] === i), all = 0.045 + wobble() * 0.75, iso = day.toISOString().slice(0, 10);
    index *= 1 + all / 100;
    price *= 1 + (all + (own ? own[2] : wobble() * 1.3)) / 100;
    days.push([iso, price]);
    base.push([iso, index]);
    if (own) events.push({ day: iso, at: Date.parse(iso + "T14:00:00Z") / 1000, title: own[1], kind: own[1], link: null, article: null });
    do day.setUTCDate(day.getUTCDate() + 1); while (day.getUTCDay() % 6 === 0);
  }
  const person = (i, side, name, role, shares, plan) => ({ accession: name + i, amendment: false, url: null, insider: { owners: [{ name, roles: [role] }], otherIssuer: false, plan, purchases: [], sales: [], other: [],
    [side]: [{ date: days[i][0], shares: String(shares), price: days[i][1].toFixed(2) }] } });
  const insiders = { unread: 0, more: false, rows: [person(85, "purchases", "Example Person A", "Chief Executive Officer", 9000, false), person(88, "purchases", "Example Person B", "Director", 2500, false),
    person(150, "sales", "Example Person C", "Chief Financial Officer", 4000, true), person(206, "sales", "Example Person A", "Chief Executive Officer", 12000, true)] };
  return { cik: "", name: "Example Widgets Inc.", insiders, days, base, events, problem: "", received: null, index: "An invented market", example: true };
}

function moves() {
  main.innerHTML = title("News and prices", "See what a stock did when its news came out", tag("Not a forecast", "gold")) + `<div id="moves" class="stack">
    <div class="row" id="mvPick" role="group" aria-label="What to show"></div><p id="mvSaid" role="status"></p><div id="mvBody" class="stack"></div></div>`;
  const view = $("#moves"), body = $("#mvBody"), said = $("#mvSaid"), m = movesMemory;
  let choice = { companies: [], prices: false }, busy = false, watch = null;
  const signed = (x, n = 1) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${num(Math.abs(x), n)}%`;
  const say = (text, bad = false) => { said.textContent = text; said.className = bad ? "red" : ""; };
  const better = () => m.data.base ? ["Much better than the market", "Much worse than the market"] : ["Bigger rise than on a normal day", "Bigger fall than on a normal day"];
  const look = r => r.big > 0 ? "up" : r.big < 0 ? "down" : "calm";
  const words = r => r.big > 0 ? better()[0] : r.big < 0 ? better()[1] : "Like a normal day";

  function pick() {
    const now = m.data?.example === false ? m.data.cik : null, item = (cik, name) => `<button type="button" data-cik="${esc(cik)}" aria-pressed="${now === cik}" class="${now === cik ? "active" : ""}">${esc(name)}</button>`;
    $("#mvPick").innerHTML = !choice.prices ? "" : `<div class="segment">${item("", "The whole market")}${choice.companies.map(c => item(c.cik, c.ticker)).join("")}</div>
      ${choice.companies.length ? "" : button("go:reading", "Follow a company first", "link")}`;
    $("#mvPick").querySelectorAll("[data-cik]").forEach(el => { el.disabled = busy; el.onclick = () => load(el.dataset.cik); });
  }

  async function load(cik) {
    const name = choice.companies.find(c => c.cik === cik)?.name;
    busy = true;
    pick();
    body.style.opacity = ".5";
    say(cik ? `Asking Alpaca for prices and the SEC for the news of ${name}…` : "Asking Alpaca for prices and the Federal Reserve for its news…");
    try {
      const d = await api("movesLoad", { cik, optIn: true });
      Object.assign(m, { data: { ...d, example: false }, cik, at: -1 });
      say(d.problem ? `The prices are here, but not the news. ${d.problem}` : "", Boolean(d.problem));
    } catch (err) { if (view.isConnected) say(err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message, true); }
    busy = false;
    if (!view.isConnected) return;
    body.style.opacity = "";
    pick();
    draw();
  }

  function draw() {
    const d = m.data, whole = !d.base, start = new Date((d.days.at(-1)?.[0] || "2026-01-01") + "T12:00:00Z");
    start.setUTCMonth(start.getUTCMonth() - m.months);
    const from = start.toISOString().slice(0, 10), f = measureMoves(d, from), first = Math.max(0, f.days.findIndex(([day]) => day >= from));
    if (!f.rows.some(r => r.i === m.at)) m.at = [...f.rows].sort((a, b) => Math.abs(b.beyond) - Math.abs(a.beyond))[0]?.i ?? -1;
    const beyond = whole ? "" : " beyond the market", n = f.rows.length, few = Math.max(1, Math.round(f.chance)), kinds = f.kinds.filter(k => k.n > 1);
    const who = whole ? "the market" : esc(d.name);
    const headline = !n ? "No news in this period" : !f.normal ? `${n} ${n === 1 ? "day" : "days"} with news. There are too few prices to say what is normal`
      : f.big ? `On ${f.big} of ${n} news ${n === 1 ? "day" : "days"}, ${who} moved more than on a normal day` : `On no news day did ${who} move more than on a normal day`;
    body.innerHTML = `<section class="card stack" id="mvMain"><div class="split"><div><p class="eyebrow">${d.example ? "Invented example" : whole ? "The whole market" : esc(d.name)}</p><h2 id="mvHead">${headline}</h2></div>
        <div class="segment" role="group" aria-label="Period">${[3, 6, 12].map(k => `<button type="button" data-months="${k}" aria-pressed="${k === m.months}" class="${k === m.months ? "active" : ""}">${k === 12 ? "1 year" : k + " months"}</button>`).join("")}</div></div>
      ${f.normal && n ? `<p>Chance alone would give about ${few}, because 1 in 10 days without news is this big too.</p>` : ""}
      <div class="row mvKey"><span><i class="line"></i>${esc(d.name)}</span>${whole ? "" : `<span><i class="line market"></i>${esc(d.index)}</span>`}<span><i class="up"></i>${better()[0]}</span><span><i class="down"></i>${better()[1]}</span><span><i class="calm"></i>Like a normal day</span></div>
      <div id="mvChart"></div><div id="mvOne" aria-live="polite"></div></section>
      ${n ? `<section class="card stack" id="mvList"><h2>Every news day</h2><p>How far the price moved that day${beyond}. ${f.normal ? "The shaded part is a normal day." : ""} Press one to see it on the chart.</p>${list(f)}</section>` : ""}
      ${kinds.length ? `<section class="card stack" id="mvKinds"><h2>Which kind of news came with bigger moves</h2>${table(["Kind of news", "Days", "Typical size", "Bigger than normal"], kinds.map(k => [esc(k.kind), k.n, num(k.size, 1) + "%", `${k.n && f.normal ? `${k.big} of ${k.n}` : "—"}`]))}
        <p><small>Only kinds that happened at least twice. These are few days. Another year could look different.</small></p></section>` : ""}
      <section class="card stack" id="mvYear"></section>${whole ? "" : '<section class="card stack" id="mvInside"></section>'}
      <section class="card stack"><h2>How to read this</h2>
        <p><b>After the news does not mean because of the news.</b> Other things happen on the same day, and a price often moves before the news is out. This page is for understanding the past. It does not say what to buy or sell, and the AI never sees it.</p>
        <details><summary>How it is measured</summary><p>News that came out after the market closed counts for the next trading day. ${whole ? "The move is" : `The move beyond the market is the stock’s change minus the change of ${esc(d.index)}. It is counted`} from one closing price to the next.
          A normal day is the middle 90% of the days without news in the last year. Prices include dividends and splits.${f.waiting ? ` ${f.waiting} ${f.waiting === 1 ? "item has" : "items have"} no closing price yet.` : ""}${f.missing ? ` ${f.missing} ${f.missing === 1 ? "item is" : "items are"} left out, because a price that day or the day before is missing.` : ""}</p>
          <p>${d.example ? "Everything in this example is invented." : whole ? "News: decisions and minutes of the Federal Reserve. Its own list reaches back about six months." : "News: the events the company reported to the SEC, and articles in Reading that name it. News that only other sites had is missing."}${d.received ? ` Prices: Alpaca, received ${clock(d.received)}. They are not saved.` : ""}</p></details></section>`;
    body.querySelectorAll("[data-months]").forEach(el => { el.onclick = () => { m.months = Number(el.dataset.months); draw(); body.querySelector(`[data-months="${m.months}"]`).focus(); }; });
    body.querySelectorAll("[data-row]").forEach(el => { el.onclick = () => { choose(Number(el.dataset.row)); show(); }; });
    const choose = i => { m.at = i; one(f, whole); chart(f, first, choose, whole); body.querySelectorAll("[data-row]").forEach(el => el.setAttribute("aria-pressed", Number(el.dataset.row) === i)); };
    one(f, whole);
    year(f, first, choose);
    if (!whole) inside(f, from);
    watch?.disconnect();
    let width = 0;
    watch = new ResizeObserver(() => {
      const box = $("#mvChart");
      if (!box) return watch.disconnect();
      if (box.clientWidth !== width) { width = box.clientWidth; chart(f, first, choose, whole); year(f, first, choose); if (!whole) inside(f, from); }
    });
    watch.observe($("#mvChart"));
  }

  function list(f) {
    const most = 1.08 * Math.max(...f.rows.map(r => Math.abs(r.beyond)), ...(f.normal || [1]).map(Math.abs)), x = v => 50 + 50 * v / most;
    return `<div class="mvRows">${[...f.rows].reverse().map(r => `<button type="button" data-row="${r.i}" aria-pressed="${r.i === m.at}"><span class="mvName"><b>${esc(r.events[0].title)}${r.events.length > 1 ? ` and ${r.events.length - 1} more` : ""}</b><small>${date(r.day, true)}</small></span>
      <span class="mvBar" aria-hidden="true">${f.normal ? `<i class="band" style="left:${x(f.normal[0])}%;width:${x(f.normal[1]) - x(f.normal[0])}%"></i>` : ""}<i class="zero"></i><i class="bar ${look(r)}" style="left:${x(Math.min(0, r.beyond))}%;width:${Math.max(0.6, x(Math.abs(r.beyond)) - 50)}%"></i></span>
      <span class="mvValue">${signed(r.beyond)}<span class="sr">. ${words(r)}</span></span></button>`).join("")}</div>`;
  }

  const show = () => $("#mvMain").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });

  // The day that is picked, in words.
  function one(f, whole) {
    const box = $("#mvOne"), at = f.rows.findIndex(r => r.i === m.at), r = f.rows[at];
    if (!r) { box.innerHTML = ""; return; }
    box.innerHTML = `<div class="mvOne ${look(r)}"><div class="split"><div><small>${date(r.day, true)} · ${words(r)}</small></div>
        <div class="row"><button type="button" id="mvBack" ${at ? "" : "disabled"}>Earlier</button><button type="button" id="mvNext" ${at < f.rows.length - 1 ? "" : "disabled"}>Later</button></div></div>
      ${r.events.map(e => `<div><h3>${esc(e.title)}</h3><p><small>${clock(e.at)}</small> ${e.article ? `<button type="button" class="link" data-read="${e.article}">Read it here</button>` : ""} ${e.link && /^https:\/\/www\.(sec|federalreserve|eia)\.gov\/[!-~]*$/.test(e.link) ? `<a href="${esc(e.link)}" target="_blank" rel="noopener noreferrer">Original ↗</a>` : ""}</p></div>`).join("")}
      <div class="mvFacts"><div><small>That day</small><strong>${signed(r.own)}</strong></div>${whole ? "" : `<div><small>The market</small><strong>${signed(r.all)}</strong></div><div><small>Beyond the market</small><strong>${signed(r.beyond)}</strong></div>`}
        <div><small>After five trading days${whole ? "" : ", beyond the market"}</small><strong>${r.week ? whole ? signed(r.week.own) : signed(r.week.beyond) : r.late ? "Not yet" : "No price"}</strong></div></div>
      ${f.normal ? `<p><small>A normal day is between ${signed(f.normal[0])} and ${signed(f.normal[1])}${whole ? "" : " beyond the market"}.</small></p>` : ""}</div>`;
    const go = step => { m.at = f.rows[at + step].i; body.querySelector(`[data-row="${m.at}"]`)?.click(); $(step < 0 ? "#mvBack" : "#mvNext")?.focus({ preventScroll: true }); };
    $("#mvBack").onclick = () => go(-1);
    $("#mvNext").onclick = () => go(1);
    box.querySelectorAll("[data-read]").forEach(el => { el.onclick = () => guard(() => { Object.assign(readingTo, { id: Number(el.dataset.read), until: null }); return navigate("reading"); }); });
  }

  // Calm and wild stretches at a glance.
  function year(f, first, choose) {
    const c = moveCalendar(f.days, first, f.solid), box = $("#mvYear"), news = new Map(f.rows.map(r => [r.i, r]));
    if (c.cells.length < 20) { box.innerHTML = "<h2>Day by day</h2><p>There are too few prices yet.</p>"; return; }
    const weeks = c.cells.at(-1).week + 1, w = Math.max(280, $("#mvMain").clientWidth - 48), lines = Math.ceil(weeks / Math.max(1, Math.floor((w - 34) / 13))), across = Math.ceil(weeks / lines), cell = Math.min(20, (w - 34) / across), high = cell * 5 + 24;
    const x = k => 34 + (k.week % across) * cell, y = k => 16 + Math.floor(k.week / across) * high + k.row * cell, ups = c.cells.filter(k => k.change > 0).length;
    const best = c.cells.reduce((a, b) => b.change > a.change ? b : a), worst = c.cells.reduce((a, b) => b.change < a.change ? b : a);
    let svg = "", month = "";
    for (const k of c.cells) {
      const now = k.day.slice(0, 7);
      if (now !== month && Number(k.day.slice(8)) <= 7 && k.week % across < across - 1) { svg += `<text x="${x(k)}" y="${y(k) - k.row * cell - 5}">${new Date(k.day + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", timeZone: "UTC" })}</text>`; }
      month = now;
      svg += `<rect class="d${Math.abs(k.level)} ${k.level > 0 ? "up" : k.level < 0 ? "down" : ""}${news.has(k.i) ? " news" : ""}" data-i="${k.i}" x="${x(k) + 1}" y="${y(k) + 1}" width="${cell - 2.5}" height="${cell - 2.5}" rx="2.5"/>`;
    }
    for (let line = 0; line < lines; line++) for (const [row, name] of [[0, "Mon"], [4, "Fri"]]) svg += `<text x="0" y="${16 + line * high + row * cell + cell / 2 + 4}">${name}</text>`;
    box.innerHTML = `<h2>Day by day</h2><p>Up on ${ups} of ${c.cells.length} days. Best ${date(best.day, true)} with ${signed(best.change)}, worst ${date(worst.day, true)} with ${signed(worst.change)}.</p>
      <div class="mvPlot" id="mvGrid"><svg viewBox="0 0 ${w} ${16 + lines * high}" width="${w}" height="${16 + lines * high}" role="img" aria-label="Each trading day as a square. Up on ${ups} of ${c.cells.length} days. The news days are in the list above.">${svg}</svg><div class="mvTip" hidden></div></div>
      <div class="row mvKey"><span class="mvScale">−${c.full}% ${[-4, -3, -2, -1, 1, 2, 3, 4].map(v => `<i class="d${Math.abs(v)} ${v > 0 ? "up" : "down"}"></i>`).join("")} +${c.full}%</span><span><i class="news"></i>News that day</span></div>`;
    const plot = $("#mvGrid"), tip = plot.querySelector(".mvTip"), at = new Map(c.cells.map(k => [k.i, k]));
    plot.onpointermove = e => {
      const k = at.get(Number(e.target.dataset?.i)), r = k && news.get(k.i);
      tip.hidden = !k;
      if (!k) return;
      tip.innerHTML = `<small>${date(k.day, true)}</small><div><b>${signed(k.change)}</b></div>${r ? r.events.slice(0, 2).map(v => `<div>${esc(v.title)}</div>`).join("") : ""}`;
      tip.style.top = `${y(k) + cell + 6}px`;
      tip.style.left = `${Math.max(0, Math.min(plot.clientWidth - tip.offsetWidth, x(k) - tip.offsetWidth / 2))}px`;
    };
    plot.onpointerleave = () => { tip.hidden = true; };
    plot.onclick = e => { const i = Number(e.target.dataset?.i); if (news.has(i)) { choose(i); show(); } };
  }

  // What the company's own people did with their shares.
  function inside(f, from) {
    const box = $("#mvInside"), d = m.data, found = d.insiders;
    const ask = `<button type="button" id="mvAsk">${found ? "Read more reports" : "Show insiders’ trades"}</button>`;
    if (!found) {
      box.innerHTML = `<h2>Who inside the company bought or sold</h2><p>Directors and top managers must report their own trades to the SEC. Oracle reads the newest six reports at a time.</p><div>${ask}</div><p id="mvAsked" role="status"></p>`;
    } else {
      const rows = insiderTrades(found.rows, from), most = Math.max(1, ...rows.map(r => r.value || 0)), w = Math.max(280, $("#mvMain").clientWidth - 48), h = 190, days = f.days.filter(([day]) => day >= from), n = days.length;
      const prices = days.map(([, p]) => p), lo = Math.min(...prices), hi = Math.max(...prices), x = i => 16 + (w - 32) * i / (n - 1), y = p => 18 + (h - 52) * (hi - p) / (hi - lo || 1);
      const place = day => days.findLastIndex(([v]) => v <= day), name = r => r.side === "buy" ? "Bought" : "Sold", bought = rows.filter(r => r.side === "buy").length;
      const dots = n > 1 ? [...rows].sort((a, b) => (b.value || 0) - (a.value || 0)).map(r => { const i = place(r.day); return i < 0 ? "" : `<circle class="${r.side === "buy" ? "buy" : "calm"}" cx="${x(i)}" cy="${y(prices[i])}" r="${5 + 13 * Math.sqrt((r.value || 0) / most)}"><title>${esc(r.who)} ${name(r).toLowerCase()} ${num(r.shares, 0)} shares on ${date(r.day, true)}</title></circle>`; }).join("") : "";
      box.innerHTML = `<h2>Who inside the company bought or sold</h2><p>${rows.length ? `${bought} ${bought === 1 ? "purchase" : "purchases"} and ${rows.length - bought} ${rows.length - bought === 1 ? "sale" : "sales"} on the open market in this period, in the reports read so far.` : "No trade on the open market in this period, in the reports read so far."}</p>
        ${rows.length && n > 1 ? `<div class="mvPlot"><svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="The price with a dot for each trade. The same trades are in the table."><path class="market" d="${prices.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p).toFixed(1)}`).join("")}"/>${dots}<text x="16" y="${h - 6}">${date(days[0][0], true)}</text><text x="${w - 16}" y="${h - 6}" text-anchor="end">${date(days.at(-1)[0], true)}</text></svg></div>
        <div class="row mvKey"><span><i class="line market"></i>Price</span><span><i class="buy"></i>Bought</span><span><i class="calm"></i>Sold</span><span>A bigger dot is a bigger trade</span></div>
        <div class="scroll" tabindex="0" role="group" aria-label="Insiders’ trades">${table(["Day", "Who", "", "Shares", "Worth"], rows.slice(0, 30).map(r => [r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${date(r.day, true)} ↗</a>` : date(r.day, true), `${esc(r.who)}<br><small>${esc(r.role)}</small>`, `${name(r)}${r.plan ? "<br><small>Planned ahead</small>" : ""}`, num(r.shares, 0), r.value === null ? "Not given" : usd(r.value, 0)]))}</div>` : ""}
        <p><small>People sell for many reasons, such as taxes, a house or a plan set months before. Grants, options and gifts are left out. So are corrected reports.${found.unread ? ` ${found.unread} ${found.unread === 1 ? "report is" : "reports are"} not read yet.` : ""}${found.more ? " The SEC has older filings that Oracle does not show." : ""}</small></p>
        ${found.unread && !d.example ? `<div>${ask}</div>` : ""}<p id="mvAsked" role="status"></p>`;
    }
    const press = $("#mvAsk"), asked = $("#mvAsked");
    if (press) press.onclick = async () => {
      press.disabled = true;
      asked.textContent = "Asking the SEC…";
      let text = "";
      try {
        const before = d.insiders?.unread;
        d.insiders = await api("newsCompany", { cik: d.cik, optIn: true });
        if (before && before === d.insiders.unread) text = "Nothing new yet. Oracle asks the SEC about one company at most once a minute.";
      } catch (err) { text = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message; }
      if (!box.isConnected) return;
      inside(f, from);
      $("#mvAsked").textContent = text;
    };
  }

  // Both lines start at zero, so they share one scale.
  function chart(f, first, choose, whole) {
    const box = $("#mvChart"), w = Math.max(280, box.clientWidth), h = w < 560 ? 250 : 330, days = f.days.slice(first), n = days.length;
    if (n < 2) { box.innerHTML = "<p>There are no prices for this period.</p>"; return; }
    const own = days.map(([, p]) => 100 * (p / days[0][1] - 1)), all = f.base && f.base.slice(first).map((p, _, a) => 100 * (p / a[0] - 1));
    const lo = Math.min(...own, ...(all || [])), hi = Math.max(...own, ...(all || [])), step = [1, 2, 5, 10, 20, 50, 100, 200, 500].find(s => (hi - lo) / s <= 5) || 1000;
    const low = Math.floor((lo - step * 0.2) / step) * step, high = Math.ceil((hi + step * 0.2) / step) * step, left = 46, right = w - 12, top = 12, bottom = h - 28;
    const x = i => left + (right - left) * i / (n - 1), y = v => top + (bottom - top) * (high - v) / (high - low), path = s => s.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
    let marks = "", grid = "";
    for (let v = low; v <= high; v += step) grid += `<path class="${v ? "grid" : "zero"}" d="M${left} ${y(v)}H${right}"/><text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v)}%</text>`;
    const count = Math.min(n, w < 560 ? 3 : 6);
    for (let k = 0; k < count; k++) { const i = Math.round(k * (n - 1) / (count - 1)); grid += `<text x="${x(i)}" y="${h - 6}" text-anchor="${k ? k === count - 1 ? "end" : "middle" : "start"}">${new Date(days[i][0] + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" })}</text>`; }
    const rows = f.rows.filter(r => r.i >= first), picked = rows.find(r => r.i === m.at);
    for (const r of [...rows.filter(r => r !== picked), ...(picked ? [picked] : [])]) marks += `<circle class="${look(r)}${r === picked ? " on" : ""}" data-at="${r.i}" cx="${x(r.i - first)}" cy="${y(own[r.i - first])}" r="${r === picked ? 8 : r.big ? 6 : 4.5}"/>`;
    box.innerHTML = `<div class="mvPlot" tabindex="0" role="group" aria-label="Change since ${date(days[0][0], true)}. ${esc(m.data.name)} ${signed(own.at(-1))}${all ? `, the market ${signed(all.at(-1))}` : ""}. Use the left and right arrow keys to go through the ${rows.length} days with news.">
      <svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">${grid}${picked ? `<path class="stem" d="M${x(picked.i - first)} ${top}V${bottom}"/>` : ""}${all ? `<path class="market" d="${path(all)}"/>` : ""}<path class="own" d="${path(own)}"/>${marks}<path class="cross" d="" /></svg><div class="mvTip" hidden></div></div>`;
    const plot = box.firstElementChild, tip = plot.querySelector(".mvTip"), cross = plot.querySelector(".cross");
    const nearest = e => {
      const px = (e.clientX - plot.getBoundingClientRect().left) * w / plot.clientWidth, close = rows.map(r => [Math.abs(x(r.i - first) - px), r]).sort((a, b) => a[0] - b[0])[0];
      return close && close[0] <= 12 ? { i: close[1].i - first, r: close[1] } : { i: Math.max(0, Math.min(n - 1, Math.round((px - left) * (n - 1) / (right - left)))) };
    };
    plot.onpointermove = e => {
      const { i, r } = nearest(e);
      cross.setAttribute("d", `M${x(i)} ${top}V${bottom}`);
      tip.innerHTML = `<small>${date(days[i][0], true)}</small><div><i class="line"></i><b>${signed(own[i])}</b> ${whole ? "S&amp;P 500 fund" : "Stock"} · ${usd(days[i][1])}</div>${all ? `<div><i class="line market"></i><b>${signed(all[i])}</b> Market</div>` : ""}${r ? `<hr>${r.events.slice(0, 3).map(v => `<div>${esc(v.title)}</div>`).join("")}<div><b>${signed(r.beyond)}</b> that day${whole ? "" : " beyond the market"}</div>` : ""}`;
      tip.hidden = false;
      const side = x(i) * plot.clientWidth / w;
      tip.style.left = `${Math.max(0, Math.min(plot.clientWidth - tip.offsetWidth, side > plot.clientWidth / 2 ? side - tip.offsetWidth - 14 : side + 14))}px`;
      plot.style.cursor = r ? "pointer" : "";
    };
    plot.onpointerleave = () => { tip.hidden = true; cross.setAttribute("d", ""); };
    plot.onclick = e => { const { r } = nearest(e); if (r) choose(r.i); };
    plot.onkeydown = e => {
      const to = { ArrowLeft: -1, ArrowRight: 1 }[e.key], next = rows[rows.indexOf(picked) + to];
      if (!to) return;
      e.preventDefault();
      if (next) { choose(next.i); $("#mvChart .mvPlot").focus({ preventScroll: true }); }
    };
  }

  if (!m.data) m.data = movesExample();
  draw();
  if (!connected) return;
  (async () => {
    try { choice = await api("moves"); } catch (err) { if (view.isConnected) say(err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message, true); return; }
    if (!view.isConnected) return;
    pick();
    if (!choice.prices) say("This is an invented example. Real prices need the Linux desktop app and its Alpaca key.");
    else if (m.data.example) say("This is an invented example. Pick one above to see the real one. Alpaca then learns which stock you look at, and the SEC which company.");
  })();
}

if (typeof module !== "undefined") module.exports = { measureMoves, movesExample, moveCalendar, insiderTrades };
