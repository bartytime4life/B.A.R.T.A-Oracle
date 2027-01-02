"use strict";

// What Kalshi's traders expect, drawn for the owner. Fixed arithmetic, written down before any result was seen.
// Nothing is saved, no AI reads it, and no order follows from it.
const oddsMemory = { data: null, firsts: {}, pick: "", level: null };
const ODDS_WIDE = 0.15;   // A bid and an ask further apart than 15 cents say too little.
const ODDS_MONTH = 30 * 86400;
const ODDS_DAYS = 60, ODDS_MOVES = 30;  // Days together, and days the chance moved, before a comparison means anything
const ODDS_SURE = 2.58;   // About 1 in 100 by luck for each bar
// `bad` is the direction that usually comes with a downturn. `need` is the change in a month that counts.
const oddsSigns = [
  { key: "recession", name: "Chance of a recession this year", bad: 1, need: 3, unit: "points" },
  { key: "index", name: "S&P 500 at the end of the year", bad: -1, need: 2, unit: "%" },
  { key: "growth", name: "Next economic growth report", bad: -1, need: 0.3, unit: "points" },
  { key: "jobs", name: "Next unemployment report", bad: 1, need: 0.1, unit: "points" },
];
const oddsNext = [{ key: "prices", name: "Next inflation report" }, { key: "rates", name: "Next Federal Reserve decision" }];

// The middle of the best bid and ask, or null where they are too far apart. No bid is 0 and no ask is 1.
function oddsMiddle(bid, ask) {
  const b = bid ?? 0, a = ask ?? 1;
  return a - b > ODDS_WIDE + 1e-9 || a < b ? null : (a + b) / 2;
}
const oddsNow = row => oddsMiddle(row.bid === null ? null : row.bid / 10000, row.ask === null ? null : row.ask / 10000);
function oddsThen(row, at) {  // The last price by then, if it is not over a week older
  const found = row.past.filter(p => p[0] <= at).at(-1);
  return found && at - found[0] <= 7 * 86400 ? oddsMiddle(found[1], found[2]) : null;
}

// One event's contracts as a chance for each range, lowest first. Open ends are null. Null when the prices are too thin.
function oddsRanges(rows, price) {
  const kind = r => r.strike?.[0] || "", some = rows.filter(r => r.strike);
  let bins;
  if (some.length !== rows.length || rows.length < 2) return null;
  if (rows.some(r => kind(r) === "between")) {
    bins = rows.map(r => ({ low: kind(r).startsWith("less") ? null : r.strike[1], high: kind(r).startsWith("greater") ? null : r.strike[2], p: price(r) }))
      .sort((a, b) => (a.low ?? -Infinity) - (b.low ?? -Infinity));
    const total = bins.reduce((a, b) => a + (b.p ?? NaN), 0);
    if (!(total > 0.85 && total < 1.25)) return null;
    for (let i = 1; i < bins.length; i++) {  // 6,999.99 meets 7,000
      const a = bins[i - 1], b = bins[i], wide = (b.high ?? 2 * b.low - (a.low ?? b.low)) - b.low;
      if (a.high === null || b.low === null || Math.abs(b.low - a.high) > 0.02 * Math.abs(wide || 1)) return null;
      a.high = b.low;
    }
    bins.forEach(b => { b.p /= total; });
  } else if (rows.every(r => kind(r).startsWith("greater"))) {
    const steps = rows.map(r => ({ at: r.strike[1], p: price(r) })).filter(s => s.p !== null).sort((a, b) => a.at - b.at);
    if (steps.length < 2 || steps.some((s, i) => i && s.at === steps[i - 1].at)) return null;
    const groups = [];  // "Above 3" can't be likelier than "above 2". Neighbours that disagree share their average.
    for (const s of steps) {
      groups.push({ p: s.p, n: 1 });
      while (groups.length > 1 && groups.at(-1).p > groups.at(-2).p) {
        const b = groups.pop(), a = groups.pop();
        groups.push({ p: (a.p * a.n + b.p * b.n) / (a.n + b.n), n: a.n + b.n });
      }
    }
    const above = groups.flatMap(g => Array(g.n).fill(g.p));
    bins = [{ low: null, high: steps[0].at, p: 1 - above[0] }, ...steps.map((s, i) => ({ low: s.at, high: steps[i + 1]?.at ?? null, p: above[i] - (above[i + 1] ?? 0) }))];
  } else return null;
  return bins;
}
// The level with this much of the chance below it, or null when it lies in an open end.
function oddsLevel(bins, share) {
  let sum = 0;
  for (const b of bins) {
    if (sum + b.p >= share - 1e-12 && b.p > 0) return b.low === null || b.high === null ? null : b.low + (b.high - b.low) * (share - sum) / b.p;
    sum += b.p;
  }
  return null;
}
function oddsBelow(bins, level) {
  return bins.reduce((sum, b) => sum + (b.high !== null && b.high <= level ? b.p : b.low !== null && b.high !== null && b.low < level ? b.p * (level - b.low) / (b.high - b.low) : 0), 0);
}

