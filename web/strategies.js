"use strict";

// Simple automatic strategies, each sized to the largest fall the owner could accept.
// The numbers are the finished allocation study's, 1928 to 2015. Nothing here forecasts, and nothing is ordered without the owner.
const strategyList = [
  { key: "Steady", rule: "Equity", name: "Steady mix", does: "Keeps the same share in stocks and the rest in cash, and sets it back every month.", steps: ["Pick one share for stocks", "Check it once a month", "Trade back to that share"] },
  { key: "Trend", rule: "Trend", name: "Trend follower", does: "Holds stocks while they are above their average of the last ten months. Otherwise it waits in cash.", steps: ["Take ten month-end prices", "Is the last one above their average?", "Yes, stocks. No, cash"] },
  { key: "Momentum", rule: "Momentum", name: "Last year’s winner", does: "Holds whichever did better over twelve months, stocks or cash.", steps: ["Add up twelve months of stocks", "Compare with twelve months of cash", "Hold the winner"] },
  { key: "Volatility", rule: "Volatility", name: "Calm seeker", does: "Holds fewer stocks when their price swings a lot, and more when it is calm.", steps: ["Measure a year of price swings", "Aim for swings of 10% a year", "Wilder market, fewer stocks"] },
  { key: "Blend", rule: "Blend", name: "Half and half", does: "Half follows the trend and half seeks calm.", steps: ["Ask the trend follower", "Ask the calm seeker", "Hold the average of both"] },
];
const strategyPeriods = { "1928-1969": "1928 to 1969", "1970-1999": "1970 to 1999", "2000-2015": "2000 to 2015" };
const STRATEGY_ALL = "1928-2015";  // Sizes always come from the whole record, so nobody can pick a kind period.
const strategyMemory = { limit: null, pick: "Steady", today: null };

// The share of the money that could follow a strategy with its worst fall still inside the limit, in hindsight.
// A mix with cash is a little better than this on both counts wherever the study measured one, so the estimate errs on the careful side.
function strategySize(run, cash, limit) {
  const fall = -run.drawdown, share = fall <= limit ? 1 : Math.log(1 - limit) / Math.log(1 - fall);
  return { share, growth: cash.cagr + share * (run.cagr - cash.cagr), fall: 1 - (1 - fall) ** share };
}

function strategySizes(study, period, limit) {
  const runs = study.runs[`${period}-10`];
  return strategyList.map(s => ({ ...s, run: runs[s.rule], ...strategySize(runs[s.rule], runs.Bills, limit) }));
}

// Each period on its own: what a rule added to the steady mix when both were sized to the same worst fall.
function strategyHeld(study, key, limit) {
  return Object.keys(strategyPeriods).map(period => {
    const rows = strategySizes(study, period, limit);
    return { period, gap: 100 * (rows.find(r => r.key === key).growth - rows[0].growth) };
  });
}

// The one order that would bring the US stock fund to the share a strategy asks for. Money is in cents.
function strategyOrder(s, share) {
  const quote = s.quotes.us, have = s.positions.find(p => p.fund === "us") || { shares: 0, value: 0 }, gap = s.equity * share - have.value;
  if (!quote) return null;
  const buy = gap > 0, price = buy ? quote.ask : quote.bid, most = buy ? Math.floor(Math.min(s.limits.order, Math.max(0, s.cash - s.limits.reserve)) / price) : have.shares;
  const wanted = Math.floor(Math.abs(gap) / price), shares = Math.min(wanted, most);
  return { side: buy ? "buy" : "sell", shares, limit: price, now: have.value / s.equity, part: shares < wanted };
}

