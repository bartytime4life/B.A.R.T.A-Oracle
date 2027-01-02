"use strict";
const $ = (q) => document.querySelector(q),
  main = $("main"),
  modal = $("#dialog"),
  Q = globalThis.Quant,
  T = globalThis.Treasury,
  demo = Q.demo();
const paths = {
  overview: "M3 3h7v8H3zM14 3h7v5h-7zM3 15h7v6H3zM14 12h7v9h-7z",
  regimes: "M2 19h20M3 15l5-6 5 4 8-10M4 4v15",
  lab: "M9 3h6M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3M8 14h8",
  kalshi: "M3 3v18h18M7 7h5M7 11h12M7 15h8",
  replay: "M4 9a9 9 0 1 1 1 9M4 4v6h6M12 7v5l4 2",
  wealth: "M3 4v16h18M6 15l4-5 4 2 6-8M15 4h5v5",
  quarterly: "M3 4h18v16H3zM3 9h18M8 2v5m8-5v5M7 15h3l2-3 2 5 2-2h2",
  surveillance: "M3 3h18v18H3zM3 12h5l2-5 4 10 2-5h5",
  timing: "M12 2a10 10 0 1 0 .01 0M12 6v6l4 3",
  statement16: "M3 4h18v16H3zM7 9h10M7 14h10",
  ghost: "M4 3h12v13H4zM8 20h12V7M7 7h6M7 11h4",
  chronology: "M3 5h18M6 2v6M18 2v6M4 5v16h16V5M7 13h10M7 17h6",
  population: "M3 4h18v16H3zM7 16v-4M12 16V7M17 16V9",
  trajectory: "M2 12h5l3-8 4 16 3-8h5",
  proof: "M4 3h16v18H4zM7 8h10M7 12h4M7 16h4M13 15l2 2 3-4",
  reconstruction: "M3 3v18h18M6 13l4-5 4 7 7-10",
  xray: "M3 4h18v16H3zM5 13h4l2-6 3 10 2-4h3",
  coverageLab: "M3 4h18v4H3zM3 10h13v4H3zM3 16h8v4H3z",
  recovery: "M3 5v15h18M5 9l5 6 4-5 3 2 4-8M16 4h5v5",
  capitalAudit: "M3 4h18v16H3zM7 15l4-5 3 3 4-6",
  policy: "M2 9h20L12 3 2 9M5 11v8m7-8v8m7-8v8M2 21h20",
  macro: "M3 3v18h18M5 13l5-5 4 7 7-10",
  economic: "M3 5h18M3 12h12M3 19h8M17 16l3 3-3 3",
  payroll: "M3 12h5l3-8 4 16 3-8h3",
  allocation: "M10 3a9 9 0 1 0 11 11H10zM14 2v8h8a9 9 0 0 0-8-8",
  radar: "M3 12h4l3-8 4 16 3-8h4",
  physical: "M2 21h20V9l-6 4V9l-6 4V3H5v10H2zM6 17h2m3 0h2m3 0h2",
  discovery: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6",
  council: "M7 12a4 4 0 1 0 0-8 4 4 0 1 0 0 8ZM2 20q0-5 5-5t5 5M15 5q6 1 2 7M16 15q5 1 5 5",
  graph: "M6 13a3 3 0 1 0 0 .1M20 5a3 3 0 1 0 0 .1M21 19a3 3 0 1 0 0 .1M6 11l8-5M6 14l9 4M17 8l1 8",
  desk: "M3 7h18v13H3zM8 6V4h8v2M3 12q9 4 18 0M12 13v3",
  journal: "M5 3h14v18H5zM9 3v18M12 8h4M12 12h4",
  data: "M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0M3 6v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0",
  menu: "M3 5h18M3 12h18M3 19h18",
  sun: "M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1 1M18 18l1 1M19 5l-1 1M6 18l-1 1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0",
  moon: "M20 14A9 9 0 0 1 10 3a9 9 0 1 0 10 11Z",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  star: "M11 3Q10 11 3 12q7 1 8 9 1-8 8-9-7-1-8-9ZM19 2v5m-2-2h4",
  right: "M9 5l7 7-7 7",
  left: "M15 5l-7 7 7 7",
  x: "M5 5l14 14M5 19 19 5",
  arrow: "M3 12h17M14 6l6 6-6 6",
  shield: "M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 11l3 3 5-6",
  pulse: "M2 12h5l3-9 5 18 3-9h4",
  calendar: "M3 5h18v16H3zM3 10h18M7 3v4M17 3v4",
};
const ico = (k) =>
  `<svg viewBox="0 0 24 24" class="sym" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
paths.stocks = paths.wealth;
paths.forecast = paths.pulse;
paths.forward55 = paths.pulse;
paths.eventDesk = paths.pulse;
paths.cpi = paths.calendar;
paths.forward = paths.calendar;
paths.health = paths.shield;
paths.paperOrders = paths.desk;
paths.managed = paths.allocation;
paths.decisions = paths.shield;
paths.arena = "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8";
paths.strategies = "M4 20V4M4 20h16M4 20C9 18 12 8 20 6M14 4v16";
paths.odds = "M3 20h18M5 20v-4M9 20v-9M13 20V5M17 20v-7M21 20v-3";
paths.picture = "M3 4h8v9H3zM14 4h7v5h-7zM14 12h7v8h-7zM3 16h8v4H3z";
paths.moves = "M3 17l5-6 4 3 8-9M3 21h18M8 11a1.6 1.6 0 1 0 0-.1M12 14a1.6 1.6 0 1 0 0-.1";
paths.connections = "M8 11a4 4 0 1 0 0 .1M12 11h9v4M17 11v3";
paths.settings = "M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4";
paths.news = "M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7 9h7M7 12h7M7 15h4";
paths.reading = "M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1zM12 6v14";
paths.letter = "M4 6h16v12H4zM4 7l8 6 8-6";
const pages = {
  decisions: "Decisions",
  managed: "Managed account",
  picture: "Big picture",
  strategies: "Strategies",
  odds: "Market odds",
  letter: "Sunday letter",
  arena: "Practice arena",
  overview: "Overview",
  stocks: "Equity history",
  lab: "Strategy lab",
  regimes: "Market regimes",
  replay: "Market replay",
  kalshi: "Kalshi markets",
  paperOrders: "Kalshi paper orders",
  forward55: "Forecast center",
  eventDesk: "Event intelligence",
  news: "News & filings",
  reading: "Reading",
  moves: "News and prices",
  cpi: "CPI forecast lab",
  forward: "Forecast journal",
  health: "System health",
  connections: "Connections",
  settings: "Settings",
  wealth: "Wealth simulator",
  physical: "Physical economy",
  radar: "Distress radar",
  quarterly: "Quarterly watch",
  surveillance: "Disclosure lab",
  timing: "Event timing",
  statement16: "Statement lab",
  ghost: "Ghost registry",
  chronology: "Recovery replay",
  population: "Population lab",
  trajectory: "Trajectories",
  proof: "Accounting proof",
  reconstruction: "Quarter bridge",
  xray: "Financial X-Ray",
  coverageLab: "Coverage lab",
  recovery: "Recovery lab",
  capitalAudit: "Capital review",
  policy: "Fed & refinancing",
  macro: "Inflation & rates",
  economic: "Economic vintages",
  payroll: "Payroll replay",
  allocation: "Allocation lab",
  discovery: "Data discovery",
  council: "Research council",
  graph: "Exposure map",
  forecast: "Forecast audit",
  desk: "Paper desk",
  journal: "Decision journal",
  data: "Data & integrity",
};
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const num = (x, n = 2) =>
  Number.isFinite(x)
    ? x.toLocaleString("en-US", { maximumFractionDigits: n, minimumFractionDigits: n })
    : "—";
const usd = (x, n = 2) => (Number.isFinite(x) ? (x < 0 ? "−$" : "$") + num(Math.abs(x), n) : "—"),
  pct = (x, n = 2) => (Number.isFinite(x) ? num(x * 100, n) + "%" : "—"),
  yieldText = (x) => num(x) + "%";
const sign = (x) => (x > 0 ? "+" : ""),
  bp = (x) => (Number.isFinite(x) ? `${sign(Math.round(x))}${Math.round(x)} bp` : "—"),
  tone = (x) => (x > 0 ? "pos" : x < 0 ? "neg" : "grey");
const formatters = [false, true].map(
  (long) =>
    new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      ...(long ? { year: "numeric" } : {}),
      timeZone: "UTC",
    }),
);
const date = (v, long = false) => formatters[long ? 1 : 0].format(new Date(v + "T12:00:00Z"));
const button = (a, label, cl = "", attrs = "") =>
  `<button type="button" data-action="${a}" class="${cl}" ${attrs}>${label}</button>`;
const icon = (a, k, label, attrs = "") =>
  button(a, ico(k), "icon", `title="${label}" aria-label="${label}" ${attrs}`);
const tag = (label, c = "") => `<span class="tag ${c}">${label}</span>`;
const choose = (arr, k) =>
  arr
    .map(
      ([v, t]) =>
        `<option value="${esc(v)}" ${String(k) === String(v) ? "selected" : ""}>${esc(t)}</option>`,
    )
    .join("");
const input = (label, k, v, min, max, step = 1) =>
  `<label>${label}<input type="number" name="${k}" value="${v}" min="${min}" max="${max}" step="${step}" required></label>`;
const tabs = (a, opts, v) =>
  `<div class="segment">${opts.map(([k, t]) => button(a + ":" + k, t, k === v ? "active" : "", `aria-pressed="${k === v}"`)).join("")}</div>`;
const title = (name, caption, actions = "") =>
  `<div class="split title"><div><h1>${name}</h1><p>${caption}</p></div><div class="row">${actions}</div></div>`;
const heading = (t, extra = "") => `<div class="split"><h2>${t}</h2>${extra}</div>`;
const metric = (k, v, s = "", cl = "") =>
  `<div class="metric"><div class="small">${k}</div><div class="value ${cl}">${v}</div><div class="small">${s}</div></div>`;
const lines = (rows) =>
  rows.map(([key, v]) => `<div class="statline"><span>${key}</span><b>${v}</b></div>`).join("");
const table = (heads, rows) =>
  `<div class="scroll"><table><thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((v) => `<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const chart = (id, label) =>
  `<figure class="chart" tabindex="0" id="${id}" aria-label="${label}. Use left and right arrows to inspect observations."></figure>`;
const legend = (arr) =>
  `<div class="legend">${arr.map(([t, c]) => `<span><i style="background:var(--${c})"></i>${t}</span>`).join("")}</div>`;
const source = (txt, url) =>
  `<div class="source">${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">U.S. Treasury ↗</a>` : ""}<span>${txt}</span></div>`;
const safeToday = () => new Date().toISOString().slice(0, 10);
let token = location.hash.slice(1),
  connected =
    !document.body.dataset.preview && location.protocol === "http:" && location.hostname === "127.0.0.1";
if (connected) {
  try {
    if (/^[a-f0-9]{64}$/.test(token)) {
      sessionStorage.setItem("session", token);
      history.replaceState(null, "", location.pathname);
    } else token = sessionStorage.getItem("session") || "";
  } catch {}
}
let page = "overview",
  index = T.rows.length - 1,
  tenor = 11,
  range = 0,
  layer = "curve",
  state = null,
  events = [],
  memory = [],
  warn,
  redraw = () => {},
  exportData = {},
  preview = null,
  edge = 0,
  version = 0;
let actionRows = null;
let bars = demo,
  dataset = { id: "LAB-42", name: "LAB · synthetic", source: "Seed 42", asOf: demo.at(-1).date },
  replay = 150;
let config = { strategy: "trend", fast: 20, slow: 90, bps: 10, initial: 10000, exposure: 0.9 },
  result = null,
  tests = null,
  stress = null;
let plan = {
    initial: 5000,
    monthly: 200,
    withdraw: 0,
    reserve: 500,
    years: 20,
    mean: 0.06,
    vol: 0.16,
    fee: 0.002,
    inflation: 0.025,
    drag: 0,
    goal: 75000,
  },
  wealth = null,
  forecast = null;
const official = () => T.rows[index],
  spread = (r) => Math.round((r.values[11] - r.values[7]) * 100);
function toast(msg) {
  clearTimeout(warn);
  let el = $("#notice");
  el.textContent = msg;
  el.className = "show";
  warn = setTimeout(() => (el.className = ""), 5200);
}
function dialog(t, body) {
  modal.innerHTML = `<div class="split"><h2 id="dialogtitle">${t}</h2>${icon("close", "x", "Close")}</div><hr>${body}<p class="red" id="err" role="alert"></p>`;
  if (!modal.open) modal.showModal();
}
async function api(action, payload = {}) {
  if (!connected) throw Error("This action requires the local Python app.");
  const res = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Oracle-Session": token },
    body: JSON.stringify({ action, payload }),
  });
  const body = await res.json();
  if (!res.ok) {
    const failure = Error(body.error || "Local request failed.");
    if (Number.isInteger(body.retryAfter) && body.retryAfter > 0 && body.retryAfter <= 60)
      failure.retryAfter = body.retryAfter;
    throw failure;
  }
  return body;
}
async function log(kind, data) {
  if (connected) return api("record", { kind, data });
  memory.unshift({
    kind,
    data,
    seq: memory.length + 1,
    time: new Date().toISOString(),
    hash: "Session only",
  });
  return {};
}
function download(data, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([typeof data === "string" ? data : JSON.stringify(data, null, 2)], {
      type: typeof data === "string" ? "text/csv" : "application/json",
    }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
// The menu lists pages by purpose. A test checks that every page appears once.
const ARCHIVE = "Research archive";
const groups = {
  "Your money": ["decisions", "picture", "strategies", "odds", "managed", "letter"],
  "Markets": ["reading", "moves", "overview", "news", "kalshi", "paperOrders"],
  "Forecasts": ["arena", "forward55", "forward", "eventDesk", "cpi"],
  "Your records": ["journal", "data", "health", "connections", "settings"],
  "Practice tools": ["wealth", "lab", "replay", "desk", "council"],
  // Finished studies. Failed results stay here in full.
  [ARCHIVE]: [
    "allocation", "stocks", "regimes", "forecast", "discovery", "graph", "physical", "quarterly", "radar",
    "surveillance", "timing", "xray", "reconstruction", "proof", "trajectory", "population", "chronology",
    "ghost", "statement16", "coverageLab", "recovery", "capitalAudit", "policy", "macro", "economic", "payroll",
  ],
};
const groupOf = (key) => Object.keys(groups).find((name) => groups[name].includes(key));
// The pages most people need. "ask" opens the question box. Oracle remembers if the owner prefers the full menu.
const SHORT = ["decisions", "picture", "strategies", "odds", "managed", "reading", "moves", "ask", "arena", "settings"];
let fullMenu = document.body.dataset.menu !== "short", menuSearch = "";
function frame() {
  const list = (keys) =>
    keys.map((k) => k === "ask" ? button("ask", ico("star") + "Ask Oracle")
      : button("go:" + k, ico(k) + pages[k], "", k === page ? 'aria-current="page"' : "")).join("");
  if (fullMenu) menuFull(list);
  else menuShort(list);
  const switcher = $("#menuSwitch");
  if (switcher) switcher.onclick = () => {
    fullMenu = !fullMenu;
    menuSearch = "";
    frame();
    $("#menuSwitch").focus();
    api("menuFull", { full: fullMenu }).catch(reportError);
  };
  frameTop();
}
function menuShort(list) {
  const rest = Object.entries(groups).map(([name, keys]) => [name, keys.filter((k) => !SHORT.includes(k))]);
  const open = !SHORT.includes(page);
  $("nav").innerHTML = `<div role="group" aria-label="Main pages">${list(SHORT)}</div>
    <details id="allPages" ${open ? "open" : ""}><summary class="eyebrow">All pages</summary>
      <input type="search" id="menuSearch" aria-label="Find a page" placeholder="Find a page" autocomplete="off" value="${esc(menuSearch)}">
      ${rest.map(([name, keys]) => `<div role="group" aria-label="${name}"><div class="eyebrow">${name}</div>${list(keys)}</div>`).join("")}
      <p id="menuNone" class="small" hidden>No page has that name.</p>
      <button type="button" id="menuSwitch" class="link">Always show all pages</button></details>`;
  const box = $("#menuSearch"), all = $("#allPages");
  const filter = () => {
    menuSearch = box.value;
    const words = menuSearch.toLowerCase().split(/\s+/).filter(Boolean);
    let found = 0;
    all.querySelectorAll('[role="group"]').forEach((group) => {
      const rows = [...group.querySelectorAll("button")];
      rows.forEach((b) => { b.hidden = !words.every((w) => b.textContent.toLowerCase().includes(w)); });
      group.hidden = rows.every((b) => b.hidden);
      found += rows.filter((b) => !b.hidden).length;
    });
    $("#menuNone").hidden = found > 0;
  };
  box.oninput = filter;
  box.onkeydown = (e) => {
    const first = all.querySelector('[role="group"]:not([hidden]) button:not([hidden])');
    if (e.key !== "Enter" || !menuSearch.trim() || !first) return;
    menuSearch = "";
    first.click();
  };
  filter();
}
function menuFull(list) {
  $("nav").innerHTML = Object.entries(groups)
    .map(([name, keys], i) =>
      name === ARCHIVE
        ? `<details ${keys.includes(page) ? "open" : ""}><summary class="eyebrow">${name} · ${keys.length}</summary>${list(keys)}</details>`
        : `<div role="group" aria-labelledby="group${i}"><div class="eyebrow" id="group${i}">${name}</div>${list(keys)}</div>`)
    .join("") + (document.body.dataset.menu ? '<button type="button" id="menuSwitch" class="link">Show the short menu</button>' : "");
}
function frameTop() {
  $(".foot").innerHTML =
    `<div><span class="row green">${ico("shield")} Research and paper</span><small>${connected ? "Local database" : "Offline preview"} · Real orders off</small></div>`;
  $("#top").innerHTML =
    `${icon("menu", "menu", "Navigation")}<div class="crumb"><span>${esc(groupOf(page))}</span>${ico("right")}<b>${pages[page]}</b></div><div class="actions">${button("ask", `${ico("star")} Ask Oracle <kbd>Ctrl K</kbd>`, "ask")}${icon("theme", document.documentElement.classList.contains("light") ? "moon" : "sun", "Switch theme")}${["decisions", "managed", "letter", "arena", "kalshi", "paperOrders", "news", "reading", "moves", "odds", "picture", "eventDesk", "cpi", "forward", "health", "connections", "settings"].includes(page) ? "" : icon("export", "download", "Export report")}</div>`;
}
function spark(data, c, id) {
  const min = Math.min(...data),
    max = Math.max(...data);
  const line = data
    .map(
      (v, j) =>
        `${(j * 100) / Math.max(1, data.length - 1)},${max === min ? 18 : 33 - (29 * (v - min)) / (max - min)}`,
    )
    .join(" ");
  return `<svg class="spark" viewBox="0 0 100 37" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="s${id}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="var(--${c})" stop-opacity=".28"/><stop offset="1" stop-color="var(--${c})" stop-opacity="0"/></linearGradient></defs><polygon points="0,37 ${line} 100,37" fill="url(#s${id})"/><polyline points="${line}" fill="none" stroke="var(--${c})" stroke-width="1.6" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`;
}
// Draw from original observations. No smoothing or inferred market points.
function plot(
  id,
  labels,
  series,
  fmt,
  h = 238,
  { bars = null, points = false, band = false, xlabels = 6 } = {},
) {
  let el = $("#" + id);
  if (!el) return;
  const w = el.clientWidth || 400,
    n = labels.length,
    all = bars ? bars.flatMap((b) => [b.low, b.high]) : series.flatMap((s) => s.data);
  let lo = Math.min(...all),
    hi = Math.max(...all),
    pad = (hi - lo) * 0.12 || Math.max(0.01, hi * 0.01);
  lo -= pad;
  hi += pad;
  const l = Math.max(42, Math.max(fmt(hi).length, fmt(lo).length) * 7.1 + 7),
    r = w - 13,
    b = h - 29,
    t = 12;
  const x = (j) => (n === 1 ? (r + l) / 2 : l + ((r - l) * j) / (n - 1)),
    y = (v) => t + ((b - t) * (hi - v)) / (hi - lo);
  let svg = `<svg viewBox="0 0 ${w} ${h}" aria-hidden="true"><defs><linearGradient id="${id}fill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="var(--accent)" stop-opacity=".24"/><stop offset="1" stop-color="var(--accent)" stop-opacity=".008"/></linearGradient></defs>`;
  let count = h > 200 ? 5 : 3;
  for (let j = 0; j <= count; j++) {
    let v = lo + ((hi - lo) * j) / count;
    svg += `<line class="grid" x1="${l}" y1="${y(v)}" x2="${r}" y2="${y(v)}"/><text x="${l - 10}" y="${y(v) + 4}" text-anchor="end">${esc(fmt(v))}</text>`;
  }
  const nx = Math.min(n, xlabels, Math.max(2, Math.floor((w - l) / 60)));
  for (let i = 0; i < nx; i++) {
    const j = Math.round((i * (n - 1)) / Math.max(1, nx - 1));
    svg += `<text x="${x(j)}" y="${h - 5}" text-anchor="${i === 0 ? "start" : i === nx - 1 ? "end" : "middle"}">${esc(labels[j])}</text>`;
  }
  if (bars) {
    const width = Math.max(1, ((r - l) / n) * 0.65);
    bars.forEach((d, j) => {
      const c = d.close >= d.open ? "var(--accent)" : "var(--red)";
      svg += `<path d="M${x(j)},${y(d.low)}V${y(d.high)}" stroke="${c}"/><rect x="${x(j) - width / 2}" y="${y(Math.max(d.open, d.close))}" width="${width}" height="${Math.max(1, Math.abs(y(d.open) - y(d.close)))}" fill="${c}"/>`;
    });
  } else {
    const line = (s) => s.data.map((v, j) => `${x(j).toFixed(1)},${y(v).toFixed(1)}`);
    if (band)
      svg += `<polygon points="${line(series[1]).join(" ")} ${line(series[2]).reverse().join(" ")}" fill="var(--accent)" opacity=".12"/>`;
    else
      svg += `<polygon points="${x(0)},${b} ${line(series[0]).join(" ")} ${x(n - 1)},${b}" fill="url(#${id}fill)"/>`;
    series.forEach((s, i) => {
      const color = "var(--" + (s.c || "accent") + ")";
      svg += `<polyline points="${line(s).join(" ")}" fill="none" stroke="${color}" stroke-width="${i === 0 ? 2.5 : 1.6}" stroke-linejoin="round" ${i ? 'stroke-dasharray="5 4"' : ""}/>`;
      s.data.forEach((v, j) => {
        if ((points && i === 0) || j === n - 1)
          svg += `<circle cx="${x(j)}" cy="${y(v)}" r="${points ? 3 : 4}" stroke="var(--panel)" stroke-width="1.5" fill="${color}"/>`;
      });
    });
  }
  el.innerHTML =
    svg +
    `<line id="${id}cross" stroke="var(--muted)" y1="${t}" y2="${b}" opacity="0" stroke-dasharray="4 3"/></svg><div class="tip" role="status" hidden></div>`;
  const tip = el.querySelector(".tip"),
    cross = el.querySelector("line:last-child");
  let pos = n - 1;
  function show(j) {
    pos = Math.min(n - 1, Math.max(0, j));
    const bar = bars?.[pos];
    tip.textContent =
      labels[pos] +
      "\n" +
      (bar
        ? `O ${usd(bar.open)}  H ${usd(bar.high)}\nL ${usd(bar.low)}  C ${usd(bar.close)}\nVol ${num(bar.volume, 0)}`
        : series.map((s) => s.label + "   " + (s.f || fmt)(s.data[pos])).join("\n"));
    tip.hidden = false;
    tip.style.left = Math.max(0, Math.min(w - tip.offsetWidth, x(pos) + 12)) + "px";
    cross.setAttribute("x1", x(pos));
    cross.setAttribute("x2", x(pos));
    cross.setAttribute("opacity", "1");
  }
  el.onpointermove = (e) =>
    show(Math.round(((e.clientX - el.getBoundingClientRect().left - l) / (r - l)) * (n - 1)));
  el.onpointerdown = el.onpointermove;
  el.onfocus = () => show(pos);
  el.onblur = el.onpointerleave = () => {
    tip.hidden = true;
    cross.setAttribute("opacity", "0");
  };
  el.onkeydown = (e) => {
    if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      show(pos + (e.key === "ArrowLeft" ? -1 : 1));
    }
  };
}

function bindHeatmap(grid, columns) {
  const cells = [...grid.querySelectorAll("button")];
  const selected = grid.querySelector(`[data-action="heat:${index},${tenor}"]`) || cells[columns - 1];
  grid.scrollLeft = grid.scrollWidth;
  selected.tabIndex = 0;
  grid.onkeydown = e => {
    const i = cells.indexOf(e.target);
    if (i < 0 || e.ctrlKey || e.metaKey || e.altKey) return;
    const column = i % columns;
    const next = new Map([
      ["ArrowLeft", column ? i - 1 : i],
      ["ArrowRight", column + 1 < columns ? i + 1 : i],
      ["ArrowUp", i - columns], ["ArrowDown", i + columns],
      ["Home", i - column], ["End", i - column + columns - 1],
    ]);
    if (!next.has(e.key)) return;
    e.preventDefault();
    const target = cells[next.get(e.key)];
    if (!target) return;
    grid.querySelector('[tabindex="0"]').tabIndex = -1;
    target.tabIndex = 0;
    target.focus();
  };
}

function overview() {
  const row = official(),
    prior = T.rows[index - 1],
    all = T.rows.slice(0, index + 1),
    history = all.slice(-range),
    first = history[0];
  const diff = (k, prev = prior) => (prev ? Math.round((row.values[k] - prev.values[k]) * 100) : null);
  const names = {
    3: "3-month Treasury",
    7: "2-year Treasury",
    11: "10-year Treasury",
    13: "30-year Treasury",
  };
  const s = spread(row),
    ds = prior ? s - spread(prior) : null;
  const recent = all.slice(-Math.min(24, Math.ceil(window.innerWidth / 30)));
  const matrix = [3, 7, 9, 11, 13]
    .map(
      (k) =>
        `<span>${T.tenors[k]}</span>` +
        recent
          .map((r, j) => {
            let i = index - (recent.length - 1 - j),
              d = i ? Math.round((r.values[k] - T.rows[i - 1].values[k]) * 100) : null;
            const hint = `${r.date} · ${T.tenors[k]} · ${yieldText(r.values[k])} · ${bp(d)}`;
            return button(
              "heat:" + i + "," + k,
              "",
              "",
              `tabindex="-1" aria-label="${hint}" title="${hint}" style="background:color-mix(in srgb,var(--${d < 0 ? "red" : d > 0 ? "accent" : "soft"}) ${d ? Math.min(100, 18 + Math.abs(d) * 7) : 12}%,var(--layer))"`,
            );
          })
          .join(""),
    )
    .join("");
  const period = diff(tenor, first),
    bench = all[Math.max(0, index - 20)],
    shape = s > 0 ? "Positive" : s < 0 ? "Inverted" : "Flat";
  const changes = history.map((r) => r.values[tenor]);
  main.innerHTML =
    title(
      "Market overview",
      "U.S. Treasury rates · Historical observations",
      `<div class="datebox">${icon("day:-1", "left", "Previous observation", index === 0 ? "disabled" : "")}${ico("calendar")}<select aria-label="Observation date" id="day">${choose(T.rows.map((r, i) => [i, date(r.date, true)]).reverse(), index)}</select>${icon("day:1", "right", "Next observation", index === T.rows.length - 1 ? "disabled" : "")}</div>`,
    ) +
    `<section class="review-strip" aria-label="Review context">
      <div><strong>HOLD · ABSTAIN</strong> · ${connected ? "Local practice" : "Offline preview"}
      <div class="small">Treasury observation · ${date(row.date, true)} · Historical data only. No trade signal.</div></div>
      <div>${connected ? button("go:desk", "Paper desk") + button("go:health", "System health") : button("go:data", "Data sources")}</div>
    </section>` +
    `<div class="gridy"><div class="metrics">${[3, 7, 11, 13]
      .map((k, i) =>
        button(
          "tenor:" + k,
          `<span class="small">${names[k]}</span><div class="value">${yieldText(row.values[k])}</div><span class="${tone(diff(k))} small">${bp(diff(k))}</span>${spark(
            all.slice(-30).map((r) => r.values[k]),
            k === tenor ? "accent" : ["blue", "violet", "blue", "amber"][i],
            k,
          )}`,
          "metric " + (k === tenor ? "active" : ""),
          `aria-pressed="${k === tenor}" title="Daily change. Sparkline shows up to 30 observations."`,
        ),
      )
      .join("")}</div>
 <div class="columns">
 <section class="card"><div class="split"><h2>${names[tenor] || T.tenors[tenor] + " Treasury"} yield</h2>${tabs(
   "range",
   [
     [5, "5D"],
     [20, "20D"],
     [40, "40D"],
     [0, "All"],
   ],
   range,
 )}</div>
 <div class="split"><span class="small"><span class="${tone(period)}">${bp(period)}</span> over ${history.length} sessions</span><span class="small">Low ${yieldText(Math.min(...changes))} &nbsp; High ${yieldText(Math.max(...changes))}</span></div>
 ${chart("rates", "Yield history by session")}${source(`${first.date} – ${row.date} · Daily par yield`, T.url)}</section>
 <section class="card">${heading("Yield curve", tag(shape, s >= 0 ? "glow" : "gold"))}
 ${legend([[date(row.date), "accent"], ...(index ? [[date(bench.date), "violet"]] : [])])}
 ${chart("curve", "Par yield by maturity")}
 <div class="split"><span class="small">10Y minus 2Y</span><strong class="${tone(s)}">${bp(s)}</strong></div>
 ${source(`${row.date} · Equal spacing by tenor`, T.url)}</section>
 </div>
 <div class="columns">
 <section class="card">${heading("Daily yield changes", `<div class="row small"><span class="red">↓ Lower</span><span class="green">↑ Higher</span></div>`)}
 <div class="heatgrid" role="group" aria-label="Daily yield changes. Use arrow keys to move and Enter to select." style="--n:${recent.length}">${matrix}</div>
 <div class="split small"><span>${date(recent[0].date)}</span><span>${date(row.date)}</span></div><hr>
 ${source("Select a cell to inspect its date and tenor · " + row.date, T.url)}</section>
 <section class="card reading">${heading("Council brief", ico("star"))}
 <div class="stack"><h3>${s === 0 ? "The 2Y and 10Y yields match." : `The 10Y yields ${Math.abs(s)} bp ${s > 0 ? "more" : "less"} than the 2Y.`}</h3>
 <p>${ds === null ? "There is no earlier session in this slice." : ds ? `The spread ${ds > 0 ? "rose" : "fell"} ${Math.abs(ds)} bp since ${date(prior.date)}. ` : "The spread held steady. "}A single curve cannot establish a market regime.</p>
 <div class="split">${button("go:council", "Review evidence " + ico("arrow"), "link")}${tag("Rule-based")}</div></div></section>
 </div>
 <details class="card"><summary>All ${T.tenors.length} maturities · ${row.date} · U.S. Treasury</summary>${table(
   ["Tenor", "Yield", "1 session", "20 sessions"],
   T.tenors.map((v, k) => [
     button("tenor:" + k, v, "link"),
     yieldText(row.values[k]),
     bp(diff(k)),
     bp(diff(k, T.rows[index - 20] ?? null)),
   ]),
 )}
 <p>One basis point (bp) is 0.01 percentage point. Values are indicative par yields. They are unsuitable as trade prices or realized returns. Changes refer to published observations.</p></details></div>`;
  bindHeatmap(main.querySelector(".heatgrid"), recent.length);
  redraw = () => {
    plot(
      "rates",
      history.map((r) => date(r.date)),
      [{ data: changes, label: T.tenors[tenor] }],
      yieldText,
      245,
    );
    plot(
      "curve",
      T.tenors,
      [
        { data: row.values, label: date(row.date) },
        ...(index ? [{ data: bench.values, label: date(bench.date), c: "violet" }] : []),
      ],
      yieldText,
      218,
      { points: true },
    );
  };
  redraw();
  exportData = { asOf: row.date, url: T.url, tenors: T.tenors, rows: all, spreadBp: s };
}
let trials = { runs: 0, failures: 0, reveals: 0, stresses: 0 };
async function countTrials() {
  if (connected) {
    trials = await api("trials", { dataset: dataset.id });
    return;
  }
  const rows = memory
    .filter((e) => e.kind === "experiment" && e.data.dataset === dataset.id)
    .map((e) => e.data);
  trials = {
    runs: rows.filter((x) => x.config && !x.type).length,
    failures: rows.filter((x) => x.failed).length,
    reveals: rows.filter((x) => x.type === "reveal").length,
    stresses: rows.filter((x) => x.type === "stress").length,
  };
}
const strategies = {
  trend: "Moving average trend",
  hold: "Buy and hold",
  cash: "Idle cash",
  momentum: "Momentum",
  reversion: "Mean reversion",
  logistic: "Online logistic model",
};
const barinfo = (b = bars) =>
  `${esc(dataset.name)} · ${esc(dataset.source)} · ${b[0].date} – ${b.at(-1).date}`;
const pp = (x) => (Number.isFinite(x) ? sign(x) + num(x * 100) + " pp" : "—");

let fx = { code: "USD", period: "Full sample", bps: 5, rule: 1 };

let scoreIndex,
  scoreSymbol = "FRC",
  scoreDay = "2023-05-01",
  discoveryReceipt = "";
async function readDiscovery(file) {
  if (!file || file.size > 131072) throw Error("Choose a discovery JSON file under 128 KiB.");
  const { schema, checked, report: r } = JSON.parse(await file.text());
  if (schema !== "oracle-discovery-1" || !r || !["file", "search"].includes(r.kind))
    throw Error("Unknown discovery receipt.");
  const cell = (v) => esc(String(v ?? "—").slice(0, 150));
  let content;
  if (r.kind === "search") {
    if (!Array.isArray(r.results) || r.results.length > 40) throw Error("Invalid search report.");
    content =
      `<p>${cell(r.query)} · ${["HF", "GH"].map((k) => k + " " + (r.sources?.[k]?.error ? "unavailable" : cell(r.sources?.[k]?.count))).join(" · ")}</p>` +
      table(
        ["Catalog", "Source", "Declaration", "Scope", "Modified", "Review"],
        r.results.map((x) => [x.provider, x.name, x.license, x.scope, x.modified, x.state].map(cell)),
      );
  } else {
    content =
      table(
        ["Rows", "IDs", "Dates", "Duplicates", "Missing cells", "Late filings"],
        [[r.rows, r.identifiers, r.dates, r.duplicates, r.missing, r.filingsAfterDate].map(cell)],
      ) + `<p>${cell(r.license)} · ${cell(r.blockers)}</p>`;
  }
  discoveryReceipt = `<p>Unverified local report · ${cell(checked)} · No promotion</p>` + content;
  discovery();
}

let evidenceIssue = "0000886158-common",
  evidenceDay = "2023-09-29",
  evidenceQty = 1;
function issueEvidence(link) {
  const data = globalThis.EquitAI.vintages,
    identity = data.issues[evidenceIssue],
    day = evidenceDay;
  const filings = data.filings.filter(
    (f) =>
      f.cik.padStart(10, "0") + "-common" === evidenceIssue &&
      f.filed <= day &&
      f.accepted.slice(0, 10) <= day,
  );
  const published = data.prices.filter((p) => p.filed <= day && p.date <= day);
  const prices = published.filter((p) => p.issue === evidenceIssue);
  const exit = data.outcomes.find((x) => x.issue === evidenceIssue && x.filed <= day && x.effective <= day);
  const tape = pack?.stocks.find((x) => x.issue === evidenceIssue && x.symbol === identity.symbol);
  const close = tape?.rows.find((r) => r[0] === day)?.[1];
  const fmt = (n) => (n === undefined ? "Unavailable" : "$" + n.toLocaleString("en-US"));
  const cents = (n) => "$" + (n / 100).toFixed(2);
  return `<section class="card stack" id="issueEvidence">${heading("Security history", tag("End of day · US Eastern"))}
 <p>Independent evidence reviewed ${data.checked}. Identities are retrospective. No automatic link to EquitAI scores.</p>
 <form id="evidenceForm" class="fields"><label>Original common shares<select name="issue">${choose(
   Object.entries(data.issues).map(([id, x]) => [id, x.symbol + " · " + id]),
   evidenceIssue,
 )}</select></label>
 <label>Evidence cutoff<input type="date" name="day" required value="${day}"></label>
 ${input("Eligible shares", "qty", evidenceQty, 1, 1000000)}<button>Review history</button></form>
 <p>Issuer CIK ${identity.cik} · US composite FIGI ${identity.figi ? link("https://www.openfigi.com/id/" + identity.figi, identity.figi) : "unresolved"} · ${day}</p>
 ${
   filings.length
     ? table(
         ["Original filing", "Period", "Accepted ET", "Filed", "Assets · USD", "Liabilities · USD"],
         filings.map((f) => [
           link(f.primary, f.form + " · " + f.id),
           f.period,
           f.accepted,
           f.filed,
           fmt(f.usd["us-gaap:Assets"]),
           fmt(f.usd["us-gaap:Liabilities"]),
         ]),
       )
     : "<p>No reviewed filing available by this cutoff.</p>"
 }
 ${
   prices.length
     ? table(
         ["Price source", "Session", "Reported price", "Filed"],
         prices.map((p) => [link(p.source, p.kind), p.date, cents(p.cents), p.filed]),
       )
     : ""
 }
 ${tape ? `<p>Private daily close · ${esc(tape.source)} · ${close === undefined ? "No exact session" : cents(close)} · current vintage</p>` : "<p>Import a private daily archive in Equity history for AAPL, MSFT, AMZN or TSLA. Filing prices are isolated observations.</p>"}
 ${exit ? `<p>${link(exit.source, exit.kind)} · effective ${exit.effective} · filed ${exit.filed}</p><p>${cents(exit.cents)} × ${evidenceQty} shares = ${cents(exit.cents * evidenceQty)} gross. No account settlement inferred.</p>` : "<p>Terminal proceeds unknown at this cutoff. No value imputed.</p>"}
 <details id="reportedPrices"><summary>Historical price evidence · ${published.length} observations through ${day}</summary>
 <p>EDGAR · USD per share · Only observations published by the cutoff. Gaps remain empty. No daily return series or assumed execution.</p>
 ${table(
   ["Original issue", "Session", "USD", "Filed", "Source and basis"],
   published
     .sort((a, b) => a.date.localeCompare(b.date))
     .map((p) => [data.issues[p.issue].symbol, p.date, cents(p.cents), p.filed, link(p.source, p.kind)]),
 )}
 </details>
 <details><summary>All reviewed exits through ${day}</summary>
 ${table(
   ["Original issue", "Effective", "Filed", "Gross / share", "Evidence"],
   data.outcomes
     .filter((x) => x.effective <= day && x.filed <= day)
     .map((x) => [
       data.issues[x.issue].symbol,
       x.effective,
       x.filed,
       cents(x.cents),
       link(x.source, x.kind),
     ]),
 )}
 <p>Applies to eligible original shares only. No successor shares or brokerage payments inferred.</p></details>
 </section>`;
}

let selectedRun = 0;
function runsFor(group) {
  return group.coverage.spans.filter((x) => x.kind === "priced").sort((a, b) => b.count - a.count);
}
function otcPanel(group, link) {
  if (!group.memo) return "";
  const { expected, spans } = group.coverage;
  const runs = runsFor(group);
  const count = runs.reduce((n, x) => n + x.count, 0);
  const run = runs[selectedRun];
  const outcome = globalThis.EquitAI.closeReview.outcomes[settlementIssue];
  const spirit =
    settlementIssue === "SAVEQ"
      ? `<p>Spirit Airlines · ${link("https://www.sec.gov/Archives/edgar/data/1498710/000095010324016405/dp220813_8k.htm", "Plan terms")} provide no distribution to old common. ${link("https://www.sec.gov/Archives/edgar/data/1498710/000149871025000030/save-20250331.htm", "March 12, 2025 emergence")} cancelled that equity. Successor shares are excluded.</p>`
      : "";
  return `${heading("OTC reference sessions", tag(count + " of " + expected + " priced"))}
${spirit}
${outcome ? `<p id="planOutcome">${esc(outcome.name)} · ${link(outcome.source, "Evidence")} · ${outcome.effective || "Reviewed through " + outcome.reviewThrough}${outcome.noticeDate ? " · Notice " + esc(outcome.noticeDate) : ""} · ${esc(outcome.note)}
${Object.entries(outcome.documents || {}).map(([label,url]) => link(url,label)).join(" · ")}</p>` : ""}
<p>${spans[0].first} to ${spans.at(-1).last} · ${expected - count} gaps or withheld sessions. Runs use a US exchange calendar proxy. They cannot establish trades or execution prices.</p>
<form class="fields" id="runForm"><label>Uninterrupted observations<select name="run">${choose(
    runs.map((x, i) => [String(i), x.first + " – " + x.last + " · " + x.count + " sessions"]),
    String(selectedRun),
  )}</select></label><button>View period</button></form>
${chart("otcChart", "OTC prior close references in USD")}
${source(link("https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data", "SEC settlement files") + " · " + settlementIssue + " · " + run.first + " to " + run.last + " · inferred dates · USD · reviewed Dec 26, 2026")}
<details id="holes"><summary>Review gaps in the selected issue</summary>${table(
    ["From", "Through", "Sessions", "Reason"],
    spans
      .filter((x) => x.kind !== "priced")
      .map((x) => [
        x.first,
        x.last,
        x.count,
        x.kind === "withheld" ? "Withheld price" : "No eligible record",
      ]),
  )}</details>`;
}
function secArchive(part) {
  return (
    "https://www.sec.gov/files/data/" +
    (part.startsWith("202605") ? "other/" : "") +
    "fails-deliver-data/cnsfails" +
    part +
    ".zip"
  );
}
function auditPanel(link) {
  const cases = Object.entries(globalThis.EquitAI.comparison);
  const facts = globalThis.EquitAI.closeReview.facts;
  const data = globalThis.EquitAI.settlements;
  return `<details id="auditCloses"><summary>Listed price comparison · 76 differences above one cent</summary>
<p>${link("https://getmarkethistory.com/docs/auction-close", "Market History daily bars")} end at the last regular minute. ${link("https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data", "SEC records")} reference the prior close. Neither establishes a matching auction print here. No automatic replacements.</p>
${table(
  ["Listed issue", "Matched", "Exact", "Up to ½¢", "Over ½¢ to 1¢", "Over 1¢"],
  cases.map(([s, x]) => [s, x.overlap, x.equal, x.withinHalfCent, x.withinCent, x.overOneCent]),
)}
<p>ChartExchange close review · Dec 26, 2026 · 72 exact matches and 4 matches after cent rounding against the SEC. Source feeds may overlap. Official auction prints verified · 0 of 76. The daily close comparison cannot certify an auction. Run <code>python auctions.py</code> for the missing sessions and required venues.</p>
${table(
  ["Issue", "Reference date", "Settlement", "SEC file · over 1¢", "SEC prior close", "ChartExchange check"],
  cases.flatMap(([s, x]) =>
    x.exceptions.map(([d, b, p]) => [
      s,
      d,
      b,
      link(secArchive(p), p),
      "$" + (data[s].rows.find((r) => r[0] === d)[2] / 100).toFixed(2),
      link(facts[s].source, facts[s].review[d]),
    ]),
  ),
)}</details>`;
}

let horizonOTC = "20";
function gapReport() {
  const { settlements, settlementSha256, closeReview } = globalThis.EquitAI;
  const issues = Object.entries(settlements).filter(([, g]) => g.memo).map(([symbol, group]) => {
    const { expected, spans, windows } = group.coverage;
    const count = kind => spans.reduce((n, s) => n + (s.kind === kind ? s.count : 0), 0);
    return {
      symbol, start: spans[0].first, end: spans.at(-1).last, expected,
      priced: count("priced"), withheld: count("withheld"), absent: count("absent"),
      longest: Math.max(0, ...spans.filter(s => s.kind === "priced").map(s => s.count)),
      ...windows[horizonOTC],
    };
  });
  issues.sort((a, b) => (a.missing ?? Infinity) - (b.missing ?? Infinity) ||
    b.longest - a.longest || (a.symbol < b.symbol ? -1 : a.symbol > b.symbol ? 1 : 0));
  return {
    ...(horizonOTC === "60" ? { originalSeven: globalThis.EquitAI.otcReview } : {}),
    schema: "oracle-otc-coverage-1", horizon: Number(horizonOTC), settlementSha256,
    reviewed: closeReview.reviewed, source: "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data",
    scope: "Retrospective SEC prior-close references on a US exchange calendar proxy. No trading or backtests.",
    gapDefinitions: {
      absent: "No eligible reference. The January 9, 2025 settlement is mapped to January 8. January 10 is excluded.",
      withheld: "Settlement row retained without a usable price.",
      short: "The reviewed period is shorter than the requested interval.",
    },
    method: "Earliest interval with fewest missing sessions. Ranges cover only that interval. Complete windows overlap.",
    issues,
  };
}
function otcChecks(link) {
  const { cases, calendar, holiday, reviewed, scope } = globalThis.EquitAI.otcReview;
  return `<details id="sevenChecks"><summary>Spirit and Proterra · seven original gaps · one SEC reference restored</summary>
<p>${link(calendar, "NSCC notice A9538")} confirms settlement continued during the January 9 market closure. January 8 has a cent-level reference. January 10 contributes no duplicate.</p>
${table(["Issue", "Session", "SEC prior close", "Settlement checked", "SEC rows that day", "Identity check", "Review", "Public comparisons"],
    cases.map(x => [x.symbol, x.reference, x.secCents === null ? "Open" : usd(x.secCents / 100),
      x.settlementChecked ? link(x.archive, x.settlementChecked) : link(holiday, "Oct 9 · no settlement"),
      x.dateRows.toLocaleString("en-US"), esc(x.identityCheck), x.status,
      Object.entries(x.comparisons).map(([label, url]) => link(url, label)).join(" · ")]))}
${source(reviewed + " · " + esc(scope))}
<p>Row counts cover all securities before filtering. Both the ticker and security identifier were checked. A missing record gives no price or trading-volume information. Select 60 sessions to export the review. Replay the archived evidence locally with <code>python settlements.py /path/to/sec --audit-otc</code>.</p></details>`;
}
function gapPanel(link) {
  const report = gapReport();
  const { issues, horizon } = report;
  const count = status => issues.filter(x => x.status === status).length;
  return `<details id="gapPanel"><summary>Compare OTC histories · ${count("covered")} of ${issues.length} have ${horizon} consecutive prices</summary>
<form id="gapForm" class="fields"><label>Consecutive sessions<select name="horizon">${choose(
    [5,20,60,120].map(n => [n, n + " sessions"]), horizon)}</select></label>
<button>Compare</button>${button("gapExport", "Export gap report")}</form>
<p id="gapCounts">${count("covered")} covered · ${count("gaps")} interrupted · ${count("short")} too short. Select a symbol to inspect all runs and gaps.</p>
<p>Counts cover the entire review period. Absent means no eligible reference. Withheld means a record lacks a usable price. The last two columns show the earliest interval with the fewest gaps. Overlapping windows share observations. Use this comparison only to locate missing evidence.</p>
${table(["Issue", "Priced", "Absent", "Withheld", "Longest run", "Complete windows", "Closest interval", "Missing"],
    issues.map(x => [button("gapIssue:" + x.symbol, x.symbol), x.priced, x.absent, x.withheld,
      x.longest, x.completeWindows, x.status === "short" ? "Too short" : x.first + " – " + x.last, x.missing ?? "—"]))}
${source(link(report.source, "SEC prior-close references") + " · Reviewed " + report.reviewed + " · US exchange calendar proxy · Retrospective only")}
</details>`;
}

let settlementIssue = "IRBTQ";
function settlementPanel(link) {
  const data = globalThis.EquitAI.settlements;
  const { rows, memo } = data[settlementIssue];
  const priced = rows.filter((r) => r[2] !== null);
  return `<section class="card stack" id="settlementPanel">
${heading("Earlier prices & OTC evidence", tag("Retrospective only", "gold"))}
<p>SEC settlement files report the prior day's close when available. The reference session is inferred from the US calendar. No record means no observation. An outstanding fail balance measures unsettled shares, not trading volume or shareholder proceeds.</p>
${otcChecks(link)}
${gapPanel(link)}
<form id="settleForm" class="fields"><label>Issue and market<select name="issue">${choose(
    Object.entries(data).map(([s, v]) => [
      s,
      s +
        " · " +
        (v.memo ? "OTC" : "Listed") +
        " · " +
        v.rows.filter((r) => r[2] !== null).length +
        " prices",
    ]),
    settlementIssue,
  )}</select></label><button>Inspect records</button></form>
${heading(settlementIssue + " · " + priced.length + " prices", tag(rows.length - priced.length + " withheld"))}
<p>${memo ? link(typeof memo === "string" ? memo : "https://infomemo.theocc.com/infomemos?number=" + memo, "OTC symbol evidence") + " · " : ""}${rows[0][0]} to ${rows.at(-1)[0]} · Prices may differ from other sources. Missing or penny-level quotes are withheld. Delayed publication prevents same-day use.</p>
${otcPanel(data[settlementIssue], link)}
<details id="settlementRows"><summary>Inspect settlement dates and source files · newest first</summary>
${table(
  ["Reference session*", "Settlement", "Prior close · USD", "Fail balance", "SEC ZIP"],
  rows
    .slice()
    .reverse()
    .map(([ref, d, c, n, p]) => [
      ref,
      d,
      c === null ? "Withheld" : "$" + (c / 100).toFixed(2),
      n.toLocaleString("en-US"),
      link(secArchive(p), p),
    ]),
)}
</details>
${source(link("https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data", "SEC methodology") + " · * inferred date · Sep 2022 – Nov 2026 archives · reviewed Dec 26, 2026")}
${auditPanel(link)}
<p>Recovery review · ${link("https://closedbanks.fdic.gov/dividends/", "First Republic and Signature Bank")} have no verified final common payout in this review. ${link("https://www.sec.gov/Archives/edgar/data/1466301/000119312523185076/d514612d8k.htm", "Clovis")} reported no distribution at cancellation. Its trustee could issue contingent rights to April 18, 2023 holders if over $250,000 remained after full payment of creditors and claims. Issuance and ultimate recovery remain unverified.</p></section>`;
}

let privateTape = null;
function terminalPanel(link) {
  const cases = globalThis.EquitAI.terminal;
  return `<section class="card stack" id="terminalPanel">${heading("Final listed sessions", tag(cases.reduce((n, x) => n + x.count, 0) + " observations"))}
<p>January 2, 2025 through the last session before suspension. Drawdown measures the largest drop from an earlier closing peak within each window. Excludes distributions and OTC trading. Selected exits only · ranking disabled.</p>
${table(
  [
    "Issue / feed alias",
    "Sessions",
    "Last close date",
    "Suspended",
    "Removed",
    "Drawdown",
    "Legacy common terms",
    "Evidence",
  ],
  cases.map((x) => [
    x.name + " · " + x.symbol + " / " + x.alias,
    x.count,
    x.last,
    x.venue + " · " + x.suspension,
    x.removal || "Unverified",
    num(x.drawdownPct, 2) + "%",
    x.outcome,
    Object.entries(x.sources)
      .map(([k, v]) => link(v, k))
      .join(" "),
  ]),
)}
${source(link("https://getmarkethistory.com/docs/terms", "Market History · terms") + " · consolidated regular sessions · reviewed Dec 26, 2026 · aliases may reflect later renames")}
<p>For private charts run <code>python terminal.py --download ../private-exits</code> once from the repository while the free window covers 2025. For Dec 26–31, 2024 use <code>python terminal.py --earlier --download ../private-bridge</code> while available. The bridge includes two overlapping January sessions. Keep the originals. This view does not upload or save prices.</p>
<form class="fields" id="tapeForm"><label>Original Market History file<input name="file" type="file" accept=".jsonl" required></label><button>Verify and chart</button></form>
${privateTape ? heading(privateTape.name + " · USD", tag("Verified file")) + chart("tapeChart", "Last regular minute in dollars") + source("Market History · last regular minute · " + privateTape.first + " to " + privateTape.last + " · " + privateTape.count + " sessions") + `<form id="forgetTape"><button>Clear private chart</button></form>` : ""}
</section>`;
}

let dailyIssue = "0000872821-WL";
function dailyPanel(link) {
  const { windows, clovis } = globalThis.EquitAI;
  const w = windows.find((x) => x.issue === dailyIssue);
  const money = (c) => "$" + (c / 100).toFixed(2);
  return `<section class="card stack" id="dailyPanel">${heading("Daily closes · exited companies", tag("Retrospective only", "gold"))}
 <p>133 observed closes across three separate windows. No price fills, reinvestment or connection to live trading.</p>
 <form class="fields" id="windowForm"><label>Original company<select name="window">${choose(
   windows.map((x) => [x.issue, x.name]),
   dailyIssue,
 )}</select></label><button>Inspect window</button></form>
 ${heading(w.name, tag(w.rows.length + " sessions"))}
 ${chart("dailyChart", "Historical session close in US dollars")}
 ${source(link(w.source, "SEC distribution table") + " · " + w.publication + " · " + w.first + " to " + w.last + " · USD per share")}
 <p>${link(w.terms.source, "Merger terms")} · ${w.terms.effective} · ${w.terms.perShare} per eligible share. No cash equivalent assumed. The chart ends before the merger.${w.terms.correction ? ` Filing date corrected on ${esc(w.terms.correction.made)} from ${esc(w.terms.correction.recorded)} to ${esc(w.terms.filed)}. ${link(w.terms.correction.source, "Earlier source")}` : ""}</p>
 <details><summary>Check each close against the published running average</summary>
 ${table(
   ["Session", "Close", "Average to date"],
   w.rows.map(([d, c, m]) => [d, money(c), money(m)]),
 )}</details>
 <details><summary>Failed company review · Clovis Oncology · 61 averages excluded</summary>
 <p>${link(clovis.source, "SEC Table A")} reports cumulative averages. These ranges assume integer-cent closes and nearest-cent rounding. They are diagnostic limits only. No assumed closes enter the chart or strategy lab.</p>
 <p>${link("https://www.sec.gov/Archives/edgar/data/1466301/000119312523185076/d514612d8k.htm", "July 2023 cancellation")} · No distribution at that time. Ultimate recovery remains unverified.</p>
 ${table(
   ["Session", "Published average", "Possible low close", "Possible high close"],
   clovis.conditionalBoundsCents.map(([d, l, h], i) => [d, money(clovis.means[i][1]), money(l), money(h)]),
 )}</details>
 <details><summary>Unresolved bank shareholder proceeds</summary><p>${link("https://www.fdic.gov/bank-failures/10543-first-republic-bank-san-francisco-ca-annual.pdf", "First Republic · 10543")} and ${link("https://www.fdic.gov/media/154336", "Signature Bank · 10540")} have liquidation records. A creditor dividend does not establish a common-share payment. Both remain unknown.</p></details>
 </section>`;
}

function discovery() {
  const { audit: a, csv, attribution, source: url, licenseUrl, reviews } = globalThis.EquitAI;
  if (!scoreIndex) {
    scoreIndex = new Map();
    for (const row of csv.trim().split(/\r?\n/).slice(1)) {
      const fields = row.split(","),
        key = fields[1];
      if (!scoreIndex.has(key)) scoreIndex.set(key, []);
      scoreIndex.get(key).push(fields);
    }
    for (const rows of scoreIndex.values()) rows.sort((a, b) => a[0].localeCompare(b[0]));
  }
  const history = scoreIndex.get(scoreSymbol).filter((x) => x[0] <= scoreDay),
    last = history.at(-1),
    exact = last?.[0] === scoreDay;
  const link = (url, label) =>
    `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const cohort = a.cohorts[scoreDay];
  const exits = reviews.exits.map((x) => {
    const rows = scoreIndex.get(x.symbol),
      end = rows.at(-1)[0];
    return [
      link(x.url, x.symbol),
      end,
      x.flag,
      x.suspended,
      x.removal || "Unresolved",
      end >= x.flag ? tag("Review overlap", "gold") : "Ends earlier",
      esc(x.note),
    ];
  });
  const days = Array.from({ length: a.dates }, (_, i) =>
    new Date(Date.UTC(2018, i, 1)).toISOString().slice(0, 10),
  );
  const gap =
    history.length > 1 && days.indexOf(last[0]) - days.indexOf(history[0][0]) + 1 !== history.length;
  main.innerHTML =
    title(
      "Financial Data Discovery Engine",
      "EquitAI · US fundamental scores · January 2018 – December 2023",
      tag("Research only", "gold"),
    ) +
    `<div class="stack"><section class="card">${heading("Monthly score explorer", tag("CC BY 4.0"))}
 <p>${a.rows.toLocaleString("en-US")} observations · ${a.identifiers.toLocaleString("en-US")} ticker strings · ${a.dates} months. No prices or returns.</p>
 <form id="scoreForm" class="fields"><label>Ticker<select name="symbol">${choose(
   [...scoreIndex.keys()].sort().map((k) => [k, k]),
   scoreSymbol,
 )}</select></label>
 <label>Snapshot<select name="day">${choose(
   days.map((k) => [k, k]),
   scoreDay,
 )}</select></label><button>Inspect scores</button></form>
 ${heading(scoreSymbol + " · " + scoreDay, exact ? tag("Composite " + last[7] + " / 100") : tag("No observation", "gold"))}
 ${exact ? table(["Valuation", "Growth", "Quality", "Strength", "Income", "Continuous"], [last.slice(2, 7).concat(last[8])]) : "<p>Missing scores are never carried forward.</p>"}
 ${reviews.exits.some((x) => x.symbol === scoreSymbol && scoreDay >= x.flag) ? "<p>Exit review required. Do not assume this security could be traded.</p>" : ""}
 ${
   history.length > 1 && !gap
     ? chart("scorePath", "Four-pillar composite")
     : history.length
       ? table(
           ["Observed", "Composite"],
           history.map((x) => [x[0], x[7]]),
         )
       : ""
 }
 ${source(`${link(url, attribution)} · ${link(licenseUrl, "Terms")} · Original scores through ${scoreDay}. Oracle adds audit annotations. Income is excluded from the composite.`)}
 </section>${settlementPanel(link)}${terminalPanel(link)}${dailyPanel(link)}<section class="card" id="attrition">${heading("Survivorship check", tag("Ranking denied", "gold"))}
 <p>Retrospective comparison · ${scoreDay} to ${a.end} · EquitAI</p>
 ${table(["Starting tickers", "Still present at end", "Absent at end", "Gap then return"], [[cohort.original, cohort.presentAtEnd, cohort.absentAtEnd, cohort.gapThenReturn]])}
 <p>Filtering for final membership would drop ${num((100 * cohort.absentAtEnd) / cohort.original, 1)}% of the starting cohort. Gaps can overlap either group. Tickers may be reused. Absence alone establishes neither delisting nor loss.</p></section>${issueEvidence(link)}<section class="card">${heading("Evidence gaps", tag("Backtests blocked", "gold"))}
 <p>${a.blockers.map(esc).join(" · ")}. The publisher uses restated figures. Source filings cannot be tied to individual scores.</p>
 <p>Retrospective review · ${reviews.checked} · Eight SEC records. Timing compares calendar dates only. It cannot establish intraday availability.</p>
 ${table(
   ["Ticker", "SEC filing", "Period end", "Accepted (ET)", "Filed", "Relative to " + scoreDay],
   reviews.filings.map((f) => [
     f.symbol,
     link(f.url, f.form + " · " + f.id),
     f.period,
     f.accepted,
     f.filed,
     f.filed > scoreDay ? "Filed later" : f.filed === scoreDay ? "Same day" : "Filed earlier",
   ]),
 )}
 ${heading("Exit checks · full sample")}<p>Last score, regulatory events and exchange removal can fall months or years apart. See Security history for confirmed gross amounts. First Republic and Signature Bank remain unresolved. A receivership dividend to creditors does not establish a shareholder payout.</p>
 ${table(["Notice", "Last score", "Review from", "Suspension", "Removal per notice", "Check", "Context"], exits)}
 </section><section class="card">${heading("Discover sources")}
 <p>Run <code>python discovery.py --search equitai --out leads.json</code> to query Hugging Face and GitHub, or use <code>--inspect sample.csv</code> instead of <code>--search equitai</code> for an offline audit. A code license does not establish data rights.</p>
 <form id="receiptForm" class="fields"><label>Local JSON receipt<input name="file" type="file" accept=".json" required></label><button>Review receipt</button></form>${discoveryReceipt}
 </section></div>`;
  const w = globalThis.EquitAI.windows.find((x) => x.issue === dailyIssue);
  redraw = () => {
    const group = globalThis.EquitAI.settlements[settlementIssue];
    if (group.memo) {
      const run = runsFor(group)[selectedRun];
      const rows = group.rows.slice(run.offset, run.offset + run.count);
      plot(
        "otcChart",
        rows.map((r) => r[0]),
        [{ data: rows.map((r) => r[2] / 100), label: "SEC prior close" }],
        (v) => "$" + num(v, 2),
        240,
        { points: true },
      );
    }
    if (privateTape)
      plot(
        "tapeChart",
        privateTape.rows.map((r) => r.timestamp.slice(0, 10)),
        [{ data: privateTape.rows.map((r) => r.close), label: "Close" }],
        (v) => "$" + num(v, 2),
        240,
      );
    plot(
      "dailyChart",
      w.rows.map((r) => r[0]),
      [{ label: "Close", data: w.rows.map((r) => r[1] / 100) }],
      (v) => "$" + num(v, 2),
      240,
      { points: true },
    );
    plot(
      "scorePath",
      history.map((r) => r[0]),
      [{ data: history.map((r) => +r[7]), label: "Composite" }],
      (v) => num(v, 1),
      240,
      { points: true },
    );
  };
  redraw();
  exportData = {
    retrospectiveWindow: w,
    attribution,
    url,
    licenseUrl,
    audit: a,
    reviews,
    vintageReview: { evidenceIssue, evidenceDay, evidenceQty, retrospective: globalThis.EquitAI.vintages },
    scoreSymbol,
    scoreDay,
    columns: csv.split("\n", 1)[0],
    history,
  };
}

function regimes() {
  const R = globalThis.Regimes,
    P = globalThis.EcbHistory;
  const data = R.observations(P, fx.code, fx.period),
    results = R.compare(data, fx.bps);
  const active = results[fx.rule],
    hold = results[0],
    dates = [data[0].entry, ...data.map((r) => r.date)];
  const stress = [0, 5, 20].map((cost) => ({
    cost,
    rows: cost === fx.bps ? results : R.compare(data, cost),
  }));
  const select = (label, name, list, val) =>
    `<label>${label}<select name="${name}">${choose(list, val)}</select></label>`;
  const rate = (v) => (v === null ? "—" : num(v * 10000, 3));
  const span = dates[0] + " – " + dates.at(-1);
  main.innerHTML =
    title(
      "Market regimes",
      "Historical FX · EUR measured in " + fx.code + " · Research only",
      tag("No live execution", "gold"),
    ) +
    `<div class="stack"><section class="card">
 <form id="regimeForm" class="fields">
 ${select(
   "Quote currency",
   "code",
   P.codes.map((c) => [c, "EUR / " + c]),
   fx.code,
 )}
 ${select(
   "Scoring window",
   "period",
   [
     ["Full sample", "Full sample"],
     ["Early", "Through 2007"],
     ["Middle", "2008 – 2019"],
     ["Recent", "2020 onward"],
   ],
   fx.period,
 )}
 ${select("Rule", "rule", R.rules.map((v, i) => [i, v]).slice(1, 4), fx.rule)}
 ${select(
   "Cost per conversion",
   "bps",
   [0, 5, 20].map((b) => [b, b + " bp"]),
   fx.bps,
 )}
 <button class="primary">Compare</button></form></section>
 <div class="metrics">${metric("Annualized return", pct(active.cagr), active.rule, tone(active.cagr))}${metric("Passive EUR", pct(hold.cagr), "Same conversion cost")}${metric("Worst drawdown", pct(active.dd), "Daily observations", "neg")}${metric("Euro exposure", pct(active.exposure), num(active.sides, 0) + " conversions")}</div>
 <section class="card stack">${heading("Growth of 100 " + fx.code, tag(num(data.length, 0) + " intervals"))}
 ${legend([
   [active.rule, "accent"],
   ["Hold EUR", "violet"],
 ])}
 ${chart("fxPath", "Simulated FX growth")}
 ${source("Source: ECB statistics · " + span + " · Oracle simulation · captured " + esc(P.captured.slice(0, 10)) + ' · <a target="_blank" rel="noopener" href="https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html">Reference rates ↗</a>')}
 <p>Reference rates are informational. These hypothetical conversions omit interest on both currencies, taxes and actual execution. All windows have been inspected.</p></section>
 <section class="card stack">${heading("Rule comparison")}
 ${table(
   ["Rule", "Net change", "Annualized", "Drawdown", "Conversions", "95% excess log interval"],
   results.map((r) => [
     r.rule,
     pct(r.total),
     pct(r.cagr),
     pct(r.dd),
     r.sides,
     r === hold ? "Baseline" : r.hac.map((v) => pct(v)).join(" to "),
   ]),
 )}
 <p>Annualized log return difference versus holding EUR. Approximate 95% intervals allow for 21 lags of serial dependence and exclude any correction for trying multiple rules. Treat comparisons as exploratory.</p></section>
 <section class="card stack">${heading("When did the rules work?")}
 ${table(
   ["Regime", "Intervals", ...R.rules.slice(0, 4)],
   R.states.map((s) => [
     s,
     hold.groups[s].n,
     ...results.slice(0, 4).map((r) => rate(r.groups[s].perSession)),
   ]),
 )}
 <p>Geometric basis points per interval in each state, including costs. Stress takes priority at 12% annualized volatility over 20 changes. Otherwise the prior 63-session return above +3% is rising, below −3% falling, and the rest range.</p></section>
 <section class="card stack">${heading("Cost sensitivity · annualized")}
 ${table(
   ["Per conversion", ...R.rules.slice(0, 4)],
   stress.map(({ cost, rows }) => [cost + " bp", ...rows.slice(0, 4).map((r) => pct(r.cagr))]),
 )}
 <p>Trend holds EUR above its 200-observation average. Momentum holds after a 63-session gain. Reversal holds after a 20-session loss. Otherwise each stays in quote currency. Rules and regime labels use observations through one publication before simulated conversion. Each window starts in cash and closes out at the end.</p>
 <details><summary>Data receipt</summary><p>${num(P.rows.length, 0)} ECB observations per currency · ${P.rows[0][0]} – ${P.rows.at(-1)[0]} · ${esc(P.captured)}</p><p style="overflow-wrap:anywhere">Panel SHA-256 · ${esc(P.sha256)}</p></details></section></div>`;
  redraw = () =>
    plot(
      "fxPath",
      dates,
      [
        { data: active.curve.map((x) => 100 * x), label: active.rule },
        { data: hold.curve.map((x) => 100 * x), label: "Hold EUR", c: "violet" },
      ],
      (v) => num(v),
      260,
    );
  redraw();
  exportData = {
    source: "ECB statistics",
    url: P.url,
    sha256: P.sha256,
    captured: P.captured,
    settings: fx,
    dates,
    states: data.map((d) => d.state),
    results,
    costs: stress.map(({ cost, rows }) => ({ cost, annualized: rows.map((r) => r.cagr) })),
  };
}

// Only the practice tools use these files. Nothing in the managed account asks for one.
const ownPrices = () => `<details class="card" id="ownPrices"><summary>Use your own prices</summary><div class="stack"><p>One instrument per file. Use authorized, unadjusted and corporate-action-free research windows. Oracle checks the input structure. It cannot verify external licenses, revisions or missing delistings.</p>
 <div>${button("sample", ico("download") + " Synthetic CSV example")}</div>
 ${connected ? `<form class="stack" id="upload"><label>CSV · maximum 4 MiB<input name="file" type="file" accept=".csv,text/csv" required></label><div class="fields"><label>Series name<input name="name" maxlength="80" required></label><label>As of<input type="date" name="asOf" max="${safeToday()}" required></label></div><label>Source and version<input name="source" maxlength="500" required></label><label>Usage rights or license<input name="license" maxlength="240" required></label><button class="primary">Validate and store locally</button></form>` : "<p>Extract the full package to validate and store CSV files in SQLite.</p>"}
 <small>date,open,high,low,close,volume · ascending ISO dates · two decimal places at most · whole volume</small></div></details>`;

function lab() {
  const { strategy, fast, slow, bps, initial, exposure } = config,
    cut = Math.floor(0.8 * bars.length);
  let html = title(
    "Strategy lab",
    "Long only · Next open execution · No leverage",
    button("go:data", ico("data") + " Data sources"),
  );
  html += `<div class="gridy"><section class="card stack"><div class="split">${tag(esc(dataset.name), "gold")}<small>First 80% for development · Final 20% scored separately</small></div>
 <form class="stack" id="test"><div class="fields"><label>Rule<select name="strategy">${choose(Object.entries(strategies), strategy)}</select></label>${input("Fast · sessions", "fast", fast, 2, 1999)}${input("Slow · sessions", "slow", slow, 3, 2000)}${input("Cost · bp per fill", "bps", bps, 0, 1000, 0.01)}${input("Capital · USD", "initial", initial, 1, 1000000000, 0.01)}${input("Entry budget · %", "exposure", Math.round(exposure * 10000) / 100, 0, 100, 0.01)}</div>
 <div class="split"><span class="small">Prior volume cap 1% · Whole shares · Pre-tax · Cash earns 0%</span><button class="primary">Run experiment ${ico("arrow")}</button></div></form>
 <div class="split"><small>Recorded runs ${trials.runs} · Failed ${trials.failures} · Robustness checks ${trials.stresses} · Final scores ${trials.reveals}</small>${trials.reveals ? tag("Final window already viewed", "gold") : ""}</div></section>`;
  html += ownPrices();
  if (!result) {
    html += `<section class="card stack"><h2>Can the rule beat a passive position?</h2><p>${barinfo()} · ${num(bars.length, 0)} bars. Each run uses the same entry budget and costs for the benchmark. Signals are computed at the close, then executed at the next open if liquidity permits.</p><p>Test one idea at a time. Choosing the best of many runs can overstate the evidence. Logged runs are exploratory. A separately collected future period is required for confirmation.</p></section>`;
    exportData = { dataset, config };
    main.innerHTML = html + "</div>";
    return;
  }
  const { metrics: m, trades, curve } = result,
    dev = bars.slice(0, cut);
  html += `<div class="small">Last run · ${fast} / ${slow} sessions · ${num(bps)} bp · ${usd(initial)} · ${pct(exposure)} entry budget</div><div class="split"><h2>${strategies[strategy]} · Development</h2>${tag("Exploratory", "gold")}</div>
 <div class="metrics">${metric("After costs", pct(m.total), actionRows ? "Including dividends" : "Price return", tone(m.total))}${metric("Buy and hold", pct(m.benchmark), "Same starting budget")}${metric("Excess return", pp(m.excess), "Percentage points", tone(m.excess))}${metric("Max drawdown", pct(m.maxDD), "Peak to trough", "neg")}</div>
 <div class="columns"><section class="card">${heading(
   "Account value",
   legend([
     ["Strategy", "accent"],
     ["Passive", "violet"],
   ]),
 )}${chart("equity", "Equity path versus passive position")}${source(barinfo(dev))}</section>
 <section class="card">${heading("Money microscope")}${lines([
   ["Ending value", usd(curve.at(-1).equity)],
   ["Net P&L", usd(curve.at(-1).equity - initial)],
   ["Execution costs", usd(m.costs)],
   ["Turnover", pct(m.turnover)],
   ["Fills", trades.length],
   ["Annualized volatility", pct(m.vol)],
   ["Sharpe · 0% hurdle", num(m.sharpe)],
 ])}</section></div>`;
  if (tests) {
    const h = tests.holdout;
    html += `<section class="card">${heading("Walk-forward validation", tag("Fresh cash each fold"))}${table(
      ["Period", "Rule", "Passive", "Excess", "Drawdown", "Cost"],
      [...tests.folds, ...(h ? [h] : [])].map((f, i) => [
        `${i === tests.folds.length ? "Final · " : ""}${f.start} → ${f.end}`,
        pct(f.total),
        pct(f.benchmark),
        `<span class="${tone(f.excess)}">${pp(f.excess)}</span>`,
        pct(f.maxDD),
        usd(f.costs),
      ]),
    )}<hr>
 ${h ? `<div class="note"><b>Final fifth · ${pp(h.excess)} vs passive.</b> Paired block resampling puts the 95% excess interval at ${pp(h.ci[0])} to ${pp(h.ci[1])}. ${h.ci[0] <= 0 && h.ci[1] >= 0 ? "The interval includes zero." : ""} This window has been viewed. Reuse is exploratory.</div>` : `<div class="split"><p>Opening the reserved window logs the choice. Repeated views weaken the test.</p>${button("reveal", "Score final fifth")}</div>`}</section>`;
  } else
    html += `<div class="note">Insufficient history for independent folds. Use a longer series or shorter windows.</div>`;
  html += `<details class="card"><summary>Risk, model calibration and fill history</summary><div class="columns equal"><div>${lines(
    [
      ["CAGR", pct(m.cagr)],
      ["Downside deviation", pct(m.downside)],
      ["Sortino", num(m.sortino)],
      ["Calmar", num(m.calmar)],
      ["Beta", num(m.beta)],
      ["Annualized alpha", pct(m.alpha)],
      ["Recovery date", m.recoveryDate || "—"],
    ],
  )}</div><div>${lines([
    ["Historical VaR 95%", pct(m.var95)],
    ["Expected shortfall 95%", pct(m.es95)],
    ["Win rate · closed trades", pct(m.winRate)],
    ["Profit factor", num(m.profitFactor)],
    ["Expected value", usd(m.expectedValue)],
    ["Brier score · logistic", num(m.brier, 4)],
    ["Forecasts", m.nForecasts],
  ])}</div></div><hr>${table(
    ["Signal", "Fill", "Side", "Quantity", "Price", "Cost", "Cash"],
    trades.map((t) => [t.signalDate, t.date, t.side, t.qty, usd(t.price), usd(t.cost), usd(t.cash)]),
  )}</details>`;
  if (tests)
    html += `<section class="card stack"><h2>Does the result survive extra tests?</h2><p>Compare the last development fold across five rules and stress the cost assumption. Holm adjustment covers this fixed family only.</p>${
      stress
        ? table(
            ["Rule", "Excess", "Raw p", "Adjusted p"],
            stress.family.map((r) => [strategies[r.strategy], pp(r.excess), num(r.p, 3), num(r.pHolm, 3)]),
          ) +
          table(
            ["Cost per fill", "Net", "Passive", "Excess"],
            stress.costs.map((r) => [bp(r.bps), pct(r.total), pct(r.benchmark), pp(r.excess)]),
          )
        : button("stress", "Run robustness checks")
    }</section>`;
  main.innerHTML =
    html +
    `<p>Single-asset diagnostics only. ${actionRows ? "Dividends accrue on ex-date and settle on payment. Splits apply before the open." : "Dividends and splits excluded."} Taxes and delistings excluded. No evidence of a deployable edge.</p></div>`;
  if (actionRows) {
    const ledger = curve.filter((v) => v.earned || v.paid || v.split[0] !== v.split[1]);
    main.insertAdjacentHTML(
      "beforeend",
      '<section class="card">' +
        heading("Corporate actions · strategy") +
        table(
          ["Date", "Split", "Earned", "Settled", "Outstanding", "Closing shares"],
          ledger.map((v) => [
            v.date,
            v.split.join(":"),
            usd(v.earned),
            usd(v.paid),
            usd(v.receivable),
            v.shares,
          ]),
        ) +
        "<p>Cash dividends earned through this window · " +
        usd(curve.at(-1).dividends) +
        "</p></section>",
    );
  }
  const bench = Q.run(dev, { ...config, strategy: "hold" }, actionRows?.slice(0, dev.length));
  redraw = () =>
    plot(
      "equity",
      curve.map((r) => r.date),
      [
        { data: curve.map((r) => r.equity), label: "Rule", f: usd },
        { data: bench.curve.map((r) => r.equity), label: "Hold", c: "violet", f: usd },
      ],
      (x) => usd(x, 0),
      282,
    );
  redraw();
  exportData = {
    engine: Q.version,
    benchmarkCurve: bench.curve,
    dataset,
    config,
    metrics: m,
    tests,
    stress,
    curve,
    trades,
    trials,
    calibration: result.calibration,
    forecasts: result.forecasts,
  };
}
async function experiment(form) {
  const cfg = Object.fromEntries(new FormData(form));
  for (let k of ["fast", "slow", "bps", "initial", "exposure"]) cfg[k] = Number(cfg[k]);
  cfg.exposure = Number((cfg.exposure / 100).toFixed(6));
  const ctx = { version: Q.version, dataset: dataset.id, config: cfg },
    dev = bars.slice(0, Math.floor(0.8 * bars.length));
  let r,
    e = null;
  try {
    if (dev.length < 2) throw Error("At least two development bars are needed. Import a longer series.");
    if (!["cash", "hold"].includes(cfg.strategy) && dev.length < cfg.slow + 1)
      throw Error(
        "History is shorter than the selected warmup. Use a longer series or shorten the windows.",
      );
    r = Q.run(dev, cfg, actionRows?.slice(0, dev.length));
    if (bars.length >= 160 && dev.length >= cfg.slow + 60)
      e = Q.evaluate(bars, cfg, { reveal: false, rows: actionRows });
  } catch (err) {
    await log("experiment", { ...ctx, failed: err.message });
    await countTrials();
    lab();
    throw err;
  }
  await log("experiment", { ...ctx, development: r.metrics, folds: e?.folds || [] });
  result = r;
  tests = e;
  stress = null;
  config = cfg;
  await countTrials();
  lab();
  toast("Development run recorded.");
}

let delay = 20,
  eventAt = 90,
  lastScore = null;
const lastReplay = () => Math.max(0, Math.floor(bars.length * 0.8) - 1);
function machine() {
  const b = bars[replay],
    view = bars.slice(Math.max(0, replay - 59), replay + 1),
    m = Math.max(0, replay - 20),
    momentum = b.close / bars[m].close - 1;
  const lag = Science.latency(demo, eventAt, delay, 20, 10);
  const hint = actionRows
    ? "Raw candles include corporate actions. Price-only direction can be misleading. Use the strategy lab for economic returns."
    : replay < 20
      ? "ABSTAIN · Fewer than 20 prior sessions."
      : `The close ${momentum === 0 ? "was unchanged" : momentum > 0 ? "rose" : "fell"} ${pct(Math.abs(momentum))} over 20 sessions. A price change alone cannot justify an order.`;
  const lock = forecast !== null;
  main.innerHTML =
    title(
      "Market replay",
      "Step through the development sample using only bars through the selected close.",
      tag(esc(dataset.name), "gold"),
    ) +
    `<div class="gridy"><section class="card"><div class="split"><h2>${date(b.date, true)} &nbsp; ${usd(b.close)}</h2><div class="row">${icon("step:-1", "left", "Previous bar", !replay || lock ? "disabled" : "")}<button type="button" data-action="step:1" ${replay >= lastReplay() ? "disabled" : ""}>${lock ? "Score prediction" : "Next bar"} ${ico("right")}</button></div></div>
 <div class="legend"><span>Open ${usd(b.open)}</span><span>High ${usd(b.high)}</span><span>Low ${usd(b.low)}</span><span>Volume ${num(b.volume, 0)}</span></div>${chart("candles", "Daily candles")}
 <input aria-label="Replay cutoff" type="range" id="cursor" min="0" max="${lastReplay()}" value="${replay}" ${lock ? "disabled" : ""}>${source(esc(dataset.name) + " · " + esc(dataset.source) + " · " + view[0].date + " – " + b.date + " · No trading calendar inferred")}</section>
 <div class="columns equal">
 <div class="card stack"><h2>Technician at the close</h2><p>${hint}</p><p>Only the current and earlier bars feed this reading. Historical revisions may be embedded in imported files. The replay excludes pretrained models.</p></div>
 <div class="card stack"><h2>Will the next ${actionRows ? "raw " : ""}close be higher?</h2>
 ${lock ? `<p>Recorded ${pct(forecast.probability, 0)}. Advance one bar to evaluate the call.</p>` : replay >= lastReplay() ? "<p>End of development window. Move the cursor back to study another period.</p>" : `<form id="predict" class="fields">${input("Your probability · %", "chance", 50, 0, 100)}<button class="primary">Commit prediction</button></form>`}
 ${lastScore ? `<p>${lastScore.date} · ${lastScore.up ? "Higher" : "Flat or lower"} · Brier score ${num(lastScore.brier, 4)}. Lower is better. A 50% call scores 0.25.</p>` : ""}</div></div>
 <section class="card stack"><div class="split"><h2>Disclosure lag experiment</h2>${tag("Separate fictional event · LAB", "gold")}</div>
 <p>If a trade becomes public later, the original entry price is unavailable. Compare the hindsight result to a next-open copy with the same exit and 10 bp per side. Delay is measured in synthetic sessions.</p>
 <form class="fields" id="lag">${input("Original bar index", "position", eventAt, 0, 600)}${input("Publication delay", "delay", delay, 0, 90)}<button>Compare timing</button></form>
 ${table(
   ["Entry rule", "Entry", "Exit", "After costs"],
   [
     ["Original close · hindsight", lag.event, lag.end, pct(lag.hindsight)],
     ["First open after disclosure", lag.entry, lag.end, pct(lag.copy)],
   ],
 )}
 <p>Visible after ${lag.release} close · Difference ${pp(lag.gap)}. The copy has a shorter holding period. No political transactions were imported.</p>
 ${source("LAB · seed 42 · event plus delay plus 20 sessions · No volume constraint on this unit-return illustration")}</section></div>`;
  redraw = () =>
    plot(
      "candles",
      view.map((r) => r.date),
      [],
      (x) => usd(x),
      278,
      { bars: view },
    );
  redraw();
  exportData = {
    dataset,
    through: b.date,
    view,
    forecast,
    lastScore,
    separateSyntheticExample: { lag, eventAt, delay },
  };
}
function planner() {
  if (!wealth) wealth = Science.scenario(plan);
  let p = plan,
    r = wealth;
  const entry = (k, t, min, max, step = 0.01, m = 1) => input(t, k, +(p[k] * m).toFixed(5), min, max, step);
  main.innerHTML =
    title(
      "Wealth simulator",
      "Hypothetical paths in today’s dollars · No personal account data",
      tag("3,000 paths · Seed 1217", "glow"),
    ) +
    `<div class="gridy"><section class="card"><form class="stack" id="plan"><div class="fields">${entry("initial", "Starting cash · $", 0, 1e8)}${entry("reserve", "Held aside · $", 0, 1e8)}${entry("monthly", "Monthly deposit · $", 0, 1e6)}${entry("withdraw", "Monthly draw · $", 0, 1e6)}${entry("years", "Years", 1, 60, 1)}${entry("goal", "Real goal · $", 0, 1e10)}</div>
 <div class="fields">${entry("mean", "Mean return · %", -50, 50, 0.01, 100)}${entry("vol", "Log volatility · %", 0, 100, 0.01, 100)}${entry("fee", "Annual fee · %", 0, 25, 0.01, 100)}${entry("drag", "Tax drag · %", 0, 25, 0.01, 100)}${entry("inflation", "Inflation · %", -5, 25, 0.01, 100)}<button class="primary">Simulate</button></div>
 <div class="row">${[100, 500, 1000, 5000, 10000, 25000, 100000].map((x) => button("balance:" + x, usd(x, 0), "plain")).join("")}<small>Presets change starting cash. Apply with Simulate.</small></div></form></section>
 <div class="metrics">${metric("10th percentile", usd(r.lo, 0), "Real terminal value")}${metric("Median wealth", usd(r.mid, 0), "Real terminal value", "green")}${metric("90th percentile", usd(r.hi, 0), "Real terminal value")}${metric("Reached goal", pct(r.hit, 1), "At year " + p.years)}</div>
 <div class="columns"><section class="card">${heading(
   "Purchasing power",
   legend([
     ["Median", "accent"],
     ["10th – 90th", "blue"],
   ]),
 )}${chart("fan", "Real wealth by year")}${source(`Scenario v1 · ${safeToday()} · ${usd(p.monthly)} monthly · ${pct(p.mean)} return assumption`)}</section>
 <section class="card">${heading("Cash and risk")}${lines([
   ["Contributions incl. start", usd(r.paid, 0)],
   ["Planned withdrawals", usd(r.withdrawals, 0)],
   ["Nominal median", usd(r.nominal, 0)],
   ["Mean fee impact · real", usd(r.feeImpact, 0)],
   ["Below net deposits", pct(r.loss, 1)],
   ["Any missed withdrawal", pct(r.shortfall, 1)],
   ["Mean worst drawdown", pct(r.drawdown, 1)],
   ["Mean longest dip", num(r.underwater, 1) + " mo"],
 ])}</section></div>
 <section class="card stack"><h2>What if a 30% shock comes early?</h2><p>Applying one additional drop to the invested balance before the first month’s deposit gives a mean final value of <b>${usd(r.early, 0)}</b>. The same drop in the last month gives <b>${usd(r.late, 0)}</b>. Both use identical paths and include the untouched cash reserve.</p>
 <details><summary>Model assumptions and limitations</summary><p>Independent monthly lognormal returns, constant parameters, reinvested total return, flat annual fee and tax drags, nominal flows at month end. Cash reserve earns zero and cannot fund withdrawals. A missed withdrawal floors the invested balance at zero. The nominal loss test subtracts funded withdrawals from deposits. Read it alongside the missed-withdrawal rate. Drawdown and longest time underwater use the unit return index, excluding contributions, withdrawals and the reserve. Fee impact includes lost compounding. Tail dependence, actual taxes and regime shifts are absent. Frequencies are conditional on your inputs and are not market forecasts.</p></details>
 <div class="row">${button("extra", "Compare +$200 per month")}${button("savePlan", "Record assumptions")}</div></section></div>`;
  redraw = () =>
    plot(
      "fan",
      r.curve.map((v) => "Y" + v.year),
      ["mid", "lo", "hi"].map((k, i) => ({
        data: r.curve.map((v) => v[k]),
        label: ["Median", "10th", "90th"][i],
        c: i ? "blue" : "accent",
        f: (x) => usd(x, 0),
      })),
      (x) => usd(x, 0),
      290,
      { band: true },
    );
  redraw();
  exportData = { plan, wealth: r };
}
function extra() {
  const r = Science.scenario({ ...plan, monthly: plan.monthly + 200 });
  return `With the last simulated assumptions, adding $200 each month increases median purchasing power by ${usd(r.mid - wealth.mid, 0)} after ${plan.years} years. Goal attainment changes from ${pct(wealth.hit, 1)} to ${pct(r.hit, 1)}. Source · Wealth simulator v1, seed 1217, ${safeToday()}. Hypothetical.`;
}
const links = [
  [
    "Kansas drought",
    "Winter wheat",
    "Field observation",
    "Moderate",
    "USDA reported drought in western Kansas and deteriorating winter wheat condition.",
    "Winter stress alone cannot establish final yield. Spring rainfall can change the outcome.",
    "2022-03-11",
    "https://ers.usda.gov/publications/103489",
    "Compare yield surprises against matched counties after controlling for spring moisture.",
  ],
  [
    "Winter wheat",
    "Flour costs",
    "Plausible mechanism",
    "Low",
    "USDA tracks the share of retail flour attributable to farm wheat.",
    "A local harvest shock can be offset by other regions, inventories and imports.",
    "2023-07-10",
    "https://ers.usda.gov/amber-waves/2023/july/ers-data-products-show-food-at-home-price-inflation-from-producers-to-consumers",
    "Test milling input prices against dated national supply revisions.",
  ],
  [
    "Flour costs",
    "Bread prices",
    "Plausible mechanism",
    "Low",
    "USDA describes processing and distribution costs in the farm-to-retail spread.",
    "Labor, energy and distribution can dominate the cost of wheat. Pass-through may be weak.",
    "2023-07-10",
    "https://ers.usda.gov/amber-waves/2023/july/ers-data-products-show-food-at-home-price-inflation-from-producers-to-consumers",
    "Measure lagged changes in retail bread prices after controlling for labor and energy.",
  ],
];
function map() {
  const [from, to, kind, confidence, evidence, counter, stamp, url, test] = links[edge];
  main.innerHTML =
    title(
      "Exposure map",
      "Follow a Kansas weather shock through the food supply chain.",
      tag("Hypotheses only", "gold"),
    ) +
    `<div class="gridy"><section class="card stack"><div class="graph">${links.map(([name], i) => button("edge:" + i, name, i === edge ? "active" : "") + ico("arrow")).join("")}<span>Bread prices</span></div><p>Choose a starting node to inspect its outgoing link. The chain ends before any company or security.</p></section>
 <section class="card">${heading(from + " → " + to, tag(kind, "glow"))}
 <div class="columns equal"><div class="stack"><h3>Supporting observation</h3><p>${evidence}</p><a href="${url}" target="_blank" rel="noopener noreferrer">USDA Economic Research Service · ${stamp} ↗</a></div>
 <div class="stack"><h3>What could break this link?</h3><p>${counter}</p><p>Confidence in the link · ${confidence}. No causal estimate.</p></div></div><hr>
 <div class="note"><b>Next test.</b> ${test}</div><hr><div class="split"><small>Source checked 2026-12-26 · Publication time unavailable</small>${button("hypothesis", "Record hypothesis")}</div></section>
 <section class="card stack"><h2>Where the evidence ends</h2><p>Company margins depend on contracts, hedges, pricing power and the share of costs exposed. Oracle lacks those inputs here. No company ranking follows from this graph.</p><p>Potential Kansas Frontier Matrix link · Align county exposure, publication dates and source permissions before testing any price relationship. No KFM records have been copied.</p></section></div>`;
  exportData = {
    verifiedOn: "2026-12-26",
    links: links.map(([from, to, kind, confidence, evidence, counter, published, source, test]) => ({
      from,
      to,
      kind,
      confidence,
      evidence,
      counter,
      published,
      source,
      test,
    })),
  };
}

let auditRange = 0;
function forecasts() {
  const series = T.rows.slice(0, index + 1).slice(-auditRange);
  if (series.length < 2) {
    main.innerHTML = title(
      "Forecast audit",
      "A second observation is needed.",
      button("go:overview", "Change date"),
    );
    return;
  }
  const review = Science.rateAudit(series),
    p = review.predictions,
    delta = review.n ? review.baseline - review.brier : null;
  const deltaText =
    delta === null
      ? "ABSTAIN · No scored predictions."
      : `The conditional model ${delta === 0 ? "tied the baseline" : delta > 0 ? "had a lower Brier score by " + num(delta, 4) : "had a higher Brier score by " + num(-delta, 4)}. This is a short retrospective comparison.`;
  const bins = [
    [0, 0.4],
    [0.4, 0.6],
    [0.6, 1.01],
  ].map(([lo, hi]) => {
    const bin = p.filter((x) => x.probability >= lo && x.probability < hi);
    return [
      lo === 0 ? "Below 40%" : lo === 0.4 ? "40% to <60%" : "60% or more",
      bin.length,
      bin.length ? pct(bin.reduce((a, b) => a + b.probability, 0) / bin.length, 1) : "—",
      bin.length ? pct(bin.filter((x) => x.observed).length / bin.length, 1) : "—",
    ];
  });
  main.innerHTML =
    title(
      "Forecast audit",
      "Does yesterday’s direction help predict a rise in the 10Y yield?",
      tabs(
        "auditRange",
        [
          [0, "All dates"],
          [58, "Last 58"],
        ],
        auditRange,
      ) + button("go:overview", official().date + " · Change cutoff"),
    ) +
    `<div class="gridy"><div class="metrics">${metric("Scored observations", review.n, "After 12 dates")}${metric("Model Brier", num(review.brier, 4), "Lower is better")}${metric("Baseline Brier", num(review.baseline, 4), "Past frequency")}${metric("Directional accuracy", pct(review.accuracy, 1), "Threshold above 50%")}</div>
 <section class="card reading stack"><div class="split"><h2>${deltaText}</h2>${tag("Experimental", "gold")}</div><p>A flat yield counts as no rise. For each date, the model counts how often yields rose after the same prior direction. The baseline counts all earlier rises. Each starts with one rise and one non-rise to reduce extreme estimates. The Brier score averages squared probability errors.</p><div class="row">${button("recordAudit", "Record audit")}${source(`${series[0].date} – ${official().date} · Nominal 10Y yield`, T.url)}</div></section>
 ${
   review.n
     ? `<section class="card">${heading(
         "Probability before each observation",
         legend([
           ["Conditional", "accent"],
           ["Baseline", "violet"],
         ]),
       )}${chart("forecast", "Probability of a higher 10-year yield")}${source(`${p[0].date} – ${p.at(-1).date} · Retrospective`, T.url)}</section>
 <section class="card">${heading("Calibration by range")}${table(["Model probability", "Count", "Mean prediction", "Fraction higher"], bins)}<hr><details><summary>Inspect each prediction and outcome</summary>${table(
   ["Through", "Target", "Model", "Baseline", "Rose?"],
   p.map((v) => [v.asOf, v.date, pct(v.probability, 1), pct(v.base, 1), v.observed ? "Yes" : "No"]),
 )}</details></section>`
     : ""
 }
 <div class="note"><b>Why Oracle abstains.</b> These are replays using the current historical snapshot. Actual publication time and revisions are unknown. Yield direction is a different target from a bond’s after-cost return. No model is eligible for promotion.</div></div>`;
  if (review.n) {
    redraw = () =>
      plot(
        "forecast",
        p.map((x) => date(x.date)),
        [
          { label: "Conditional", data: p.map((x) => x.probability), f: (x) => pct(x, 2) },
          { label: "Baseline", data: p.map((x) => x.base), c: "violet", f: (x) => pct(x, 2) },
        ],
        (x) => pct(x, 1),
      );
    redraw();
  }
  exportData = {
    asOf: official().date,
    version: 1,
    source: T.url,
    start: series[0].date,
    target: "next published 10Y par yield higher",
    review,
  };
}

function readings() {
  const r = official(),
    s = spread(r),
    past = T.rows.slice(0, index + 1),
    rank = past.filter((t) => spread(t) <= s).length;
  return [
    [
      "Economist",
      `The 10Y par yield is ${yieldText(r.values[11])}. The 2Y is ${yieldText(r.values[7])}. The gap is ${bp(s)}.`,
      "Observation",
    ],
    [
      "Historian",
      `The 10Y–2Y spread was at or below this value on ${rank} of the ${past.length} observed dates through this session. This is a short historical window.`,
      "Context",
    ],
    [
      "Technician",
      index >= 5
        ? `The 10Y moved ${bp((r.values[11] - T.rows[index - 5].values[11]) * 100)} over five sessions. That describes direction, without estimating expected return.`
        : "Five prior observations are unavailable.",
      "Observation",
    ],
    [
      "Bear",
      "A purchase at a positive yield can still lose market value if yields rise. We have no specific cash flows or duration to estimate that loss.",
      "Objection",
    ],
    [
      "Contrarian",
      "The slope alone cannot distinguish changing policy expectations from a changing term premium. Check independent evidence before assigning a regime.",
      "Objection",
    ],
    [
      "Risk officer",
      "Reject any proposed order. This snapshot contains indicative yields, without a current executable bid, offer, liquidity check or account authorization.",
      "DENY",
    ],
    [
      "Auditor",
      "All readings share one Treasury series. The observation date is known. Release timestamps and revision histories are missing.",
      "Limitation",
    ],
    [
      "Portfolio manager",
      "ABSTAIN. Preserve the observation and test a specific hypothesis against a delayed, investable benchmark before considering allocation.",
      "Decision",
    ],
    [
      "Scientist",
      "Pre-register a horizon, entry timing and reinvestment rules. Compare a rolling bill strategy with duration-matched passive exposure on unseen data.",
      "Experiment",
    ],
    [
      "Teacher",
      "A basis point is one hundredth of one percentage point. Subtract the 2Y yield from the 10Y yield and multiply the difference in percentage points by 100.",
      "Method",
    ],
  ];
}
function council() {
  const cards = readings();
  main.innerHTML =
    title(
      "Research council",
      "Rule-based reviews of one source · No independent votes",
      button("go:overview", official().date + " · Change date"),
    ) +
    `<div class="gridy"><div class="card reading stack"><div class="split"><h2>Does today’s curve justify a position?</h2>${tag("ABSTAIN", "gold")}</div>
 <p>Historical session ${official().date}. There is no verified pricing for a specific security. The risk officer’s refusal takes precedence over any interpretation.</p>${source("Daily nominal par yields · " + official().date, T.url)}
 <div class="row">${button("recordDecision", "Save review")}${button("ask", ico("star") + " Ask Oracle")}${connected ? button("qwen", "Request local Qwen review") : ""}</div></div>
 <div class="columns equal">${cards.map(([name, text, type]) => `<section class="card stack"><div class="split"><h3>${name}</h3>${tag(type, type === "DENY" ? "red" : type === "Objection" ? "gold" : "")}</div><p>${text}</p></section>`).join("")}</div>
 <p>Scout, accountant, quant and investigator company reviews require issuer data. Optional local Qwen can select a challenge to examine. It cannot set prices, alter the decision or issue an order.</p></div>`;
  exportData = { source: T.url, observation: official(), reviews: cards };
}
const topics = [
  "How steep is the curve?",
  "Which strategy beat hold?",
  "What if I add $200 per month?",
  "How could a Kansas drought matter?",
];
const recordTopics = [topics[0], "What are you waiting for?", "Why did you want these orders?", "Am I doing better than the index fund?", "How often have you been wrong?"];
const askTopics = () => connected ? recordTopics : topics;
function ask() {
  dialog(
    "Ask Oracle",
    `<form id="question" class="stack"><label>${connected ? "Your question" : "Local evidence lookup"}<input name="query" placeholder="${connected ? "Ask about your account, forecasts or records" : "Ask about rates, costs, risk or growth"}" required autofocus maxlength="300"></label>
 <div class="row">${askTopics().map((t, i) => button("topic:" + i, t)).join("")}</div><button class="primary">${connected ? "Ask" : "Look up answer"}</button>
 <div id="answer" role="status" class="note stack">${connected ? "Answers come from Oracle’s own records by fixed rules. No AI takes part, and asking changes nothing." : "Questions stay in the browser. This lookup uses rules and the selected evidence."}</div></form>`,
  );
}
let askNumber = 0;
// The records answer first. What they can't answer goes to the older lookup over the research pages.
async function answer(query) {
  if (!connected) return ($("#answer").textContent = lookup(query).join(" · "));
  const number = ++askNumber, found = await api("askOracle", { question: query }), out = $("#answer");
  if (number !== askNumber || !out) return;
  const [kind, msg] = found.kind ? [] : lookup(query);
  if (kind && kind !== "ABSTAIN") return (out.textContent = kind + " · " + msg);
  out.innerHTML = `<p>${esc(found.answer)}</p>${found.link ? '<div><button type="button" id="askLink"></button></div>' : ""}
    ${found.near.length ? `<div class="row">${found.near.map((q, i) => `<button type="button" data-near="${i}">${esc(q)}</button>`).join("")}</div>` : ""}`;
  out.querySelectorAll("[data-near]").forEach((el, i) => { el.onclick = () => {
    $("#question").elements.query.value = found.near[i];
    answer(found.near[i]).catch(reportError);
  }; });
  if (found.articles.length) {
    $("#askLink").parentElement.insertAdjacentHTML("beforebegin", found.articles.map((a) => readingLine(a)).join(""));
    out.querySelectorAll("[data-article] > button").forEach((el) => { el.addEventListener("click", () => modal.close()); });
    readingConnect(out);
  }
  if (!found.link) return;
  $("#askLink").textContent = found.link.label;
  $("#askLink").onclick = () => guard(() => {
    lookBackTo.day = found.link.day || null;
    modal.close();
    return navigate(found.link.page);
  });
}
function lookup(query) {
  let kind = "ANSWER",
    msg = "",
    q = query.toLowerCase();
  if (/\b(trade|execute|buy|sell|invest my|transfer|broker|purchase|password|order)\b/.test(q)) {
    kind = "DENY";
    msg =
      "Oracle cannot place live orders or transfer funds. Paper orders use pretend money and need your approval one at a time.";
  } else if (/my (portfolio|holdings|balance|account)|profit.*real|making me|my money/.test(q)) {
    kind = "ABSTAIN";
    msg = "This lookup has no access to private balances or personal results.";
  } else if (/wheat|kansas|drought|bread/.test(q)) {
    kind = "INVESTIGATE";
    msg =
      "Drought could affect wheat supplies, but processing costs and substitution complicate the link to retail prices. See Exposure map, USDA ERS, March 11, 2022 and July 10, 2023. No company impact is established.";
  } else if (/200|monthly|contribution/.test(q)) {
    if (!wealth) wealth = Science.scenario(plan);
    msg = extra();
  } else if (/yield|curve|spread|treasury|rate/.test(q)) {
    msg =
      readings()[0][1] + " Source · U.S. Treasury, " + official().date + ". Historical, indicative only.";
  } else if (/strategy|beat|benchmark|hold|fees|costs/.test(q) && result) {
    const m = result.metrics;
    msg = `${strategies[config.strategy]} returned ${pct(m.total)} after ${usd(m.costs)} in costs. Passive returned ${pct(m.benchmark)}. Difference ${pp(m.excess)}. Development only · ${dataset.name}, through ${result.curve.at(-1).date}.`;
  } else if (/risk|drawdown/.test(q)) {
    msg =
      "The paper desk limits LAB to 20% of account value after simulated entry costs. Its fixed mark cannot simulate a market crash. See Risk on the paper desk and the wealth shock comparison.";
  } else {
    kind = "ABSTAIN";
    msg = "I have no supported answer. Run a strategy experiment or try one of the questions above.";
  }
  return [kind, msg];
}
function desk() {
  let html = title(
    "Paper desk",
    "Synthetic LAB · Fixed mark · No broker or live execution",
    state
      ? button(
          "stop",
          state.stopped ? "Resume simulation" : "Emergency stop",
          state.stopped ? "" : "danger",
        )
      : tag("Preview only", "gold"),
  );
  if (!connected || !state) {
    main.innerHTML =
      html +
      `<section class="card stack"><h2>Paper accounting runs in the local app</h2><p>The offline preview has no access to the private ledger. Extract the full package and start Oracle to preview an order, confirm a simulated fill or test the emergency stop.</p><p>The simulator begins with $10,000 of hypothetical cash. The fixed instrument is isolated from every imported dataset.</p><div>${button("go:lab", "Open strategy lab " + ico("arrow"), "primary")}</div></section>`;
    return;
  }
  const s = state;
  main.innerHTML =
    html +
    `<div class="gridy">${s.stopped ? '<div class="note red">Emergency stop is active. All fills are disabled and previous previews have expired.</div>' : ""}
 <div class="metrics">${metric("Paper equity", usd(s.equity), "$10,000 starting cash")}${metric("Available cash", usd(s.cash), "No borrowing")}${metric("LAB shares", s.shares, pct(s.exposure) + " exposure")}${metric("Total costs", usd(s.costs), "10 bp per side")}</div>
 <div class="columns equal"><section class="card">${heading("Simulate a market order", tag("LAB only", "gold"))}
 <form id="order" class="stack"><div class="fields"><label>Side<select name="side"><option value="buy">Buy</option><option value="sell">Sell</option></select></label>${input("Whole shares", "qty", 1, 1, 1000)}</div>
 <label>Why take this action?<textarea name="thesis" required maxlength="500" placeholder="Write a testable reason"></textarea></label>
 <label>Exit or invalidation condition<input name="exit" required maxlength="500"></label>
 <button class="primary" ${s.stopped ? "disabled" : ""}>Preview simulation</button></form></section>
 <section class="card">${heading("Risk and reconciliation", tag("Local ledger", "glow"))}
 ${lines([
   ["LAB synthetic close · " + demo.at(-1).date, usd(s.price)],
   ["Position value", usd(s.shares * s.price)],
   ["Cost basis", usd(s.basis)],
   ["Realized P&L", usd(s.realized)],
   ["Unrealized P&L", usd(s.unrealized)],
   ["30% position shock", usd(-0.3 * s.shares * s.price)],
   ["After-cost entry limit", "20%"],
   ["Daily turnover limit", "$10,000"],
 ])}<hr><p>Long only. A 10% cumulative loss locks new purchases. Fills use a fixed fictional close and fees rounded up. Only costs move the balance in this exercise.</p></section></div>
 <div class="note">Historical simulation and local paper accounting are separate. Live quotes, broker synchronization, human-approved live orders and automated execution have no connection here.</div></div>`;
  exportData = {
    book: { ...s, datasets: undefined },
    source: "LAB-42 fixed close",
    date: demo.at(-1).date,
  };
}
function orderPreview(p) {
  preview = p.token;
  dialog(
    "Confirm a simulated fill",
    `<div class="stack"><div class="note"><b>${esc(p.side.toUpperCase())} ${p.qty} LAB · Simulated market</b><br>Fixed fictional close ${demo.at(-1).date}. No live quote. No broker.</div>
 <div>${lines([
   ["Unit price", usd(p.price)],
   ["Amount", usd(p.amount)],
   ["Estimated cost", usd(p.cost)],
   ["Cash movement", usd(p.side === "buy" ? -p.total : p.total)],
   ["Available cash", usd(state.cash) + " → " + usd(p.cashAfter)],
   ["Exposure", pct(p.before) + " → " + pct(p.after)],
 ])}</div>
 <p>Thesis · ${esc(p.thesis)}<br>Exit · ${esc(p.exit)}</p><p>Paper rules passed at ${p.asOf}. Valid for 60 seconds. No market liquidity or execution quality is implied.</p><div class="split">${button("close", "Cancel")}${button("confirm", "Confirm paper fill", "primary")}</div></div>`,
  );
}

let pack = null,
  auditDate = "2012-01-03",
  exitDate = "2022-10-28",
  exitUnits = 1;
function catalogPanel() {
  const tw = Science.twitter,
    claim = Science.claim(tw, exitDate, exitUnits);
  const audit = pack ? Science.auditDead(pack.delisted, auditDate) : null;
  return `<section class="card stack">${heading("U.S. stock archive", tag("Rankings disabled", "gold"))}
 <form class="fields" id="stockLoad"><label>Local history file<input type="file" name="file" accept=".json" required></label><button>Validate and load</button></form>
 ${
   pack
     ? `<div class="row">${pack.stocks.map((s, i) => button("issue:" + i, s.symbol, s === stock ? "primary" : "")).join("")}</div>
 <p>Private import · ${pack.stocks[0].rows.length} sessions per stock · 2015-01-02 through ${esc(pack.through)}. Four surviving companies. No market-wide inference.</p>
 <details><summary>Model transformations and file receipts</summary>
 ${table(
   ["Stock", "Ex-dates", "Splits", "Bars rounded", "Volume floors"],
   pack.stocks.map((s) => [
     s.symbol,
     ...["dividends", "splits", "roundedBars", "volumeFloors"].map((k) => esc(s[k])),
   ]),
 )}
 <p>Raw OHLC converted to cents. Unadjusted cash dividends are rounded once per position. Historical share volume is estimated by reversing later split factors and rounding down. Keep all exports private.</p>
 ${table(
   ["Source file", "Operator-supplied SHA-256"],
   Object.entries(pack.sha256).map(([k, v]) => [esc(k), esc(v)]),
 )}
 </details>`
     : `<p>Load a private archive from <code>us_history.py</code> or one security from <code>equities.py</code>. Built-in Apple and NVIDIA examples contain selected closes only.</p>
 <details><summary>Build a local archive</summary><p>From the source folder run <code>python us_history.py /path/to/new-folder</code> with a new directory on your data drive. Select the generated oracle-us JSON file above. This optional download uses public EODHD and Alpha Vantage examples for private research.</p></details>`
 }
 </section><section class="card stack">${heading("Survivorship audit", tag("Incomplete universe", "gold"))}
 ${
   audit
     ? `<form id="auditDate" class="fields"><label>Historical date<input type="date" required name="asOf" min="1978-05-01" max="2014-07-10" value="${auditDate}"></label><button>Inspect cohort</button></form>
 <p>Of ${pack.delisted.length} stocks in the July 2014 Alpha Vantage delisted sample, ${audit.overlap.length} had reported listing intervals covering this date. ${audit.removed.length} had already exited. The remainder had not yet listed. Future delisting status cannot be used to pick stocks.</p>
 <details><summary>Symbols in overlapping intervals</summary><p>${audit.overlap.map((r) => esc(r.symbol)).join(" · ") || "None"}</p></details>
 <p>Missing contemporaneous roster, price paths and recovery evidence. No zero returns or automatic deletions.</p>`
     : `<p>Today's tickers omit past failures and acquisitions. A private archive adds an audit of historical listing intervals. Missing outcomes remain unknown.</p>`
 }
 <h3>Delisting case · Twitter common stock</h3>
 <form class="fields" id="terminal"><label>As of close<input type="date" required name="asOf" min="2013-11-07" max="${safeToday()}" value="${exitDate}"></label>${input("Eligible shares", "qty", exitUnits, 1, 1000000)}<button>Check entitlement</button></form>
 ${claim.claim === null ? "<p>Before suspension. No exit claim shown.</p>" : `<p>Gross claim · <b>${usd(claim.claim / 100)}</b> · $54.20 per eligible share. Trading suspended October 28, 2022. The removal notice specified November 8. Receipt of funds is unverified. No cash is credited.</p>`}
 <a href="${tw.source}" target="_blank" rel="noopener noreferrer">NYSE notice filed with the SEC · October 28, 2022 ↗</a>
 </section>`;
}

let stock = Science.apple,
  entry = 0,
  units = 1;
function stocks() {
  const path = Science.equity(stock, entry, units),
    last = path.at(-1),
    money = (v) => usd(v / 100);
  main.innerHTML =
    title(
      "Equity history",
      "Historical closes · No broker connection",
      tag(stock.symbol + " · USD", "glow"),
    ) +
    `<div class="gridy">${catalogPanel()}<section class="card stack"><form id="stockForm" class="fields"><label>Buy at close<select name="entry">${choose(
      stock.rows.map((r, i) => [i, r[0]]),
      entry,
    )}</select></label>${input("Initial shares", "units", units, 1, 1000000)}<button class="primary">Replay holding</button></form>
  <div class="row">${button("resetStock", "Apple")}${button("nvda", "NVIDIA")}${stock.bars && !stock.exit ? button("sendLab", "Open in strategy lab", "primary") : ""}</div>
  <p>${stock === Science.nvidia ? 'NVIDIA · Five selected closes. The 10-for-1 split preceded the one-cent dividend on each new share. <a target="_blank" rel="noopener" href="https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-first-quarter-fiscal-2025">Issuer announcement ↗</a> · <a target="_blank" rel="noopener" href="https://finance.yahoo.com/quote/NVDA/history/">Price history ↗</a>' : stock === Science.apple ? "Seven selected Apple observations. The $0.82 dividend went ex on August 7 and paid August 13. Trading on a 4-for-1 basis began August 31." : "Operator import · Verify all prices and actions independently."} Buying at the ex-date close misses the dividend. Cash stays uninvested.</p></section>
  <div class="metrics">${metric("Starting value", money(path[0].value), path[0].date)}${metric("Ending shares", num(last.shares, 0), "After splits")}${metric("Dividends paid", money(last.cash), "Gross cash")}${metric("Holding return", pct(last.change), "Before fees and taxes", tone(last.change))}</div>
  <section class="card">${heading("Holding value", tag(money(last.value), "glow"))}${path.length > 60 ? "<p>Daily path · table shows endpoints and corporate actions only.</p>" : ""}${chart("stockChart", "Value including accrued dividends at observed closes")}${source(esc(stock.source) + " · " + path[0].date + " – " + last.date + (stock.exit ? " · Exit terms: " + esc(stock.exit.source) : " · Equally spaced observations"))}
  ${table(
    ["Date", "Raw close", "Event", "Shares", "Due", "Paid today", "Cash", "Total"],
    path
      .filter((x, i) => path.length <= 60 || i === 0 || i === path.length - 1 || x.event || x.paid)
      .map((x) => [
        x.date,
        money(x.close),
        x.event,
        x.shares,
        money(x.due),
        money(x.paid),
        money(x.cash),
        money(x.value),
      ]),
  )}</section>
  <section class="card stack"><h2>Evidence and imports</h2>
  ${stock === Science.apple ? `<div class="row"><a href="https://www.apple.com/newsroom/2020/07/apple-reports-third-quarter-results/" target="_blank" rel="noopener">Apple announcement ↗</a><a href="https://www.statmuse.com/money/ask/apple-stock-price-june-2020-to-aug-2020-unadjusted" target="_blank" rel="noopener">Unadjusted prices ↗</a><a href="https://finance.yahoo.com/quote/AAPL/history/" target="_blank" rel="noopener">Ex-date history ↗</a></div>` : ""}
  <p>Load an authorized JSON series in memory. Each row uses date, raw close in cents, dividend cents on ex-date, payment date, split numerator and denominator. Use the example for optional columns. Adjusted data would double count actions. Use equities.py to include daily OHLCV for strategy testing. The selected examples contain closes only.</p>
  <div class="row">${button("exampleStock", "Download example")}</div></section></div>`;
  redraw = () =>
    plot(
      "stockChart",
      path.map((x) => x.date),
      [{ label: "Value", data: path.map((v) => v.value / 100), f: usd }],
      (x) => usd(x, 0),
    );
  redraw();
  exportData = { stock, entry, units, path };
}

function trace() {
  const dataRows = [
    [
      "U.S. Treasury",
      T.asOf,
      `${T.rows.length} × 14 yields`,
      "Historical",
      `<a href="${esc(T.url)}" target="_blank" rel="noopener noreferrer">Source ↗</a>`,
    ],
    [
      "LAB · seed 42",
      demo.at(-1).date,
      `${demo.length} bars`,
      "Synthetic",
      button("use:demo", "Select", "link"),
    ],
    ...(state?.datasets || []).map((d) => [
      esc(d.name),
      d.asOf,
      d.count + " bars",
      "Owner import",
      button("use:" + d.id, "Select", "link"),
    ]),
  ];
  main.innerHTML =
    title(
      "Data & integrity",
      "Separate published evidence, simulated fixtures and local imports.",
      connected ? button("backup", "Create backup") : tag("Offline preview"),
    ) +
    `<div class="gridy"><section class="card">${heading("Source register", tag("Lab · " + esc(dataset.name), "glow"))}${table(["Dataset", "As of", "Coverage", "Type", "Action"], dataRows)}<hr>
 <p>Treasury dates are observation dates. Original release times are unavailable. The included snapshot starts ${T.rows[0].date}. Use the manual refresh tool for later observations.</p>
 <p>To practice with your own price file, open ${button("go:lab", "Strategy lab", "link")}.</p>
 ${state?.datasets.map((d) => `<details><summary>${esc(d.name)} · Provenance</summary><p>${esc(d.source)} · ${esc(d.license)}</p><code>${esc(d.id)}</code></details>`).join("") || ""}</section>
 <div>
 <section class="card stack"><h2>Evidence checks</h2>
 ${state ? `<p>Verified history on load · ${state.events} events. A deep check also revalidates the raw datasets.</p><code>${state.head}</code><div>${button("verify", ico("shield") + " Verify ledger and data")}</div>` : `<p>The preview keeps notes and experiments in memory until reload. Export the journal to retain a copy.</p>`}
 <div class="note">Records and backups are local and unencrypted at the application layer. Use encrypted private storage. Keep credentials, account numbers and private statements out of this research build.</div>
 <p>Automatic refresh and broker connections are off. The local package includes opt-in Treasury refresh, SEC filing tools and a session-only Kalshi market viewer.</p>
 </section></div></div>`;
  exportData = { treasury: T, datasets: state?.datasets || [], selected: dataset, head: state?.head };
}
function journal() {
  const scores = events.filter(
    (e) => e.kind === "prediction" && e.data.type === "outcome" && Number.isFinite(e.data.brier),
  );
  main.innerHTML =
    title(
      "Decision journal",
      connected
        ? "Latest 200 ledger events · UTC · Includes declined simulations"
        : "Session memory · Export before closing the preview.",
      button("saveEvents", "Export journal"),
    ) +
    `<div class="gridy"><div class="columns equal"><section class="card stack"><h2>Capture a decision</h2>
 <form id="note" class="stack"><label>Disposition<select name="disposition"><option>Investigate</option><option>Reject</option><option>Abstain</option><option>Revisit</option></select></label><label>Thesis, counterevidence and next test<textarea name="text" required maxlength="1500"></textarea></label><button class="primary">Save decision</button></form></section>
 <section class="card">${heading("Accountability")}${lines([
   ["Experiments in view", events.filter((e) => e.kind === "experiment").length],
   ["Rejected ideas", events.filter((e) => e.data.disposition === "Reject").length],
   ["Scored predictions", scores.length],
   [
     "Mean Brier score",
     scores.length ? num(scores.reduce((s, e) => s + e.data.brier, 0) / scores.length, 4) : "—",
   ],
 ])}<hr><p>Prediction scores measure replay exercises. They cannot establish prospective forecasting ability. User notes may be unverified.</p></section></div>
 <section class="card">${heading("History", tag(events.length + " records"))}${events.length ? events.map((e) => `<details><summary>#${e.seq} · ${esc(e.kind)} ${esc(e.data.disposition || e.data.type || "")} · ${esc(e.time)}</summary><pre>${esc(JSON.stringify(e.data, null, 2))}</pre><code>${esc(e.hash)}</code></details>`).join("") : "<p>Record an idea, make a replay prediction or run a strategy to start the history.</p>"}</section></div>`;
  exportData = { events };
}

function reportError(e) {
  const msg = e?.message || "Local operation failed.";
  if (modal.open && $("#err")) $("#err").textContent = msg;
  else toast(msg);
}
// Pages with their own script, and the verified data each one needs.
const studies = {
  physical: ["physical", "assetQuality", "creditStudy", "distressStudy", "financing", "returnStudy"],
  radar: ["liquidity"],
  quarterly: ["quarterly"],
  surveillance: ["surveillance", "preservation"],
  timing: ["timing"],
  statement16: ["statement16", "ghost"],
  ghost: ["ghost", "bankruptcy"],
  chronology: ["chronology", "filingReview"],
  population: ["population"],
  trajectory: ["trajectory"],
  proof: ["proof"],
  reconstruction: ["reconstruction"],
  xray: ["xray"],
  coverageLab: ["coverage"],
  recovery: ["recovery"],
  capitalAudit: ["rollover"],
  policy: ["policy"],
  forward55: ["research55"],
  eventDesk: ["eventStudy"],
  cpi: ["cpi"],
  macro: ["macro"],
  economic: ["economic"],
  payroll: ["payroll"],
  allocation: ["allocation"],
};
function openStudy(key) {
  // The station journal is local even though the historical study ships in the public build.
  if (key === "forward55") $('#top [data-action="export"]')?.remove();
  const missing = studies[key].filter((name) => !Object.hasOwn(globalThis.EquitAI, name));
  if (!missing.length && typeof globalThis[key] === "function") return globalThis[key]();
  main.innerHTML =
    title(pages[key], "Study unavailable", tag("ABSTAIN", "gold")) +
    `<section class="card stack"><h2>This study did not load</h2><p>Its files are missing or did not pass their checks, so no results are shown. Restore the original Oracle files and start it again. Other pages and your ledger still work.</p><p>${missing.map((name) => esc(name + " · " + (globalThis.EquitAI.unavailable[name] || "missing"))).join("<br>") || "Page script missing"}</p></section>`;
}
async function navigate(key, top = true) {
  if (!Object.hasOwn(pages, key)) return;
  $("#ksHideBalance")?.click();
  document.body.classList.remove("open");
  const request = ++version;
  page = key;
  frame();
  exportData = {};
  redraw = () => {};
  if (top) window.scrollTo(0, 0);
  if (connected && ["desk", "data", "journal"].includes(key)) {
    main.innerHTML = '<p role="status">Checking local records…</p>';
    let s;
    try {
      s = await api("status");
    } catch (e) {
      if (request !== version) return;
      state = null;
      main.innerHTML =
        '<section class="card stack"><h2>Ledger unavailable</h2><p>' +
        esc(e.message) +
        "</p><p>Local actions are blocked. Reopen the current launch link. If the issue persists, consult the backup and recovery guide before continuing.</p></section>";
      return;
    }
    if (request !== version) return;
    state = s;
  }
  if (key === "physical" && connected) {
    let feed;
    try { feed = await api("fleetReport"); }
    catch { feed = {failed:true}; }
    if (request !== version) return;
    fleetFeed = feed;
  }
  if (key === "lab") await countTrials();
  if (key === "journal") {
    let rows;
    try {
      rows = connected ? (await api("events")).events : memory;
      if (!Array.isArray(rows)) throw Error("Unexpected journal response");
    } catch {
      if (request !== version) return;
      main.innerHTML = '<section class="card stack"><h2>Journal unavailable</h2>' +
        '<p role="alert">Could not load the journal. Retry to read the current records.</p>' +
        button("go:journal", "Retry journal", "primary") + "</section>";
      return;
    }
    if (request !== version) return;
    events = rows;
  }
  if (Object.hasOwn(studies, key)) return openStudy(key);
  ({
    overview,
    stocks,
    lab,
    discovery,
    regimes,
    replay: machine,
    kalshi: kalshiMarkets,
    paperOrders,
    decisions,
    managed,
    letter,
    arena,
    news: newsPage,
    reading,
    moves,
    picture,
    strategies: strategyPage,
    odds: oddsPage,
    forward: forwardLab,
    health: systemHealth,
    connections: connectionsPage,
    settings: settingsPage,
    wealth: planner,
    graph: map,
    forecast: forecasts,
    council,
    desk,
    data: trace,
    journal,
  })[key]();
}
async function localReview() {
  const r = official();
  dialog("Local model review", "<p>Requesting one question from Qwen on this computer…</p>");
  try {
    const response = await api("interpret", { date: r.date });
    await log("note", { type: "model review", ...response });
    if (modal.open && $("#dialogtitle").textContent === "Local model review")
      dialog(
        "Qwen · Research question",
        `<div class="stack">${tag("INVESTIGATE", "gold")}<p>${esc(response.question)}</p><p>The model selected a question from a fixed list. It received public Treasury data only. Source · ${esc(response.date)} · ${esc(response.model)}.</p><code>${esc(response.evidence)}</code></div>`,
      );
  } catch (e) {
    if (modal.open && $("#dialogtitle").textContent === "Local model review")
      dialog(
        "Local review unavailable",
        `<p>ABSTAIN · ${esc(e.message)}</p><p>Rule-based reviews remain available. See the setup guide for enabling the local model.</p>`,
      );
  }
}
async function action(code) {
  const [a, v] = code.split(":");
  if (a === "economy") return changeEconomy(v);
  if (a === "gapExport") return download(gapReport(), "oracle-otc-" + horizonOTC + ".json");
  if (a === "gapIssue") {
    if (!Object.hasOwn(globalThis.EquitAI.settlements, v) || !globalThis.EquitAI.settlements[v].memo)
      throw Error("Unknown OTC symbol");
    settlementIssue = v;
    selectedRun = 0;
    discovery();
    $("#settleForm select").focus();
    $("#settleForm").scrollIntoView({ block: "center" });
    return;
  }
  if (a === "go") return navigate(v);
  if (a === "theme") {
    document.documentElement.classList.toggle("light");
    frame();
    redraw();
    return;
  }
  if (a === "menu") {
    document.body.classList.toggle("open");
    return;
  }
  if (a === "close") {
    modal.close();
    preview = null;
    return;
  }
  if (page === "forward55" && ["export", "json", "print", "saveEvents"].includes(a)) return;
  if (a === "export")
    return dialog(
      "Export this view",
      `<div class="stack"><p>Export the displayed ${pages[page].toLowerCase()} results. Reports can contain research notes or import metadata. Store them privately.</p>${button("json", "Download JSON")}${button("print", "Print or save PDF")}</div>`,
    );
  if (a === "print") {
    modal.close();
    window.print();
    return;
  }
  if (a === "json" || a === "saveEvents") {
    modal.close();
    return download(
      {
        oracle: "0.1",
        view: page,
        generatedAt: new Date().toISOString(),
        researchOnly: true,
        ...exportData,
      },
      "Oracle-" + page + ".json",
    );
  }
  if (a === "day" || a === "heat" || a === "range" || a === "tenor") {
    if (a === "day") index = Math.max(0, Math.min(T.rows.length - 1, index + Number(v)));
    if (a === "heat") [index, tenor] = v.split(",").map(Number);
    if (a === "range") range = Number(v);
    if (a === "tenor") tenor = Number(v);
    overview();
    if (a === "heat") main.querySelector('.heatgrid [tabindex="0"]').focus();
    if (a === "tenor") window.scrollTo(0, 0);
    return;
  }
  if (a === "issue") {
    stock = pack.stocks[+v];
    entry = 0;
    units = 1;
    return stocks();
  }
  if (a === "exampleStock") return download(Science.apple, "AAPL-actions.json");
  if (a === "sendLab") {
    if (forecast) throw Error("Settle the pending prediction first.");
    if (stock.exit) throw Error("Terminal histories are holding-replay only.");
    Q.validate(stock.bars);
    if (
      stock.rows.length !== stock.bars.length ||
      stock.rows.some(
        (r, i) => r[0] !== stock.bars[i].date || r[1] !== Math.round(stock.bars[i].close * 100),
      )
    )
      throw Error("OHLCV and action rows must agree.");
    const raw = new TextEncoder().encode(JSON.stringify([stock.bars, stock.rows]));
    const digest = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", raw)), (v) =>
      v.toString(16).padStart(2, "0"),
    ).join("");
    dataset = {
      name: stock.symbol + (pack?.stocks.includes(stock) ? " · survivor sample" : " · actions"),
      id: "equity-" + digest,
      source: stock.source,
      asOf: stock.bars.at(-1).date,
    };
    bars = stock.bars;
    actionRows = stock.rows;
    result = tests = stress = lastScore = null;
    replay = Math.min(150, lastReplay());
    return navigate("lab");
  }
  if (a === "nvda") {
    stock = Science.nvidia;
    entry = 0;
    units = 1;
    return stocks();
  }
  if (a === "resetStock") {
    stock = Science.apple;
    entry = 0;
    units = 1;
    return stocks();
  }
  if (a === "edge") {
    edge = Number(v);
    return map();
  }
  if (a === "ask") return ask();
  if (a === "topic") {
    $("#question").elements.query.value = askTopics()[v];
    return answer(askTopics()[v]);
  }
  if (a === "auditRange") {
    auditRange = Number(v);
    return forecasts();
  }
  if (a === "recordAudit") {
    const { predictions, ...summary } = exportData.review;
    await log("experiment", {
      type: "10Y forecast audit",
      start: exportData.start,
      asOf: official().date,
      summary,
      version: 1,
      source: T.url,
    });
    return toast("Forecast audit recorded.");
  }
  if (a === "recordDecision") {
    await log("decision", { disposition: "Abstain", ...exportData });
    return toast("Council review recorded.");
  }
  if (a === "qwen") {
    localReview().catch(reportError);
    return;
  }
  if (a === "hypothesis") {
    await log("note", { type: "hypothesis", ...exportData.links[edge] });
    return toast("Hypothesis recorded.");
  }
  if (a === "balance") {
    const f = $("#plan").elements;
    f.initial.value = v;
    f.reserve.value = Math.min(Number(v), Number(f.reserve.value));
    return;
  }
  if (a === "extra") return dialog("Contribution comparison", "<p>" + extra() + "</p>");
  if (a === "savePlan") {
    await log("note", { type: "hypothetical scenario", plan, seed: wealth.seed, realMedian: wealth.mid });
    return toast("Scenario recorded.");
  }
  if (a === "stress" || a === "reveal") {
    const evaluation =
      a === "reveal"
        ? Q.evaluate(bars, config, { rows: actionRows })
        : Q.robustness(bars, config, actionRows);
    await log("experiment", { type: a, dataset: dataset.id, config, evaluation });
    if (a === "reveal") tests = evaluation;
    else stress = evaluation;
    await countTrials();
    if (page === "lab") lab();
    return;
  }
  if (a === "step") {
    const next = Math.max(0, Math.min(lastReplay(), replay + Number(v)));
    if (forecast) {
      if (next !== replay + 1) throw Error("Step forward to score the pending prediction.");
      const up = bars[next].close > bars[replay].close;
      const outcome = { date: bars[next].date, up, brier: Science.grade(forecast.probability, up) };
      await log("prediction", { type: "outcome", call: forecast, ...outcome });
      lastScore = outcome;
      forecast = null;
    }
    replay = next;
    if (page === "replay") machine();
    return;
  }
  if (a === "stop") {
    // "stop:on" can wait behind other work, so it must never resume trading.
    if (v === "on" && state?.stopped) return;
    state = await api("stop", { stopped: v === "on" || !state.stopped });
    preview = null;
    if (page === "desk") desk();
    return;
  }
  if (a === "confirm") {
    const id = preview;
    preview = null;
    modal.close();
    state = await api("confirm", { token: id, approved: true });
    if (page === "desk") desk();
    return toast("Paper fill recorded. No broker contacted.");
  }
  if (a === "sample") {
    const cols = ["date", "open", "high", "low", "close", "volume"];
    return download(
      [cols.join(","), ...demo.map((row) => cols.map((c) => row[c]).join(","))].join("\n"),
      "LAB-synthetic.csv",
    );
  }
  if (a === "use") {
    if (forecast) throw Error("Advance replay one bar to settle your pending prediction first.");
    const d =
      v === "demo"
        ? {
            bars: demo,
            meta: { id: "LAB-42", name: "LAB · synthetic", source: "Seed 42", asOf: demo.at(-1).date },
          }
        : await api("dataset", { id: v });
    Q.validate(d.bars);
    dataset = d.meta;
    bars = d.bars;
    actionRows = null;
    result = tests = stress = lastScore = null;
    replay = Math.min(150, lastReplay());
    return navigate("lab");
  }
  if (a === "backup" || a === "verify") {
    const r = await api(a);
    if (a === "verify" && r.verified !== true)
      return dialog(
        "Verification failed",
        '<p class="red">Stop using this ledger. Preserve the original and verify a separate backup before recovery.</p>',
      );
    return dialog(
      a === "backup" ? "Backup created" : "Verification passed",
      `<p>${a === "backup" ? "Copy the backup and its digest to separate private storage." : "History and raw datasets verified against local receipts."}</p><pre>${esc(JSON.stringify(r, null, 2))}</pre>`,
    );
  }
}
let busy = false;
// One action runs at a time. An emergency stop or a page change that arrives
// meanwhile waits its turn. Other clicks are ignored so nothing runs twice.
const waiting = { stop: null, go: null };
async function guard(fn) {
  if (busy) return;
  busy = true;
  try {
    await fn();
  } catch (e) {
    reportError(e);
  } finally {
    busy = false;
  }
  const next = waiting.stop ? "stop" : "go";
  const queued = waiting[next];
  waiting[next] = null;
  if (queued) await guard(queued);
}
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-action]");
  if (!el || el.disabled) return;
  if (el.dataset.action === "close") {
    modal.close();
    preview = null;
    return;
  }
  const focus = el.matches(":focus-visible"),
    key = el.dataset.action;
  if (busy && key === "stop" && !state?.stopped) {
    waiting.stop = () => action("stop:on");
    return;
  }
  const run = async () => {
    await action(key);
    if (focus && !modal.open) {
      if (key.startsWith("go:")) main.focus({ preventScroll: true });
      else document.querySelector('[data-action="' + key + '"]')?.focus({ preventScroll: true });
    }
  };
  if (busy && key.startsWith("go:")) waiting.go = run;
  else guard(run);
});
document.addEventListener("change", (e) => {
  if (busy) return;
  if (e.target.id === "day") {
    index = Number(e.target.value);
    overview();
    $("#day").focus();
  }
  if (e.target.id === "cursor" && !forecast) {
    replay = Number(e.target.value);
    lastScore = null;
    machine();
    $("#cursor").focus({ preventScroll: true });
  }
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  const form = e.target,
    p = Object.fromEntries(new FormData(form));
  guard(async () => {
    switch (form.id) {
      case "runForm": {
        const group = globalThis.EquitAI.settlements[settlementIssue];
        if (!group.memo || !/^\d+$/.test(p.run) || !runsFor(group)[Number(p.run)])
          throw Error("Invalid period");
        selectedRun = Number(p.run);
        discovery();
        $("#otcChart").scrollIntoView({ block: "center" });
        return;
      }
      case "gapForm":
        if (!["5", "20", "60", "120"].includes(p.horizon)) throw Error("Unknown window");
        horizonOTC = p.horizon;
        discovery();
        $("#gapPanel").open = true;
        $("#gapForm select").focus();
        $("#gapPanel").scrollIntoView();
        return;
      case "settleForm":
        if (!Object.hasOwn(globalThis.EquitAI.settlements, p.issue))
          throw Error("Unknown settlement series");
        settlementIssue = p.issue;
        selectedRun = 0;
        discovery();
        $("#settlementPanel").scrollIntoView();
        return;
      case "forgetTape":
        privateTape = null;
        discovery();
        $("#terminalPanel").scrollIntoView();
        return;
      case "tapeForm": {
        if (!p.file?.size || p.file.size > 300000) throw Error("Select an original daily file");
        const raw = await p.file.arrayBuffer();
        if (!crypto.subtle) throw Error("Open on localhost or in a secure browser context");
        const digest = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", raw)), (b) =>
          b.toString(16).padStart(2, "0"),
        ).join("");
        const match = globalThis.EquitAI.terminal
          .concat(globalThis.EquitAI.earlier)
          .find((x) => x.sha256 === digest);
        if (!match) throw Error("Unknown or changed archive. Chart import denied.");
        if (!form.isConnected) return;
        privateTape = {
          ...match,
          rows: new TextDecoder()
            .decode(raw)
            .trim()
            .split("\n")
            .map((line) => JSON.parse(line)),
        };
        discovery();
        $("#tapeChart").scrollIntoView({ block: "center" });
        return;
      }
      case "windowForm":
        if (!globalThis.EquitAI.windows.some((x) => x.issue === p.window)) throw Error("Invalid window");
        dailyIssue = p.window;
        discovery();
        $("#dailyPanel").scrollIntoView({ block: "center" });
        return;
      case "evidenceForm":
        if (!form.checkValidity() || !Object.hasOwn(globalThis.EquitAI.vintages.issues, p.issue))
          throw Error("Invalid evidence request");
        evidenceIssue = p.issue;
        evidenceDay = p.day;
        evidenceQty = Number(p.qty);
        discovery();
        $("#issueEvidence").scrollIntoView({ block: "center" });
        return;
      case "scoreForm":
        if (!scoreIndex.has(p.symbol)) throw Error("Unknown symbol");
        scoreSymbol = p.symbol;
        scoreDay = p.day;
        return discovery();
      case "receiptForm":
        return readDiscovery(p.file);
      case "stockForm":
        Science.equity(stock, +p.entry, +p.units);
        entry = +p.entry;
        units = +p.units;
        return stocks();
      case "regimeForm":
        fx = { code: p.code, period: p.period, rule: Number(p.rule), bps: Number(p.bps) };
        return regimes();
      case "auditDate":
        Science.auditDead(pack.delisted, p.asOf);
        auditDate = p.asOf;
        return stocks();
      case "terminal":
        Science.claim(Science.twitter, p.asOf, +p.qty);
        exitDate = p.asOf;
        exitUnits = +p.qty;
        return stocks();
      case "stockLoad": {
        if (p.file.size > 8388608) throw Error("Limit 8 MiB");
        const data = JSON.parse(await p.file.text());
        if (data.format === "oracle-us-1") {
          Science.validatePack(data, Q);
          pack = data;
          stock = data.stocks[0];
        } else {
          Science.reviewImport(data, globalThis.EquitAI.vintages);
          Science.equity(data);
          pack = null;
          stock = data;
        }
        entry = 0;
        units = 1;
        return stocks();
      }
      case "test":
        return experiment(form);
      case "plan": {
        const newPlan = {};
        for (let k of Object.keys(plan))
          newPlan[k] = Number(p[k]) / (["mean", "vol", "inflation", "fee", "drag"].includes(k) ? 100 : 1);
        const next = Science.scenario(newPlan);
        plan = newPlan;
        wealth = next;
        planner();
        toast("Updated 3,000 paired scenarios.");
        return;
      }
      case "lag":
        delay = Number(p.delay);
        eventAt = Number(p.position);
        return machine();
      case "predict": {
        const call = {
          type: "forecast",
          dataset: dataset.id,
          at: bars[replay].date,
          probability: Number(p.chance) / 100,
          condition: actionRows
            ? "next raw close higher (ignoring corporate actions)"
            : "next close higher",
        };
        const receipt = await log("prediction", call);
        forecast = { ...call, receipt: receipt.hash };
        lastScore = null;
        machine();
        return;
      }
      case "question":
        return answer(p.query);
      case "note":
        await log("decision", p);
        return navigate("journal", false);
      case "order":
        return orderPreview(await api("preview", { ...p, qty: Number(p.qty) }));
      case "upload": {
        if (p.file.size > 4 * 1024 * 1024) throw Error("CSV exceeds 4 MiB.");
        p.raw = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
          await p.file.arrayBuffer(),
        );
        delete p.file;
        await api("import", p);
        await navigate("data");
        toast("Validated and stored. Select the series to open it.");
        return;
      }
    }
  });
});
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    document.body.classList.remove("open");
    return;
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && !busy && !modal.open) {
    e.preventDefault();
    ask();
  }
});
let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => redraw(), 80);
});
const firstPage = document.body.dataset.start === "forward55" ? "forward55" : "overview";
navigate(connected ? "decisions" : firstPage).catch(reportError);