// Each sign's change in a month, and whether it is large enough to lean one way.
function oddsLean(d) {
  const at = d.received - ODDS_MONTH;
  const signs = oddsSigns.map(s => {
    const from = d.signals[s.key], rows = from.rows, read = price => {
      if (s.key === "recession") { const p = rows.length === 1 ? price(rows[0]) : null; return p === null ? null : 100 * p; }
      const bins = oddsRanges(rows, price);
      return bins && oddsLevel(bins, 0.5);
    };
    const now = read(oddsNow), then = read(r => oddsThen(r, at));
    const change = now === null || then === null ? null : s.key === "index" ? 100 * (now / then - 1) : now - then;
    const way = change === null ? 0 : -s.bad * change / s.need;  // Above 0 is toward an upturn.
    return { ...s, now, then, change, way, lean: Math.abs(way) >= 1 - 1e-9 ? Math.sign(way) : 0,
      why: from.problem || (now === null ? "The prices are too thin to read." : then === null ? "There is no price from a month ago." : "") };
  });
  const read = signs.filter(s => s.change !== null), up = read.filter(s => s.lean > 0).length, down = read.filter(s => s.lean < 0).length;
  return { signs, read: read.length, up, down, lean: read.length < 3 ? null : up - down >= 2 ? 1 : down - up >= 2 ? -1 : 0 };
}

// The New York Fed's published formula: the chance of a recession twelve months on, from the gap between two Treasury yields.
function oddsBonds(gap) {
  const z = -0.5333 - 0.6330 * gap, x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + 0.3275911 * x);
  const tail = (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x) / 2;
  return 100 * (z < 0 ? tail : 1 - tail);
}

// Does the recession chance move before the stock does? Changes from one market close to the next, compared by rank.
function oddsFirst(d) {
  const days = [];
  let k = 0;
  for (const [day, price, close] of d.days) {
    while (k < d.odds.length && d.odds[k][0] <= close) k++;  // Only what was known when the stock market closed
    const last = d.odds[k - 1], chance = last && close - last[0] <= 3 * 86400 ? oddsMiddle(last[1], last[2]) : null;
    days.push({ day, price, chance: chance === null ? null : 100 * chance });
  }
  const moves = days.map((b, i) => { const a = days[i - 1]; return { chance: a && a.chance !== null && b.chance !== null ? b.chance - a.chance : null, stock: a?.price && b.price ? 100 * (b.price / a.price - 1) : null }; });
  const pairs = lag => moves.flatMap((m, i) => m.chance !== null && moves[i + lag] && moves[i + lag].stock !== null ? [[m.chance, moves[i + lag].stock]] : []);
  const bars = Array.from({ length: 11 }, (_, i) => { const p = pairs(i - 5), r = oddsRank(p), luck = ODDS_SURE / Math.sqrt(p.length || 1); return { lag: i - 5, n: p.length, r, luck, real: r !== null && Math.abs(r) > luck }; });
  const same = pairs(0), next = pairs(1), middle = list => { const s = [...list].sort((a, b) => a - b), m = s.length >> 1; return s.length ? s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2 : null; };
  const group = (list, way) => { const rows = list.filter(([c]) => Math.sign(c) === way).map(([, v]) => v); return { n: rows.length, middle: middle(rows) }; };
  return { bars, n: same.length, moved: same.filter(([c]) => c).length, enough: same.length >= ODDS_DAYS && same.filter(([c]) => c).length >= ODDS_MOVES,
    rose: [group(same, 1), group(next, 1)], fell: [group(same, -1), group(next, -1)] };
}
function oddsRank(pairs) {  // Spearman's rank correlation, ties sharing their place
  if (pairs.length < 3) return null;
  const place = values => {
    const order = values.map((v, i) => [v, i]).sort((a, b) => a[0] - b[0]), rank = [];
    for (let i = 0, j; i < order.length; i = j) { for (j = i; j < order.length && order[j][0] === order[i][0]; j++); for (let m = i; m < j; m++) rank[order[m][1]] = (i + j - 1) / 2; }
    return rank;
  };
  const a = place(pairs.map(p => p[0])), b = place(pairs.map(p => p[1])), mean = (pairs.length - 1) / 2;
  let top = 0, x = 0, y = 0;
  a.forEach((v, i) => { top += (v - mean) * (b[i] - mean); x += (v - mean) ** 2; y += (b[i] - mean) ** 2; });
  return x && y ? top / Math.sqrt(x * y) : null;
}

