"use strict";

// The big picture: the day at a glance, the account beside the plain mix, and the AI's chances beside what happened.
// It only reads what the other pages already have. It changes nothing and asks nobody, except for the market tile when pressed.
const pictureMemory = { market: null, which: "" };
const PICTURE_BANDS = [0, 20, 40, 60, 80, 100];
const PICTURE_FEW = 20;  // Fewer answers than this say nothing yet

// The account against the plain mix, with the owner's decisions on the day they were made.
function moneyStory(compare, orders, dollars) {
  const days = compare.days, account = compare.rows.account.line, mix = compare.rows.mix?.line || null, marks = new Map();
  const on = seconds => new Date(seconds * 1000).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
  for (const o of orders) {
    if (o.state !== "filled" && o.state !== "rejected") continue;
    const day = on(o.approved || o.written), i = days.findLastIndex(d => d <= day);
    if (i < 0) continue;
    if (!marks.has(i)) marks.set(i, []);
    marks.get(i).push(o);
  }
  return { days, account, mix, index: compare.rows.index?.line || null, gap: mix && account.map((v, i) => v - mix[i]), result: account.at(-1) - dollars * 100,
    marks: [...marks].sort(([a], [b]) => a - b).map(([i, list]) => ({ i, orders: list, done: list.some(o => o.state === "filled") })) };
}

// Chances in five groups. "luck" is how far from the chance a group of this size often lands by luck alone.
function rightBands(points) {
  const found = [];
  for (let k = 0; k + 1 < PICTURE_BANDS.length; k++) {
    const rows = points.filter(p => p.said >= PICTURE_BANDS[k] && p.said < PICTURE_BANDS[k + 1]);
    if (rows.length) found.push({ n: rows.length, said: rows.reduce((a, p) => a + p.said, 0) / rows.length, won: 100 * rows.filter(p => p.won).length / rows.length });
  }
  return found.map(rightLuck);
}
function rightLuck(b) {
  const p = b.said / 100, luck = 196 * Math.sqrt(p * (1 - p) / b.n);
  return { ...b, low: Math.max(0, b.said - luck), high: Math.min(100, b.said + luck), off: Math.abs(b.won - b.said) > luck };
}

// Invented, so the page shows what it will look like before the first week is over.
function pictureExample() {
  let seed = 5;
  const random = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; };
  const day = new Date("2026-08-03T16:00:00Z"), days = [], account = [], mix = [], index = [], orders = [];
  const plan = { 0: ["buy", "us", "Start of the plan"], 5: ["buy", "bonds", "Start of the plan"], 10: ["buy", "world", "Start of the plan"], 30: ["buy", "us", "The chance of a gain looked higher than usual"],
    55: ["sell", "world", "The chance of a gain looked lower than usual"], 75: ["reject", "us", "The chance of a gain looked higher than usual"], 92: ["buy", "bonds", "Back to the planned mix"] };
  let [a, b, c] = [1e6, 1e6, 1e6];
  for (let i = 0; i < 110; i++) {
    const all = (random() + random() + random() - 1.44) * 0.9, lean = i < 30 ? 0 : i < 55 ? -0.035 : 0.05;
    if (i) [a, b, c] = [a * (1 + (all * 0.62 + lean + (random() - 0.5) * 0.3) / 100), b * (1 + all * 0.6 / 100), c * (1 + all / 100)];
    const iso = day.toISOString().slice(0, 10), at = day.getTime() / 1000;
    days.push(iso); account.push(Math.round(a)); mix.push(Math.round(b)); index.push(Math.round(c));
    if (plan[i]) {
      const [side, fund, reason] = plan[i], price = { us: 7000, world: 7800, bonds: 7400 }[fund];
      orders.push({ id: i, side: side === "reject" ? "buy" : side, fund, reason, state: side === "reject" ? "rejected" : "filled", written: at, approved: side === "reject" ? undefined : at, filled: 24, shares: 24, price, limit: price });
    }
    do day.setUTCDate(day.getUTCDate() + 1); while (day.getUTCDay() % 6 === 0);
  }
  return { example: true, dollars: 10000, compare: { days, rows: { account: { line: account }, mix: { line: mix }, index: { line: index } } }, history: orders, quotes: {}, funds: { us: "US large companies", world: "Companies outside the US", bonds: "US bonds" },
    arena: [[12, 31, 16], [33, 58, 34], [51, 74, 50], [69, 66, 56], [87, 41, 73]].map(([said, n, won]) => ({ said, n, won })) };
}