function strategyPage() {
  const study = globalThis.EquitAI.allocation, m = strategyMemory, desktop = connected && document.body.dataset.kalshiBalance === "yes";
  main.innerHTML = title("Strategies", "Simple rules that invest by themselves, sized to the fall you could accept");
  main.insertAdjacentHTML("beforeend", '<div id="strategies" class="stack"><section class="card stack" id="stMap"></section><div id="stCards"></div><section class="card stack" id="stOne"></section><section class="card stack" id="stToday"></section></div>');
  const view = $("#strategies"), per = (x, n = 1) => `${x < 0 ? "−" : ""}${num(Math.abs(100 * x), n)}%`;
  const names = m => new Date(Date.UTC(Math.floor(m / 100), m % 100 - 1, 15)).toLocaleDateString("en-US", { month: "long", year: "numeric", timeZone: "UTC" });
  const words = err => err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
  let account = null, said = "", bad = false, busy = false;
  const limit = () => (m.limit ?? 30) / 100, rows = () => strategySizes(study, STRATEGY_ALL, limit()), picked = () => rows().find(r => r.key === m.pick);

  // The map: every line starts at cash. Further right means a deeper worst fall, further up means more growth.
  function map() {
    const list = rows(), steady = list[0], top = Math.max(...list.map(r => r.growth)), best = list.find(r => r.growth === top);
    $("#stMap").innerHTML = `<div><p class="eyebrow">Oracle’s suggestion · pretend money</p><h2 id="stHead"></h2></div><p id="stWhy"></p>
      <div class="stControls"><label><span>Largest fall you could accept <output id="stLimit"></output></span><input type="range" id="stRange" min="5" max="60" step="1" value="${100 * limit()}"></label></div>
      <div id="stChart"></div>
      <div class="row mvKey"><span><i class="stPick"></i>Chosen strategy at your limit</span><span><i class="calm"></i>The others at your limit</span><span><i class="line market"></i>More of your money follows it, left to right</span></div>
      <p><small>Hindsight, not a forecast. US stocks and Treasury bills from 1928 to 2015, after trading costs of 0.1% and before taxes. The study stops there, and a future fall can be deeper than any of these. Shares below all your money are careful estimates: the mixes the study did measure were a little better. These shares are smaller than in Oracle’s plain mix, which plans for a 55% fall in US stocks instead of the worst on record.</small></p>
      <details><summary>The same numbers in a table</summary><div id="stTable"></div></details>`;
    $("#stRange").oninput = e => { m.limit = Number(e.target.value); refresh(); };
  }

  function refresh() {
    const list = rows(), steady = list[0], best = list.reduce((a, b) => b.growth > a.growth ? b : a);
    $("#stLimit").textContent = `${num(100 * limit(), 0)}%`;
    $("#stHead").textContent = `Steady mix, about ${num(100 * steady.share, 0)}% in stocks`;
    $("#stWhy").innerHTML = `From 1928 to 2015 its worst fall would have stayed within your ${num(100 * limit(), 0)}%. ${best === steady ? "No rule that trades did better here."
      : `<b>${best.name}</b> looks better on this picture, but no rule that trades has passed all its checks, so Oracle does not suggest one yet.`}`;
    $("#stTable").innerHTML = table(["Strategy", "Share of your money", "Growth a year", "Worst fall", "All your money: growth", "All your money: worst fall"],
      list.map(r => [r.name, per(r.share, 0), per(r.growth), per(r.fall, 0), per(r.run.cagr), per(-r.run.drawdown, 0)]));
    chart(list); cards(list, best); one(); today();
  }

  function chart(list) {
    const box = $("#stChart"), w = Math.max(280, box.clientWidth), h = w < 560 ? 330 : 400, left = 46, right = w - 14, top = 16, bottom = h - 44;
    const cash = study.runs[`${STRATEGY_ALL}-10`].Bills, far = Math.min(1, Math.ceil(Math.max(0.6, ...list.map(r => -r.run.drawdown)) * 10 + 0.3) / 10);
    const low = Math.floor(100 * cash.cagr) / 100, high = Math.ceil(100 * Math.max(...list.map(r => r.run.cagr)) + 0.2) / 100, x = v => left + (right - left) * v / far, y = v => top + (bottom - top) * (high - v) / (high - low);
    let svg = `<rect class="stOver" x="${x(limit())}" y="${top}" width="${Math.max(0, right - x(limit()))}" height="${bottom - top}"/>`;
    const step = high - low > 0.075 ? 0.02 : 0.01;
    for (let v = low; v < high + 1e-9; v += step) svg += `<path class="grid" d="M${left} ${y(v)}H${right}"/><text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${num(100 * v, 0)}%</text>`;
    for (let v = 0; v <= far + 1e-9; v += 0.1 * (w < 560 ? 2 : 1)) svg += `<text x="${x(v)}" y="${bottom + 18}" text-anchor="middle">${num(100 * v, 0)}%</text>`;
    svg += `<text x="${left}" y="${h - 6}">Worst fall</text><text x="${left + 4}" y="${top + 12}">Growth a year</text>`;
    const line = r => Array.from({ length: 41 }, (_, i) => { const p = i / 40, fall = 1 - (1 + r.run.drawdown) ** p; return `${i ? "L" : "M"}${x(fall).toFixed(1)},${y(cash.cagr + p * (r.run.cagr - cash.cagr)).toFixed(1)}`; }).join("");
    const sorted = [...list].sort((a, b) => (a.key === m.pick) - (b.key === m.pick));
    for (const r of sorted) svg += `<path class="${r.key === m.pick ? "stLine on" : "stLine"}" d="${line(r)}"/><circle class="stEnd${r.key === m.pick ? " on" : ""}" cx="${x(-r.run.drawdown)}" cy="${y(r.run.cagr)}" r="3.5"/>`;
    // Names stand at the ends of the lines, moved apart where two would touch.
    const tags = list.map(r => { const ex = x(-r.run.drawdown), before = ex > right - 110; return { r, before, tx: ex + (before ? -9 : 9), ty: y(r.run.cagr) + (before ? -9 : 4) }; }).sort((a, b) => a.ty - b.ty);
    tags.forEach((t, i) => { for (const o of tags.slice(0, i)) if (Math.abs(t.tx - o.tx) < 120 && t.ty - o.ty < 15) t.ty = o.ty + 15; });
    svg += tags.map(t => `<text class="stName${t.r.key === m.pick ? " on" : ""}" x="${t.tx}" y="${t.ty}" text-anchor="${t.before ? "end" : "start"}">${t.r.name}</text>`).join("");
    svg += `<path class="stEdge" d="M${x(limit())} ${top}V${bottom}"/><text class="stEdgeName" x="${x(limit()) + 7}" y="${bottom - 8}">Your limit, ${num(100 * limit(), 0)}%</text>`;
    svg += sorted.map(r => `<circle class="stDot${r.key === m.pick ? " on" : ""}" data-key="${r.key}" cx="${x(r.fall)}" cy="${y(r.growth)}" r="${r.key === m.pick ? 8 : 6}"/>`).join("");
    box.innerHTML = `<div class="mvPlot" tabindex="0" role="group" aria-label="Worst fall against growth for five strategies. Use the left and right arrow keys to choose one."><svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">${svg}</svg><div class="mvTip" hidden></div></div>`;
    const plot = box.firstElementChild, tip = plot.querySelector(".mvTip");
    const near = e => {
      const at = plot.getBoundingClientRect(), k = w / plot.clientWidth, px = (e.clientX - at.left) * k, py = (e.clientY - at.top) * k;
      return list.flatMap(r => Array.from({ length: 21 }, (_, i) => [r, x(1 - (1 + r.run.drawdown) ** (i / 20)), y(cash.cagr + i / 20 * (r.run.cagr - cash.cagr))]))
        .map(([r, a, b]) => [r, Math.hypot(a - px, b - py), a, b]).sort((a, b) => a[1] - b[1])[0];
    };
    plot.onpointermove = e => {
      const [r, away, px] = near(e);
      tip.hidden = away > 26;
      plot.style.cursor = away > 26 ? "" : "pointer";
      if (tip.hidden) return;
      tip.innerHTML = `<b>${r.name}</b><div>At your limit · ${per(r.share, 0)} of your money, ${per(r.growth)} a year</div><div>All your money · ${per(r.run.cagr)} a year, worst fall ${per(-r.run.drawdown, 0)}</div>`;
      const side = px * plot.clientWidth / w;
      tip.style.left = `${Math.max(0, Math.min(plot.clientWidth - tip.offsetWidth, side > plot.clientWidth / 2 ? side - tip.offsetWidth - 14 : side + 14))}px`;
    };
    plot.onpointerleave = () => { tip.hidden = true; };
    plot.onclick = e => { const [r, away] = near(e); if (away <= 26) pick(r.key); };
    plot.onkeydown = e => {
      const to = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (!to) return;
      e.preventDefault();
      pick(strategyList[(strategyList.findIndex(s => s.key === m.pick) + to + strategyList.length) % strategyList.length].key);
      $("#stChart .mvPlot").focus({ preventScroll: true });
    };
  }

  function pick(key) { m.pick = key; said = ""; refresh(); }

  function cards(list, best) {
    $("#stCards").innerHTML = list.map(r => `<button type="button" class="card" data-key="${r.key}" aria-pressed="${r.key === m.pick}">
      <span class="split"><b>${r.name}</b>${r.key === "Steady" ? tag("Suggested", "glow") : r === best ? tag("Best in hindsight", "gold") : ""}</span><span class="stDoes">${r.does}</span>
      <span class="stShare" aria-hidden="true"><i style="width:${100 * r.share}%"></i></span><span><strong>${per(r.share, 0)}</strong> of your money fits your limit</span><span><strong>${per(r.growth)}</strong> growth a year, in hindsight</span></button>`).join("");
    $("#stCards").querySelectorAll("button").forEach(el => { el.onclick = () => { const key = el.dataset.key; pick(key); $(`#stCards [data-key="${key}"]`).focus({ preventScroll: true }); }; });
  }

  function one() {
    const r = picked(), passed = Object.values(study.gates).filter(Boolean).length, steady = r.key === "Steady", held = steady ? [] : strategyHeld(study, r.key, limit()), most = Math.max(1, ...held.map(v => Math.abs(v.gap)));
    $("#stOne").innerHTML = `<div class="split"><h2>${r.name}</h2>${steady ? tag("Makes no forecast", "glow") : r.key === "Trend" ? tag(`Passed ${passed} of ${Object.keys(study.gates).length} checks`, "gold") : tag("Not tested on its own", "gold")}</div>
      <ol class="stSteps">${r.steps.map(s => `<li>${s}</li>`).join("")}</ol>
      <div class="mvFacts"><div><small>Worst fall, all your money in it</small><strong>${per(-r.run.drawdown, 0)}</strong></div><div><small>Longest wait to get back even</small><strong>${num(r.run.underwater / 12, 0)} ${Math.round(r.run.underwater / 12) === 1 ? "year" : "years"}</strong></div>
        <div><small>Growth a year after inflation</small><strong>${per(r.run.real)}</strong></div><div><small>Traded each year</small><strong>${per(r.run.turnover, 0)}</strong></div></div>
      ${steady ? "<p>It needs no proof that a signal works, because it uses none. Most of its result comes from how much is in stocks. That makes it the fair thing to beat.</p>" : `<h3>Did it hold up?</h3><p>What it added each year to a steady mix with about the same worst fall, in three separate periods.</p>
        <div class="stHeld">${held.map(v => `<div><span>${strategyPeriods[v.period]}</span><span class="mvBar" aria-hidden="true"><i class="zero"></i><i class="bar ${v.gap < 0 ? "down" : "up"}" style="${v.gap < 0 ? "right" : "left"}:50%;width:${48 * Math.abs(v.gap) / most}%"></i></span><b>${v.gap > 0 ? "+" : v.gap < 0 ? "−" : ""}${num(Math.abs(v.gap), 1)} points</b></div>`).join("")}</div>
        <p><small>${r.key === "Trend" ? "This is the one rule the study tested. Against a mix with the same average share of stocks it did worse from 1970 to 1999, and its extra growth could have been luck." : "The study tried this rule beside the one it tested. A good result among several tries can be luck."} <button type="button" class="link" data-action="go:allocation">See the study</button></small></p>`}`;
  }

  const fact = (key, t) => ({ Trend: `The last month-end it may use was ${t.levels.at(-1)[1] > t.average ? "above" : "not above"} the ten-month average.`, Momentum: `Stocks made ${per(t.year)} in twelve months and cash made ${per(t.cash)}.`,
    Volatility: `Stocks swung at a rate of ${per(t.swing, 0)} a year, against a goal of 10%.`, Blend: "This is the average of the trend follower and the calm seeker." })[key];

  function today() {
    const r = picked(), steady = r.key === "Steady", t = m.today, weight = steady ? 1 : t?.rules[r.key], box = $("#stToday");
    let html = `<div><p class="eyebrow">This month</p><h2>${weight === undefined ? "What would it do now?" : steady ? `Keep ${per(r.share, 0)} in stocks` : `${r.name} says ${weight === 1 ? "stocks" : weight === 0 ? "cash" : `${per(weight, 0)} stocks`}`}</h2></div>`;
    if (!desktop) { box.innerHTML = html + "<p>The Linux desktop app shows what each rule says this month, and can write it as a pretend order.</p>"; return; }
    if (weight === undefined) html += `<p>Oracle reads fifteen months of prices of an S&amp;P 500 fund and a Treasury bill fund from Alpaca. It keeps them in memory only.</p><div><button type="button" class="primary" id="stLoad" ${busy ? "disabled" : ""}>Show this month</button></div>`;
    else {
      if (!steady) html += `<p>${fact(r.key, t)} It uses prices through the end of ${names(t.through)}, like the study.</p>`;
      if (t) html += `<div class="stHeld">${strategyList.slice(1).map(s => `<div><span>${s.name}</span><span class="stShare" aria-hidden="true"><i style="width:${100 * t.rules[s.key]}%"></i></span><b>${per(t.rules[s.key], 0)} stocks</b></div>`).join("")}</div>`;
      html += order(r, weight);
    }
    box.innerHTML = `${html}<p id="stSaid" role="status" class="${bad ? "red" : ""}">${esc(said)}</p>`;
    if ($("#stLoad")) $("#stLoad").onclick = () => work(async () => { m.today = await api("strategyToday", { optIn: true }); });
    if ($("#stWrite")) $("#stWrite").onclick = () => work(async () => {
      const r = picked(), share = r.share * (r.key === "Steady" ? 1 : m.today.rules[r.key]);
      account = await api("managedCheck", { prices: "real" });
      const o = strategyOrder(account, share);
      if (!o?.shares) return "The fund is already as close as whole shares and your limits allow.";
      account = await api("managedOrder", { prices: "real", fund: "us", side: o.side, shares: o.shares, limit: o.limit, reason: `${r.name}: ${per(share, 0)} in US stocks, for a largest fall of ${num(100 * limit(), 0)}%.` });
      return `Order written: ${o.side} ${num(o.shares, 0)} shares. Nothing is traded until you approve it.`;
    });
  }

  function order(r, weight) {
    const share = r.share * weight, goal = `<p>For you that means <b>${per(share, 0)} of the account</b> in US stocks. ${shareWords(r, weight)}</p>`;
    if (!account?.setup) return goal + '<p>Set up the pretend account with real prices first.</p><div><button type="button" data-action="go:managed">Open the managed account</button></div>';
    if (account.stopped) return goal + "<p>The pretend account is stopped.</p>";
    if (account.waiting.length) return goal + `<p>${account.waiting.length === 1 ? "An order is" : "Orders are"} waiting for your answer.</p><div><button type="button" class="primary" data-action="go:decisions">Open Decisions</button></div>`;
    const now = (account.positions.find(p => p.fund === "us")?.value || 0) / account.equity;
    return `${goal}<div class="stHeld"><div><span>Now</span><span class="stShare" aria-hidden="true"><i style="width:${100 * now}%"></i></span><b>${per(now, 0)}</b></div><div><span>${r.name}</span><span class="stShare" aria-hidden="true"><i style="width:${100 * share}%"></i></span><b>${per(share, 0)}</b></div></div>
      <div><button type="button" id="stWrite" class="primary" ${busy ? "disabled" : ""}>Write this as a pretend order</button></div>
      <p><small>It writes one order for the US stock fund and leaves your other funds alone. A large change takes more than one order, because of your limits. Oracle’s weekly plan keeps its own mix and may propose the opposite.</small></p>`;
  }
  const shareWords = (r, weight) => r.key === "Steady" ? "That share fits your limit." : `${per(r.share, 0)} of your money fits your limit, and the rule holds ${weight === 1 ? "only stocks" : weight === 0 ? "only cash" : `${per(weight, 0)} of that in stocks`} now.`;

  async function work(task) {
    if (busy) return;
    busy = true; said = "One moment…"; bad = false;
    today();
    try { said = await task() || ""; } catch (err) { said = words(err); bad = true; }
    busy = false;
    if (view.isConnected) today();
  }

  map();
  refresh();
  let width = 0;
  const watch = new ResizeObserver(() => {
    const box = $("#stChart");
    if (!view.isConnected || !box) return watch.disconnect();
    if (box.clientWidth !== width) { width = box.clientWidth; chart(rows()); }
  });
  watch.observe($("#stChart"));
  if (desktop) api("managedStatus", { prices: "real" }).then(s => {
    account = s;
    if (!view.isConnected) return;
    if (s.setup && m.limit === null) { m.limit = Math.max(5, Math.min(60, s.setup.maxLossPct)); $("#stRange").value = m.limit; }
    refresh();
  }).catch(() => {});  // The pictures need no account.
}

if (typeof module !== "undefined") module.exports = { strategyList, strategySize, strategySizes, strategyHeld, strategyOrder };