// Invented, so the page shows what it does before anybody is asked. It has the same shape as the real thing.
function oddsExample() {
  let seed = 11;
  const random = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; }, wave = () => random() + random() + random() - 1.5;
  const received = Date.parse("2027-02-10T18:00:00Z") / 1000, cent = p => Math.min(0.99, Math.max(0.01, Math.round(100 * p) / 100));
  const cdf = z => 1 / (1 + Math.exp(-1.7 * z));
  const row = (ticker, label, strike, now, then) => {
    const pair = p => [cent(p) - 0.01 || null, cent(p) + 0.01], [bid, ask] = pair(now), past = pair(then);
    return { ticker, label, strike, bid: bid === null ? null : Math.round(bid * 10000), ask: ask >= 1 ? null : Math.round(ask * 10000), past: [[received - ODDS_MONTH - 3600, ...past], [received - 3600, bid, ask]] };
  };
  const above = (name, strikes, [m1, s1], [m0, s0]) => strikes.map(k => row(`${name}-${k}`, `Above ${k}%`, ["greater", k, null], 1 - cdf((k - m1) / s1), 1 - cdf((k - m0) / s0)));
  const edges = [700, 750, 800, 850, 900, 950, 1000, 1050, 1100, 1150, 1200, 1250], share = (lo, hi, m, s) => (hi === null ? 1 : cdf((hi - m) / s)) - (lo === null ? 0 : cdf((lo - m) / s));
  const index = [[null, 700], ...edges.slice(0, -1).map((e, i) => [e, edges[i + 1]]), [1250, null]].map(([lo, hi], i) =>
    row(`INDEX-${i}`, lo === null ? "Below 700" : hi === null ? "1,250 or more" : `${lo} to ${hi}`, [lo === null ? "less" : hi === null ? "greater" : "between", lo, hi], share(lo, hi, 985, 105), share(lo, hi, 1020, 90)));
  const event = (rows, days) => ({ rows, problem: "", title: "", close: new Date(1000 * (received + days * 86400)).toISOString() });
  const odds = [], days = [], all = Array.from({ length: 170 }, () => wave()), day = new Date("2026-06-08T20:00:00Z");
  let chance = 0.18, price = 100;
  for (let i = 0; i < all.length; i++) {
    chance = Math.min(0.5, Math.max(0.08, chance + 0.016 * all[i]));
    price *= 1 + (-0.55 * all[i] + 1.1 * wave() + 0.04) / 100;
    const close = day.getTime() / 1000;
    odds.push([close - 3600, cent(chance) - 0.01, cent(chance) + 0.01]);
    days.push([day.toISOString().slice(0, 10), price, close]);
    do day.setUTCDate(day.getUTCDate() + 1); while (day.getUTCDay() % 6 === 0);
  }
  return { example: true, received, problem: "", bonds: { gap: 0.9, through: "2027-02-09" },
    signals: { recession: event([row("RECESSION", "Yes", null, 0.27, 0.19)], 330), index: event(index, 324), growth: event(above("GROWTH", [0, 0.5, 1, 1.5, 2, 2.5, 3], [1.5, 0.7], [1.9, 0.7]), 77),
      jobs: event(above("JOBS", [4, 4.1, 4.2, 4.3, 4.4, 4.5], [4.32, 0.1], [4.27, 0.1]), 23), prices: event(above("PRICES", [0, 0.1, 0.2, 0.3, 0.4], [0.24, 0.08], [0.24, 0.08]), 9), rates: event(above("RATES", [3, 3.25, 3.5, 3.75, 4], [3.42, 0.09], [3.4, 0.1]), 36) },
    first: { name: "an invented stock", odds, days } };
}