function picture() {
  main.innerHTML = title("Big picture", "Your day, your money and the AI’s record, at a glance");
  main.insertAdjacentHTML("beforeend", '<div id="picture" class="stack"><div id="piTiles"></div><section class="card stack" id="piMoney"></section><section class="card stack" id="piRight"></section></div>');
  const view = $("#picture"), money = $("#piMoney"), right = $("#piRight"), sample = pictureExample();
  const desktop = connected && document.body.dataset.kalshiBalance === "yes";
  const cash = (cents, n = 0) => `${cents < 0 ? "−" : ""}${usd(Math.abs(cents) / 100, n)}`, plus = cents => `${cents > 0 ? "+" : ""}${cash(cents)}`;
  const percent = (x, n = 1) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${num(Math.abs(x), n)}%`, tone = x => x > 0 ? "up" : x < 0 ? "down" : "";
  const words = err => err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
  let watch = null;

  function tile(name, label, big, small = "", more = "") {
    let el = $("#pi-" + name);
    if (!el) { $("#piTiles").insertAdjacentHTML("beforeend", `<article class="card" id="pi-${name}"></article>`); el = $("#pi-" + name); }
    el.innerHTML = `<small>${label}</small><strong>${big}</strong>${small ? `<p>${small}</p>` : ""}${more}`;
    return el;
  }
  const tiny = (data, c) => {
    const lo = Math.min(...data), hi = Math.max(...data), y = v => 33 - 30 * (v - lo) / (hi - lo || 1);
    return data.length < 2 ? "" : `<svg class="piTiny" viewBox="0 0 100 36" preserveAspectRatio="none" aria-hidden="true"><path d="${data.map((v, i) => `${i ? "L" : "M"}${(100 * i / (data.length - 1)).toFixed(1)},${y(v).toFixed(1)}`).join("")}" stroke="var(--${c})"/></svg>`;
  };

  function market() {
    const d = pictureMemory.market;
    if (!d) {
      const el = tile("market", "The market", "Not loaded", "", `<button type="button" id="piMarket">Show the last close</button><p><small>Asks Alpaca and the Federal Reserve.</small></p>`);
      $("#piMarket").onclick = async () => {
        $("#piMarket").disabled = true;
        try { pictureMemory.market = await api("movesLoad", { cik: "", optIn: true }); } catch (err) {
          if (view.isConnected) { $("#piMarket").disabled = false; el.querySelector("p").textContent = words(err); }
          return;
        }
        if (view.isConnected) market();
      };
      return;
    }
    const closes = d.days.slice(-30).map(([, p]) => p), last = d.days.at(-1), change = closes.length > 1 ? 100 * (closes.at(-1) / closes.at(-2) - 1) : 0;
    tile("market", "The market", `<span class="${tone(change)}">${percent(change)}</span>`, `S&amp;P 500 fund at the close on ${date(last[0])}`, tiny(closes, "soft"));
  }

  function odds() {  // Only what the Market odds page already loaded. This tile asks nobody.
    const d = oddsMemory.data, f = d && oddsLean(d);
    tile("odds", "Market odds", !f ? "Not loaded" : f.lean === null ? "Not sure" : f.lean < 0 ? "Toward a downturn" : f.lean > 0 ? "Toward an upturn" : "No lean",
      f ? `${f.down} of ${f.read} signs point down and ${f.up} up, from Kalshi’s prices over 30 days` : "", button("go:odds", "Open Market odds"));
  }

  function account(d) {
    const line = d.compare.rows.account.line, now = line.at(-1), last = line.length > 1 ? now - line.at(-2) : 0;
    tile("account", d.example ? "Your account · invented example" : "Your pretend account", cash(now), line.length > 1 ? `<span class="${tone(last)}">${plus(last)}</span> since the last price check` : "Its first prices are saved", tiny(line.slice(-30), "accent"));
  }

  async function tiles() {
    if (!desktop) return;
    tile("needs", "Needs you", "…");
    market();
    odds();
    tile("next", "Oracle’s next step", "…");
    tile("read", "Worth reading", "…");
    api("needs").then(d => {
      if (!view.isConnected) return;
      const first = d.rows[0], n = d.rows.length;
      tile("needs", "Needs you", n ? num(n, 0) : d.unknown.length ? "Not sure" : "Nothing", first ? esc(first.text) : d.unknown.length ? `Oracle could not check ${esc(d.unknown.join(", "))}.` : "", n || d.unknown.length ? button("go:decisions", "Open Decisions") : "");
      tile("next", "Oracle’s next step", d.next ? esc(d.next.what) : "Nothing planned", d.next ? clock(d.next.at) : "");
    }).catch(err => { if (view.isConnected) { tile("needs", "Needs you", "Not sure", esc(words(err))); tile("next", "Oracle’s next step", "Not sure"); } });
    api("readingWorth").then(({ rows }) => {
      if (!view.isConnected) return;
      const el = tile("read", "Worth reading", rows.length ? `${rows.length} ${rows.length === 1 ? "article" : "articles"}` : "Nothing new", "", rows.slice(0, 2).map(a => `<div data-article="${a.id}"><button type="button" class="link">${esc(a.title)}</button></div>`).join("") || button("go:reading", "Open Reading"));
      readingConnect(el);
    }).catch(() => { if (view.isConnected) tile("read", "Worth reading", "Not sure", "The articles could not be read."); });
  }

  function story(d, why = "") {
    const f = moneyStory(d.compare, d.history, d.dollars), lead = f.gap?.at(-1), start = d.dollars * 100;
    let at = f.marks.at(-1)?.i ?? -1;
    const head = lead === undefined ? `Your account ${f.result < 0 ? "lost" : "gained"} ${cash(Math.abs(f.result))}` : Math.abs(lead) < 100 ? "Your account and the plain mix are level"
      : `Your account is ${cash(Math.abs(lead))} ${lead > 0 ? "ahead of" : "behind"} the plain mix`;
    const colors = [["account", "Your account"], ...(f.mix ? [["mix", "Plain mix"]] : []), ...(f.index ? [["index", "Index fund"]] : [])];
    money.innerHTML = `<div><p class="eyebrow">${d.example ? "Your money’s story · invented example" : "Your money’s story · pretend money"}</p><h2>${head}</h2></div>${why ? `<p>${why}</p>` : ""}
      <p>It is worth ${cash(f.account.at(-1))}, and ${cash(start)} went in on ${date(f.days[0], true)}.</p>
      <div class="row mvKey">${colors.map(([k, name]) => `<span><i class="line ${k}"></i>${name}</span>`).join("")}<span><i class="buy"></i>You approved</span><span><i class="calm"></i>You said no</span></div>
      <div id="piChart"></div><div id="piOne" aria-live="polite"></div>
      <p><small>The plain mix and the index fund start with the same money and follow a fixed rule. ${f.days.length < 250 ? "Under a year says very little. " : ""}This is not a test of the AI. The next picture is.</small></p>`;
    const choose = i => { at = i; one(); chart(); };

    function one() {
      const k = f.marks.findIndex(v => v.i === at), v = f.marks[k], box = $("#piOne");
      if (!v) { box.innerHTML = "<p>No decision yet. Each one will get a mark on the line.</p>"; return; }
      box.innerHTML = `<div class="mvOne ${v.done ? "done" : ""}"><div class="split"><small>${date(f.days[v.i], true)} · ${v.orders.length === 1 ? "1 decision" : v.orders.length + " decisions"}</small>
          <div class="row"><button type="button" id="piBack" ${k ? "" : "disabled"}>Earlier</button><button type="button" id="piNext" ${k < f.marks.length - 1 ? "" : "disabled"}>Later</button></div></div>
        ${v.orders.map(o => {
          const done = o.state === "filled", n = done ? o.filled : o.shares, paid = done ? o.price : o.limit, now = d.quotes[o.fund]?.bid;
          return `<div><h3>${done ? o.side === "buy" ? "Bought" : "Sold" : o.side === "buy" ? "You said no to buying" : "You said no to selling"} ${num(n, 0)} ${n === 1 ? "share" : "shares"} · ${esc(d.funds[o.fund] || o.fund)}</h3>
            <p>${cash(n * paid)} at ${cash(paid, 2)} each${now ? `. The price is now ${cash(now, 2)}, ${percent(100 * (now / paid - 1))} since then, without dividends` : ""}.</p><p><b>Reason</b> · ${esc(o.reason)}</p></div>`;
        }).join("")}</div>`;
      const go = step => { choose(f.marks[k + step].i); $(step < 0 ? "#piBack" : "#piNext").focus({ preventScroll: true }); };
      $("#piBack").onclick = () => go(-1);
      $("#piNext").onclick = () => go(1);
    }

    function chart() {
      const box = $("#piChart"), w = Math.max(280, box.clientWidth), n = f.days.length, h = f.gap ? 380 : 290, left = 62, right = w - 12, top = 12, bottom = 250;
      if (n < 2) { box.innerHTML = "<p>The line starts when prices are saved on a second day.</p>"; return; }
      const sets = colors.map(([k]) => [k, f[k]]), flat = sets.flatMap(([, v]) => v), middle = (Math.min(...flat) + Math.max(...flat)) / 2, wide = Math.min(14, Math.max(1, (right - left) / n - 1.5)), x = i => left + wide / 2 + (right - left - wide) * i / (n - 1);
      // At least 2% of the money from bottom to top, so a few dollars never look like a crash.
      const lo = Math.min(middle - start / 100, ...flat), hi = Math.max(middle + start / 100, ...flat);
      const scale = (lo, hi, parts) => { const raw = (hi - lo || 100) / parts, size = 10 ** Math.floor(Math.log10(raw)), step = size * [1, 2, 5, 10].find(k => k * size >= raw); return [Math.floor(lo / step) * step, Math.ceil(hi / step) * step || step, step]; };
      const [low, high, step] = scale(lo, hi, 4), y = v => top + (bottom - top) * (high - v) / (high - low);
      const cut = step < 100 ? 2 : 0;
      let svg = "";
      for (let v = low; v <= high + step / 2; v += step) svg += `<path class="grid" d="M${left} ${y(v)}H${right}"/><text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${cash(v, cut)}</text>`;
      const count = Math.min(n, w < 560 ? 3 : 6);
      for (let k = 0; k < count; k++) { const i = Math.round(k * (n - 1) / (count - 1)); svg += `<text x="${x(i)}" y="${h - 6}" text-anchor="${k ? k === count - 1 ? "end" : "middle" : "start"}">${date(f.days[i])}</text>`; }
      if (f.gap) {  // A second chart under the first, with its own scale and the same days
        const some = start / 400 * (Math.max(...f.gap.map(Math.abs)) < start / 400 ? 1 : 0), up = Math.max(some, 0, ...f.gap), down = Math.min(-some, 0, ...f.gap), zero = 290 + 58 * up / (up - down || 1), g = v => zero - 58 * v / (up - down || 1);
        svg += `<text x="${left}" y="276">Ahead of or behind the plain mix</text><path class="zero" d="M${left} ${zero}H${right}"/><text x="${left - 8}" y="${zero + 4}" text-anchor="end">$0</text>${[up, down].filter(v => Math.abs(g(v) - zero) > 12).map(v => `<text x="${left - 8}" y="${g(v) + 4}" text-anchor="end">${plus(v)}</text>`).join("")}`;
        svg += f.gap.map((v, i) => `<rect class="${tone(v)}" x="${x(i) - wide / 2}" width="${wide}" y="${Math.min(zero, g(v))}" height="${Math.max(0.5, Math.abs(g(v) - zero))}"/>`).join("");
      }
      for (const [k, v] of [...sets].reverse()) svg += `<path class="${k}" d="${v.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p).toFixed(1)}`).join("")}"/>`;
      svg += [...f.marks].sort((a, b) => (a.i === at) - (b.i === at)).map(v => `<circle class="${v.done ? "buy" : "calm"}${v.i === at ? " on" : ""}" cx="${x(v.i)}" cy="${y(f.account[v.i])}" r="${v.i === at ? 8 : 6}"/>`).join("");
      box.innerHTML = `<div class="mvPlot" tabindex="0" role="group" aria-label="${head}. Use the left and right arrow keys to go through the ${f.marks.length} days with decisions."><svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">${svg}<path class="cross" d=""/></svg><div class="mvTip" hidden></div></div>`;
      const plot = box.firstElementChild, tip = plot.querySelector(".mvTip"), cross = plot.querySelector(".cross");
      const near = e => {
        const px = (e.clientX - plot.getBoundingClientRect().left) * w / plot.clientWidth, mark = f.marks.map(v => [Math.abs(x(v.i) - px), v]).sort((a, b) => a[0] - b[0])[0];
        return mark && mark[0] <= 12 ? { i: mark[1].i, v: mark[1] } : { i: Math.max(0, Math.min(n - 1, Math.round((px - left) * (n - 1) / (right - left)))) };
      };
      plot.onpointermove = e => {
        const { i, v } = near(e), side = x(i) * plot.clientWidth / w;
        cross.setAttribute("d", `M${x(i)} ${top}V${h - 24}`);
        tip.innerHTML = `<small>${date(f.days[i], true)}</small>${colors.map(([k, name]) => `<div><i class="line ${k}"></i><b>${cash(f[k][i])}</b> ${name}</div>`).join("")}${f.gap ? `<div><b>${plus(f.gap[i])}</b> against the plain mix</div>` : ""}${v ? `<hr><div>${v.orders.length === 1 ? "1 decision" : v.orders.length + " decisions"}. Press to read.</div>` : ""}`;
        tip.hidden = false;
        tip.style.left = `${Math.max(0, Math.min(plot.clientWidth - tip.offsetWidth, side > plot.clientWidth / 2 ? side - tip.offsetWidth - 14 : side + 14))}px`;
        plot.style.cursor = v ? "pointer" : "";
      };
      plot.onpointerleave = () => { tip.hidden = true; cross.setAttribute("d", ""); };
      plot.onclick = e => { const { v } = near(e); if (v) choose(v.i); };
      plot.onkeydown = e => {
        const to = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (!to) return;
        e.preventDefault();
        const next = f.marks[f.marks.findIndex(v => v.i === at) + to];
        if (next) { choose(next.i); $("#piChart .mvPlot").focus({ preventScroll: true }); }
      };
    }
    one();
    watch?.disconnect();
    let width = 0;
    watch = new ResizeObserver(() => {
      const box = $("#piChart");
      if (!box) return watch.disconnect();
      if (box.clientWidth !== width) { width = box.clientWidth; chart(); }
    });
    watch.observe($("#piChart"));
  }

  function rightCard(sets) {
    const some = Object.keys(sets).filter(k => sets[k].bands.length), which = sets[pictureMemory.which] ? pictureMemory.which : some[0] || "example", s = sets[which] || { example: true, bands: sample.arena.map(rightLuck) };
    const total = s.bands.reduce((a, b) => a + b.n, 0), worst = s.bands.filter(b => b.off).sort((a, b) => Math.abs(b.won - b.said) - Math.abs(a.won - a.said))[0];
    const head = !total ? "No answer has been checked yet" : total < PICTURE_FEW ? `Too early to tell, after ${total} ${total === 1 ? "answer" : "answers"}`
      : worst ? `When the AI said about ${num(worst.said, 0)}%, it happened ${num(worst.won, 0)}% of the time` : "So far, the AI’s chances fit what happened";
    const size = 330, left = 52, top = 10, side = 262, x = v => left + side * v / 100, y = v => top + side * (1 - v / 100);
    let svg = "";
    for (const v of [0, 25, 50, 75, 100]) svg += `<path class="grid" d="M${left} ${y(v)}H${left + side}M${x(v)} ${top}V${top + side}"/><text x="${left - 7}" y="${y(v) + 4}" text-anchor="end">${v}%</text><text x="${x(v)}" y="${top + side + 17}" text-anchor="middle">${v}%</text>`;
    svg += `<path class="stem" d="M${x(0)} ${y(0)}L${x(100)} ${y(100)}"/>`;
    for (const b of s.bands) svg += `<path class="luck" d="M${x(b.said)} ${y(b.low)}V${y(b.high)}"/>`;
    for (const b of s.bands) svg += `<circle class="${b.off ? "down" : "buy"}" cx="${x(b.said)}" cy="${y(b.won)}" r="${Math.min(13, 4 + Math.sqrt(b.n) * 0.9)}"><title>Said ${num(b.said, 0)}%, happened ${num(b.won, 0)}%, ${b.n} answers</title></circle>`;
    right.innerHTML = `<div class="split"><div><p class="eyebrow">Is the AI right?${s.example ? " · invented example" : ""}</p><h2>${head}</h2></div>
        ${Object.keys(sets).length > 1 ? `<div class="segment" role="group" aria-label="Which answers">${Object.entries(sets).map(([k, v]) => `<button type="button" data-which="${k}" aria-pressed="${k === which}" class="${k === which ? "active" : ""}">${v.name}</button>`).join("")}</div>` : ""}</div>
      ${s.example ? "<p>Your own picture starts when the first answers are checked.</p>" : ""}
      <div class="piRight"><div><svg class="piSquare mvPlot" viewBox="0 0 ${size} ${size}" role="img" aria-label="What the AI said against what happened. The same numbers are in the table.">${svg}<text x="${left + side / 2}" y="${size - 6}" text-anchor="middle">What the AI said</text><text transform="translate(9 ${top + side / 2}) rotate(-90)" text-anchor="middle">How often it happened</text></svg></div>
      <div class="stack">${table(["It said about", "It happened", "Answers", ""], s.bands.map(b => [num(b.said, 0) + "%", num(b.won, 0) + "%", num(b.n, 0), b.off ? "More than luck" : "Fits"]))}
        <div class="row mvKey"><span><i class="buy"></i>Fits what it said</span><span><i class="down"></i>Off by more than luck</span><span><i class="luckKey"></i>What luck allows</span></div>
        <p>A perfect forecaster lands on the dotted line: of all the times it says 70%, the thing happens 70% of the time. Bigger dots hold more answers.</p>
        <p><small>${which === "invest" ? "Forecasts with overlapping dates are linked, so luck can do more than the bars show. At most the newest 60 count here. " : "Answers from the same week are linked, so luck can do more than the bars show. "}Fitting well is not the same as being useful. The usual rate fits too.</small></p></div></div>`;
    right.querySelectorAll("[data-which]").forEach(el => { el.onclick = () => { pictureMemory.which = el.dataset.which; rightCard(sets); right.querySelector(`[data-which="${el.dataset.which}"]`).focus(); }; });
  }

  const showExample = why => { account(sample); story(sample, why); };
  (async () => {
    if (!connected) { showExample("This preview makes no requests. Everything here is invented."); rightCard({}); return; }
    money.innerHTML = '<p role="status">Opening the account…</p>';
    tile("account", "Your pretend account", "…");
    tiles();
    const sets = {};
    let s = null, problem = "";
    try { s = await api("managedStatus", desktop ? { prices: "real" } : {}); } catch (err) { problem = words(err); }
    if (!view.isConnected) return;
    if (s?.setup && s.compare?.days.length) {
      const d = { compare: s.compare, history: s.history, dollars: s.setup.dollars, quotes: s.quotes, funds: s.choices.funds };
      account(d);
      story(d, s.real ? "" : "These prices are invented for practice.");
    } else if (problem) {
      tile("account", "Your pretend account", "Not available", esc(problem));
      money.innerHTML = `<h2>Your money’s story</h2><p class="red" role="alert">${esc(problem)}</p>`;
    } else showExample(s?.setup ? "Your own line starts with the first saved prices." : `You have no pretend account${desktop ? " with real prices" : ""} yet. ${button("go:decisions", "Set it up", "link")}`);
    if (s) {
      const done = s.forecasts.rows.filter(r => r.result && r.probability !== null);
      if (done.length) sets.invest = { name: "Investments", bands: rightBands(done.map(r => ({ said: r.probability, won: r.result.up }))) };
    }
    if (desktop) try {
      const count = (await api("arena")).counts[0];
      if (count?.bands.length) sets.arena = { name: "Practice arena", bands: count.bands.map(rightLuck) };
    } catch { /* The arena page says what is wrong. */ }
    if (view.isConnected) rightCard(Object.fromEntries(["arena", "invest"].filter(k => sets[k]).map(k => [k, sets[k]])));
  })();
}

if (typeof module !== "undefined") module.exports = { moneyStory, rightBands, rightLuck, pictureExample };