function oddsPage() {
  main.innerHTML = title("Market odds", "What Kalshi’s traders expect, and what it may mean for stocks", button("go:kalshi", "Kalshi markets"));
  main.insertAdjacentHTML("beforeend", `<div id="odds" class="stack"><section class="card stack" id="moAsk"></section><section class="card stack" id="moLean"></section><div id="moNext"></div>
    <section class="card stack" id="moCurve"></section><section class="card stack" id="moBonds"></section><section class="card stack" id="moFirst"></section></div>`);
  const view = $("#odds"), m = oddsMemory, sample = oddsExample(), words = err => err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
  const data = () => m.data || sample, mark = () => m.data ? "Kalshi’s prices" : "Invented example", signed = (x, n, unit) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${num(Math.abs(x), n)}${unit === "%" ? "%" : ` ${unit}`}`;
  const when = iso => new Date(iso).toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "America/New_York" });
  let busy = false, said = "", bad = false, choice = null, firstSaid = "", width = 0;

  function ask() {
    $("#moAsk").innerHTML = `<div class="split"><div><p class="eyebrow">${m.data ? `Read ${clock(m.data.received)}` : "Invented example"}</p><h2>${m.data ? "These are today’s odds" : "See it with real odds"}</h2></div>
      ${connected ? `<button type="button" id="moLoad" class="${m.data ? "" : "primary"}" ${busy ? "disabled" : ""}>${m.data ? "Ask again" : "Ask Kalshi now"}</button>` : ""}</div>
      <p>${connected ? "One press reads six public Kalshi markets and the Treasury’s yields. No key is used." : "Open Oracle’s local app to read real odds."} Kalshi limits its data to your own trading there, so Oracle saves none of it, shows it to no AI and bases no order on it.</p>
      <p id="moSaid" role="status" class="${bad ? "red" : ""}">${esc(said || (m.data?.problem ? `Past prices are missing. ${m.data.problem}` : ""))}</p>`;
    if ($("#moLoad")) $("#moLoad").onclick = async () => {
      busy = true; bad = false; said = "Asking Kalshi…"; ask();
      try { m.data = await api("oddsLoad", { optIn: true }); m.level = null; m.firsts = {}; said = ""; } catch (err) { said = words(err); bad = true; }
      busy = false;
      if (view.isConnected) { if (bad) ask(); else all(); }
    };
  }

  function lean() {
    const f = oddsLean(data()), most = Math.max(2, ...f.signs.map(s => Math.min(4, Math.abs(s.way))));
    const value = (s, v) => v === null ? "—" : s.key === "index" ? num(v, 0) : `${num(v, s.key === "recession" ? 0 : 2)}%`;
    const head = f.lean === null ? "Too few signs to read" : f.lean < 0 ? "The odds lean toward a downturn" : f.lean > 0 ? "The odds lean toward an upturn" : "The odds lean neither way";
    $("#moLean").innerHTML = `<div><p class="eyebrow">${mark()} · change in 30 days</p><h2 id="moHead">${head}</h2></div>
      <p>${f.read} of 4 signs could be read. Pointing down: ${f.down}. Pointing up: ${f.up}. It takes two more on one side than the other to call a lean.</p>
      <div class="row mvKey"><span><i class="down"></i>Toward a downturn</span><span><i class="up"></i>Toward an upturn</span><span><i class="luckKey"></i>Too small to count</span></div>
      <div class="moRows">${f.signs.map(s => `<div><span class="mvName"><b>${esc(s.name)}</b><small>${s.now === null ? esc(s.why) : `${value(s, s.now)} now${s.change === null ? `. ${esc(s.why)}` : `, ${value(s, s.then)} a month ago`}`}</small></span>
        <span class="mvBar" aria-hidden="true"><i class="band" style="left:${50 - 48 / most}%;width:${96 / most}%"></i><i class="zero"></i>${s.change === null ? "" : `<i class="bar ${s.lean < 0 ? "down" : s.lean > 0 ? "up" : ""}" style="${s.way < 0 ? "right" : "left"}:50%;width:${48 * Math.min(4, Math.abs(s.way)) / most}%"></i>`}</span>
        <span class="mvValue">${s.change === null ? "—" : signed(s.change, s.key === "jobs" || s.key === "growth" ? 2 : 1, s.unit)}</span></div>`).join("")}</div>
      <p><small>A sign counts from 3 points for a recession, 2% for the S&amp;P 500, 0.3 points for growth and 0.1 for unemployment. These limits are a judgment. They have not been tested, and stock prices often know the same things already. Inflation and interest rates are left out, because the same news can push stocks either way.</small></p>`;
  }

  function next() {
    $("#moNext").innerHTML = oddsNext.map(s => {
      const from = data().signals[s.key], bins = from.rows.length ? oddsRanges(from.rows, oddsNow) : null, best = bins?.reduce((a, b) => b.p > a.p ? b : a), n = s.key === "rates" ? 2 : 1;
      const range = b => b.low === null ? `${num(b.high, n)}% or less` : b.high === null ? `More than ${num(b.low, n)}%` : `Above ${num(b.low, n)}%, up to ${num(b.high, n)}%`;
      return `<article class="card"><small>${m.data ? "" : "Invented example · "}${s.name}${from.close ? ` · by ${when(from.close)}` : ""}</small><strong>${best ? range(best) : "Not readable"}</strong><p>${best ? `Most likely, at ${num(100 * best.p, 0)}%. ${best.p < 0.5 ? "Traders are split, so either result can surprise." : "Anything else would be a surprise."}` : esc(from.problem || "The prices are too thin to read.")}</p></article>`;
    }).join("");
  }

  function curve() {
    const d = data(), box = $("#moCurve"), from = d.signals.index, bins = from.rows.length ? oddsRanges(from.rows, oddsNow) : null;
    if (!bins || bins.length < 4) { box.innerHTML = `<h2>Where the S&amp;P 500 may end the year</h2><p>${esc(from.problem || "The prices are too thin to read.")}</p>`; return; }
    const then = oddsRanges(from.rows, r => oddsThen(r, d.received - ODDS_MONTH)), low = bins[1].low, high = bins.at(-2).high, step = [1, 2, 5, 10, 25, 50, 100].find(v => v >= (high - low) / 150) || 100, mid = oddsLevel(bins, 0.5), from10 = oddsLevel(bins, 0.1), to90 = oddsLevel(bins, 0.9);
    const level = Math.min(high, Math.max(low, m.level ?? low + Math.round(((from10 ?? low) - low) / step) * step));
    box.innerHTML = `<div><p class="eyebrow">${mark()}</p><h2 id="moBelow"></h2></div>
      <p>${mid === null ? "" : `The middle of the odds is ${num(mid, 0)}. `}${from10 === null || to90 === null ? "" : `Eight times in ten it would end between ${num(from10, 0)} and ${num(to90, 0)}, if these odds are right.`}</p>
      <div class="stControls"><label><span>Move the level <output id="moLevel"></output></span><input type="range" id="moRange" min="${low}" max="${high}" step="${step}" value="${level}"></label></div>
      <div id="moChart"></div>
      <div class="row mvKey"><span><i class="down"></i>Ends below your level</span><span><i class="up"></i>Ends above it</span>${then ? '<span><i class="line moThen"></i>A month ago</span>' : ""}</div>
      <p><small>Each bar is one Kalshi range. Very cheap contracts have paid less than their price promised, so the far ends may be overstated. Prices also hold what people pay for protection, not only what they expect.</small></p>
      <details><summary>The same numbers in a table</summary>${table(["Range", "Chance now", "A month ago"], bins.map((b, i) => [b.low === null ? `Below ${num(b.high, 0)}` : b.high === null ? `${num(b.low, 0)} or more` : `${num(b.low, 0)} to ${num(b.high, 0)}`, `${num(100 * b.p, 0)}%`, then?.length === bins.length ? `${num(100 * then[i].p, 0)}%` : "—"]))}</details>`;
    const draw = () => {
      const at = Number($("#moRange").value), host = $("#moChart"), w = Math.max(280, host.clientWidth), h = w < 560 ? 240 : 290, left = 38, right = w - 8, top = 14, bottom = h - 30;
      const wide = (right - left) / bins.length, most = Math.ceil(20 * Math.max(...bins.map(b => b.p), ...(then || []).map(b => b.p))) / 20, y = p => bottom - (bottom - top) * p / most;
      $("#moLevel").textContent = num(at, 0);
      $("#moBelow").textContent = `${num(100 * oddsBelow(bins, at), 0)}% chance the S&P 500 ends the year below ${num(at, 0)}`;
      let svg = "";
      for (let v = 0; v <= most + 1e-9; v += most > 0.25 ? 0.1 : 0.05) svg += `<path class="grid" d="M${left} ${y(v)}H${right}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${num(100 * v, 0)}%</text>`;
      bins.forEach((b, i) => {
        const x = left + i * wide + 1.5, across = wide - 3, part = b.low === null ? 1 : b.high === null ? 0 : Math.min(1, Math.max(0, (at - b.low) / (b.high - b.low)));
        for (const [cl, x0, size] of [["down", x, across * part], ["up", x + across * part, across * (1 - part)]]) if (size > 0) svg += `<rect class="${cl}" x="${x0}" y="${y(b.p)}" width="${size}" height="${bottom - y(b.p)}"/>`;
        if (then?.length === bins.length) svg += `<path class="market moThen" d="M${x - 1.5} ${y(then[i].p)}h${wide}"/>`;
        if (b.low !== null && i % Math.ceil(56 / wide) === 1 % Math.ceil(56 / wide)) svg += `<text x="${x - 1.5}" y="${h - 9}" text-anchor="middle">${num(b.low, 0)}</text>`;
      });
      const k = bins.findIndex(b => b.low !== null && b.high !== null && at <= b.high), line = left + (k + (at - bins[k].low) / (bins[k].high - bins[k].low)) * wide;
      host.innerHTML = `<div class="mvPlot"><svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="Chance for each range of the S&amp;P 500 at the end of the year">${svg}<path class="moEdge" d="M${line} ${top - 8}V${bottom}"/></svg><div class="mvTip" hidden></div></div>`;
      const plot = host.firstElementChild, tip = plot.querySelector(".mvTip");
      plot.onpointermove = e => {
        const i = Math.floor(((e.clientX - plot.getBoundingClientRect().left) * w / plot.clientWidth - left) / wide), b = bins[i];
        tip.hidden = !b;
        if (!b) return;
        tip.innerHTML = `<small>${b.low === null ? `Below ${num(b.high, 0)}` : b.high === null ? `${num(b.low, 0)} or more` : `${num(b.low, 0)} to ${num(b.high, 0)}`}</small><div><b>${num(100 * b.p, 0)}%</b> now</div>${then?.length === bins.length ? `<div><b>${num(100 * then[i].p, 0)}%</b> a month ago</div>` : ""}`;
        const side = (left + (i + 0.5) * wide) * plot.clientWidth / w;
        tip.style.left = `${Math.max(0, Math.min(plot.clientWidth - tip.offsetWidth, side > plot.clientWidth / 2 ? side - tip.offsetWidth - 14 : side + 14))}px`;
      };
      plot.onpointerleave = () => { tip.hidden = true; };
    };
    $("#moRange").oninput = e => { m.level = Number(e.target.value); draw(); };
    draw();
  }

  function bonds() {
    const d = data(), rec = oddsLean(d).signs[0].now, b = d.bonds, model = b && oddsBonds(b.gap), gap = rec === null || !b ? null : rec - model;
    const row = (name, v, cl, note) => `<div><span class="mvName"><b>${name}</b><small>${note}</small></span><span class="stShare ${cl}" aria-hidden="true"><i style="width:${v ?? 0}%"></i></span><b>${v === null ? "—" : `${num(v, 0)}%`}</b></div>`;
    $("#moBonds").innerHTML = `<div><p class="eyebrow">${m.data ? "A second opinion on a recession" : "A second opinion · invented example"}</p><h2>${gap === null ? "One of the two could not be read" : Math.abs(gap) < 10 ? "Kalshi and the bond market roughly agree" : gap > 0 ? "Kalshi is more worried than the bond market" : "The bond market is more worried than Kalshi"}</h2></div>
      <div class="stHeld">${row("Kalshi", rec, "", "A recession this year, by its own rules")}${row("Bond market", b ? model : null, "moBond", b ? `A recession twelve months on. Ten-year yields are ${num(Math.abs(b.gap), 2)} points ${b.gap < 0 ? "below" : "above"} three-month yields` : "The Treasury’s yields could not be read")}</div>
      <p><small>The second number is the <a href="https://www.newyorkfed.org/medialibrary/media/research/capital_markets/Prob_Rec.pdf" target="_blank" rel="noopener noreferrer">New York Fed’s formula</a> with the Treasury’s own yields, so it can differ a little from theirs. The two ask slightly different questions. A gap is a reason to look closer, not proof that one is wrong.</small></p>`;
  }

  function first() {
    const real = m.firsts[m.pick], d = real || sample.first, f = oddsFirst(d), name = esc(real ? d.name : "an invented stock"), lead = f.bars.filter(b => b.lag > 0 && b.real), late = f.bars.filter(b => b.lag < 0 && b.real), same = f.bars[5].real;
    const head = !f.enough ? "Too few days to tell" : lead.length ? "Kalshi moved first, at least in this stretch" : late.length ? "The stock moved first, not Kalshi" : same ? "They moved on the same day, so Kalshi gave no head start" : "No link that luck could not explain";
    const percent = g => g.middle === null ? "—" : `${Math.abs(g.middle) < 0.005 ? "" : g.middle > 0 ? "+" : "−"}${num(Math.abs(g.middle), 2)}%`;
    const item = (cik, text) => `<button type="button" data-cik="${esc(cik)}" aria-pressed="${Boolean(real) && m.pick === cik}" ${busy ? "disabled" : ""}>${esc(text)}</button>`;
    $("#moFirst").innerHTML = `<div><p class="eyebrow">${real ? `Recession odds and ${name}` : "Does Kalshi move before a stock? · invented example"}</p><h2 id="moVerdict">${head}</h2></div>
      ${choice?.prices ? `<div class="row" role="group" aria-label="What to compare"><div class="segment">${item("", "The whole market")}${choice.companies.map(c => item(c.cik, c.ticker)).join("")}</div></div>` : connected && choice ? "<p>Real stock prices need the Linux desktop app and its Alpaca key.</p>" : ""}
      <p id="moFirstSaid" role="status">${esc(firstSaid)}</p>
      <p>Each bar compares the daily change in Kalshi’s recession chance with the change in ${real ? name : "the stock"}, on ${num(f.n, 0)} trading days. Bars right of the middle would mean Kalshi moved first.</p>
      <div id="moLags"></div>
      <div class="row mvKey"><span><i class="down"></i>Recession chance up, stock down</span><span><i class="up"></i>Both the same way</span><span><i class="luckKey"></i>What luck alone often gives</span></div>
      ${table(["When the recession chance", "Days", "Stock that day", "Stock the day after"], [["rose", num(f.rose[0].n, 0), percent(f.rose[0]), percent(f.rose[1])], ["fell", num(f.fell[0].n, 0), percent(f.fell[0]), percent(f.fell[1])]])}
      <p><small>The table shows the middle change. One stretch of under a year can’t prove a pattern, and trying many stocks will turn up one by luck. Costs are not counted.</small></p>`;
    $("#moFirst").querySelectorAll("[data-cik]").forEach(el => { el.onclick = async () => {
      const cik = el.dataset.cik;
      if (m.firsts[cik]) { m.pick = cik; firstSaid = ""; first(); return; }
      busy = true; firstSaid = "Reading past prices…"; first();
      try { m.firsts[cik] = await api("oddsFirst", { cik, optIn: true }); m.pick = cik; firstSaid = ""; } catch (err) { firstSaid = words(err); }
      busy = false;
      if (view.isConnected) { first(); ask(); $(`#moFirst [data-cik="${CSS.escape(cik)}"]`)?.focus({ preventScroll: true }); }
    }; });
    const host = $("#moLags"), w = Math.max(280, host.clientWidth), h = 230, left = 40, right = w - 8, top = 12, bottom = h - 44, wide = (right - left) / 11;
    const luck = Math.min(1, Math.max(...f.bars.map(b => b.luck))), up = 1.08 * Math.max(0.2, luck, ...f.bars.map(b => b.r ?? 0)), down = 1.08 * Math.max(0.2, luck, ...f.bars.map(b => -(b.r ?? 0))), y = v => top + (bottom - top) * (up - v) / (up + down), zero = y(0);
    let svg = `<rect class="moLuck" x="${left}" y="${y(luck)}" width="${right - left}" height="${y(-luck) - y(luck)}"/><path class="zero" d="M${left} ${zero}H${right}"/><text x="${left - 6}" y="${zero + 4}" text-anchor="end">0</text>`;
    for (const v of [-0.8, -0.6, -0.4, -0.2, 0.2, 0.4, 0.6, 0.8]) if (v < up && -v < down) svg += `<path class="grid" d="M${left} ${y(v)}H${right}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${num(v, 1).replace("-", "−")}</text>`;
    f.bars.forEach((b, i) => {
      const x = left + (i + 0.5) * wide, size = Math.min(34, wide - 6);
      if (b.r !== null) svg += `<rect class="${!b.real ? "moCalm" : b.r < 0 ? "down" : "up"}" x="${x - size / 2}" y="${Math.min(zero, y(b.r))}" width="${size}" height="${Math.max(1, Math.abs(y(b.r) - zero))}"/>`;
      svg += `<text x="${x}" y="${bottom + 18}" text-anchor="middle">${b.lag ? `${b.lag > 0 ? "+" : "−"}${Math.abs(b.lag)}` : w < 560 ? "0" : "Same day"}</text>`;
    });
    svg += `<text x="${left}" y="${h - 6}">${w < 560 ? "Stock first" : "Days the stock moved first"}</text><text x="${right}" y="${h - 6}" text-anchor="end">${w < 560 ? "Kalshi first" : "Days Kalshi moved first"}</text>`;
    host.innerHTML = `<div class="mvPlot"><svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="${head}">${svg}</svg></div><details><summary>The same numbers in a table</summary>${table(["Days between them", "Link, from −1 to 1", "Luck often gives up to", "Days compared"], f.bars.map(b => [b.lag === 0 ? "Same day" : `${Math.abs(b.lag)}, ${b.lag > 0 ? "Kalshi" : "stock"} first`, b.r === null ? "—" : num(b.r, 2), num(b.luck, 2), num(b.n, 0)]))}</details>`;
  }

  function all() { ask(); lean(); next(); curve(); bonds(); first(); }
  all();
  const watch = new ResizeObserver(() => {
    if (!view.isConnected) return watch.disconnect();
    if (view.clientWidth === width) return;
    const start = !width;
    width = view.clientWidth;
    if (!start) { curve(); first(); }
  });
  watch.observe(view);
  if (connected) api("odds").then(d => { choice = d; if (view.isConnected) first(); }).catch(() => {});  // The pictures need no list.
}

if (typeof module !== "undefined") module.exports = { oddsMiddle, oddsNow, oddsRanges, oddsLevel, oddsBelow, oddsLean, oddsBonds, oddsFirst, oddsRank, oddsExample };
