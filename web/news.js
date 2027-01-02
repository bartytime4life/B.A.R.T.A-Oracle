"use strict";

// For reading only. Results stay in this tab's memory and never reach the journal, exports or a study.
const newsMemory = { companies: {}, managers: {}, numbers: {} };
const newsFollow = { text: "" };  // A name typed on the Reading page, looked up as soon as this page opens
const newsTickerPage = base => t => /^[A-Z][A-Z0-9]*$/.test(t) ? base + t : "";
const newsSources = [
  ["SEC EDGAR", "https://www.sec.gov/edgar/search/", "Original company filings", "Free"],
  ["Yahoo Finance", "https://finance.yahoo.com/", "Headlines and statements for one stock", "Free, some paid", newsTickerPage("https://finance.yahoo.com/quote/")],
  ["CNBC", "https://www.cnbc.com/markets/", "Daily US market coverage", "Free, some paid", newsTickerPage("https://www.cnbc.com/quotes/")],
  ["Bloomberg", "https://www.bloomberg.com/markets", "Global markets and economic news", "Subscription"],
  ["Reuters", "https://www.reuters.com/business/", "Short, factual business reports", "Subscription for some"],
  ["The Wall Street Journal", "https://www.wsj.com/news/markets", "Deals, companies and policy", "Subscription"],
  ["Seeking Alpha", "https://seekingalpha.com/", "Reader analysis and earnings call transcripts", "Subscription for most", newsTickerPage("https://seekingalpha.com/symbol/")],
  ["Benzinga", "https://www.benzinga.com/", "Fast headlines and analyst rating changes", "Free, some paid", newsTickerPage("https://www.benzinga.com/quote/")],
  ["Unusual Whales", "https://unusualwhales.com/", "Options flow and congressional trades", "Free, most data paid"],
  ["Finviz", "https://finviz.com/", "Market heat map and stock screener", "Free, some paid", t => /^[A-Z][A-Z0-9]*$/.test(t) ? "https://finviz.com/quote.ashx?t=" + t : ""],
];
const newsIndustry = [
  ["ACT Research", "https://www.actresearch.net/", "Industry truck orders and forecasts. Reports are sold"],
  ["FTR", "https://www.ftrintel.com/", "Industry truck orders and freight forecasts. Reports are sold"],
  ["FRED heavy truck sales", "https://fred.stlouisfed.org/series/HTRUCKSSAAR", "Monthly US heavy truck sales. Free"],
];
const newsMeasures = { revenue: "Revenue", capital: "Capital spending", depreciation: "Depreciation", operatingLeases: "New operating leases",
  financeLeases: "New finance leases", commitments: "Purchase commitments", debt: "Debt", cash: "Cash" };
// Invented rows for the offline preview.
const newsSample = {
  overview: { contact: { ready: false, message: "" }, limits: { companies: 25, managers: 5 },
    companies: [{ cik: "0000000001", name: "Sample Widgets Inc.", ticker: "SMPL" }],
    managers: [{ cik: "0000000002", name: "Sample Capital LP" }] },
  numbers: { received: "2026-01-15T15:00:00Z", old: false, hint: "above", ratios: ["1.60", "1.10"],
    periods: [{ start: "2025-01-01", end: "2025-12-31" }, { start: "2024-01-01", end: "2024-12-31" }],
    rows: [["revenue", 5e8, 4.5e8], ["capital", 8e7, 5e7], ["depreciation", 5e7, 45454545], ["operatingLeases", 12e6, 9e6], ["financeLeases"],
      ["commitments", 3e7, 1e7], ["debt", 2e8, 15e7], ["cash", 4e7, 6e7]].map(([key, ...years]) => ({ key, note: "", tags: [],
      years: [0, 1].map(i => years[i] == null ? null : { value: years[i], url: "", filed: `${2026 - i}-02-10`, restated: false }) })) },
  fleet: { stale: true, attempt: null, events: [], first: { DEMO: { day: "2026-01-01", units: 1000 } },
    carriers: { DEMO: { cik: "0000000001", name: "Sample Widgets Inc.", scope: "Invented carrier" } },
    latest: { observed: "2026-01-15", held: [], carriers: { DEMO: { units: 1040, drivers: 990, form: "2026-01-10" } } } },
  company: { received: "2026-01-15T15:00:00Z", more: false, unread: 0, notice: "", signals: { since: "2025-01-15", partial: false, groups: [
      { key: "leadership", name: "Leadership", hidden: 0, rows: [{ form: "8-K", accepted: "2026-01-14T21:10:00Z", url: "", items: [["5.02", "Leadership change"]] }] },
      { key: "deals", name: "Deals", hidden: 0, rows: [] }, { key: "money", name: "Money raised", hidden: 0, rows: [] },
      { key: "retreat", name: "Pulling back", hidden: 0, rows: [{ form: "8-K", accepted: "2025-06-02T20:30:00Z", url: "", items: [["2.05", "Restructuring costs"]] }] }] }, rows: [
    { form: "8-K", accession: "a", accepted: "2026-01-14T21:10:00Z", filed: "2026-01-14", period: "2026-01-14", url: "", items: [["5.02", "Leadership change"], ["9.01", "Financial statements and exhibits"]], amendment: false, amends: null, insider: null, problem: "" },
    { form: "4", accession: "b", accepted: "2026-01-12T22:05:00Z", filed: "2026-01-12", period: "2026-01-09", url: "", items: [], amendment: false, amends: null, problem: "",
      insider: { owners: [{ name: "Example Person", roles: ["Director"] }], issuer: "Sample Widgets Inc.", otherIssuer: false, plan: false, original: null,
        purchases: [{ date: "2026-01-09", code: "P", meaning: "Open-market or private purchase", security: "Common Stock", derivative: false, acquired: true, shares: "1000", price: "12.5", indirect: false }], sales: [],
        other: [{ date: "2026-01-09", code: "A", meaning: "Grant or award", security: "Common Stock", derivative: false, acquired: true, shares: "250", price: "0", indirect: false }] } }] },
  manager: { received: "2026-01-15T15:00:00Z", count: 2, total: "3000000", hidden: 0,
    quarters: [{ period: "2025-12-31", notes: [], filings: [] }, { period: "2025-09-30", notes: [], filings: [] }],
    rows: [{ issuer: "Sample Widgets Inc.", class: "COM", option: "", unit: "SH", shares: "160000", previous: "100000", value: "2000000", change: "More" },
      { issuer: "Invented Foods Co.", class: "COM", option: "", unit: "SH", shares: "50000", previous: null, value: "1000000", change: "New" }] },
};

function newsPage() {
  main.innerHTML = title("News &amp; filings", "Original company filings and links to the press. Articles are under Reading", tag("Reading only", "glow"));
  main.insertAdjacentHTML("beforeend", `<div id="newsDesk" class="stack">
    ${connected ? "" : `<p class="note gold"><b>Invented sample.</b> This preview makes no requests. Start the local app to follow real companies.</p>`}
    <p id="nwStatus" class="note" role="status" hidden></p>
    <section class="card stack" id="nwCompanies"></section>
    <section class="card stack" id="nwSignals"></section>
    <section class="card stack" id="nwTrucks"></section>
    <section class="card stack" id="nwManagers"></section>
    <section class="card stack" id="nwLinks"></section>
    <p>Nothing on this page is advice or evidence. It never feeds a study, forecast or paper trade. Oracle asks for data only when you press a button.</p>
  </div>`);
  const view = $("#newsDesk"), status = $("#nwStatus");
  const clock = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric",
    hour: "numeric", minute: "2-digit", timeZone: "America/Chicago", timeZoneName: "short" });
  const when = value => clock.format(new Date(value));
  const memory = connected ? newsMemory : { companies: { "0000000001": newsSample.company },
    managers: { "0000000002": newsSample.manager }, numbers: { "0000000001": newsSample.numbers } };
  let data = connected ? null : newsSample.overview, busy = false, picked = "", fleet = connected ? null : newsSample.fleet;

  // Only links to the expected site are ever made clickable.
  const link = (url, text, host) => {
    let safe = false;
    try { const u = new URL(url); safe = u.protocol === "https:" && u.hostname === host; } catch {}
    return safe ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${text}<span class="nwHide"> opens in a new tab</span> ↗</a>` : text;
  };
  const filing = (url, text) => link(url, text, "www.sec.gov");
  const amount = value => value == null ? "Not stated" : value.replace(/^\d+/, whole => whole.replace(/\B(?=(\d{3})+$)/g, ","));
  const price = value => value == null ? "Price not stated" : value === "0" ? "No price" : "$" + amount(value);
  const dollars = value => value == null ? "—" : usd(Number(value), 0);

  function say(text, bad = false) {
    status.textContent = text;
    status.hidden = !text;
    status.classList.toggle("red", bad);
  }

  function trades(label, rows) {
    return rows.length ? `<div><b>${label}</b>${table(["Date", "What happened", "Shares", "Price", "Security"], rows.map(t => [
      t.date ? date(t.date, true) : "Not stated",
      esc(t.meaning) + (t.indirect ? "<br><small>Held indirectly</small>" : ""),
      (t.acquired ? "+" : "−") + amount(t.shares), price(t.price),
      esc(t.security) + (t.derivative ? "<br><small>Option or other derivative</small>" : ""),
    ]))}</div>` : "";
  }

  function insider(r) {
    const who = r.owners.map(o => esc(o.name) + (o.roles.length ? ` <small>${esc(o.roles.join(", "))}</small>` : "")).join("<br>");
    const plan = r.plan === null ? "The form does not say whether a pre-arranged 10b5-1 plan was used."
      : r.plan ? "Marked as made under a pre-arranged 10b5-1 plan. The mark covers the whole form, not each trade."
      : "Not marked as a pre-arranged 10b5-1 plan.";
    const none = !r.purchases.length && !r.sales.length && !r.other.length;
    return `<details class="nwInsider"><summary>${r.purchases.length ? "Purchase" : ""}${r.purchases.length && r.sales.length ? " and sale" : r.sales.length ? "Sale" : r.purchases.length ? "" : none ? "Ownership statement" : "No open-market trade"} · ${esc(r.owners[0].name)}${r.owners.length > 1 ? " and others" : ""}</summary>
      <p>${who}</p>${r.otherIssuer ? `<p class="gold">This report is about shares of ${esc(r.issuer)}, which this company owns.</p>` : ""}
      ${trades("Purchases", r.purchases)}${trades("Sales", r.sales)}${trades("Grants, exercises, withholding and other", r.other)}
      ${none ? "<p>This form lists holdings and no transactions.</p>" : `<p>${plan}</p>`}</details>`;
  }

  function filings(company, found) {
    if (!found) return "<p>No filings loaded yet.</p>";
    if (found.error) return `<p class="red">${esc(found.error)}</p>${found.last ? `<p>Last loaded ${when(found.last.received)}.</p>` + filings(company, found.last) : ""}`;
    const urls = new Map(found.rows.map(r => [r.accession, r.url]));
    return `<small>Received ${when(found.received)}${found.more ? ` · Newest ${found.rows.length} filings shown` : ""}</small>
      ${found.notice ? `<p class="gold">${esc(found.notice)}</p>` : ""}
      ${found.unread ? `<p>${found.unread} insider ${found.unread === 1 ? "report has" : "reports have"} not been read yet. Refresh again to read more.</p>` : ""}
      ${found.rows.length ? table(["Accepted by SEC", "Form", "What it says"], found.rows.map(r => [
        when(r.accepted), filing(r.url, `<b>${esc(r.form)}</b>`),
        (r.amendment ? `<p>Amendment · ${r.amends ? filing(urls.get(r.amends), "original filing") : "original not identified"}</p>` : "")
        + (r.items.length ? r.items.map(([code, text]) => `<div>${esc(code)} ${esc(text)}</div>`).join("") : "")
        + (r.insider ? insider(r.insider) : r.problem ? `<p>${esc(r.problem)}</p>` : r.items.length || r.amendment ? "" : esc(formNames[r.form.replace("/A", "")] || "Open the filing to read it")),
      ])) : "<p>No recent filings of the kinds shown here.</p>"}`;
  }
  const formNames = { "10-K": "Annual report", "10-Q": "Quarterly report", "20-F": "Annual report, foreign company",
    "6-K": "Update, foreign company", "8-K": "Major event", "NT 10-K": "Late annual report notice", "NT 10-Q": "Late quarterly report notice",
    "S-1": "Registration to sell securities", "S-3": "Registration to sell securities", "S-3ASR": "Registration to sell securities",
    "S-4": "Merger or exchange registration", "425": "Merger communication",
    "424B5": "Offering document", "25": "Delisting notice", "25-NSE": "Delisting notice from the exchange",
    "3": "Insider report, not read yet", "4": "Insider report, not read yet", "5": "Insider report, not read yet" };

  function companies() {
    const box = $("#nwCompanies"), rows = data.companies;
    if (!rows.some(c => c.cik === picked)) picked = rows[0]?.cik || "";
    const chosen = rows.find(c => c.cik === picked);
    box.innerHTML = `${heading("Company filings", connected ? `<button type="button" class="primary" id="nwRefresh" ${rows.length ? "" : "disabled"}>Refresh all</button>` : "")}
      ${connected && !data.contact.ready ? `<p class="gold">SEC refresh is off. ${esc(data.contact.message)} ${button("go:connections", "Open Connections")}</p>` : ""}
      ${connected ? `<form id="nwAdd" class="row"><label>Company name or ticker<input name="text" maxlength="100" autocomplete="off" required></label><button>Add company</button></form><div id="nwFound"></div>` : ""}
      ${rows.length ? `<div class="row nwPick" role="group" aria-label="Companies on your watchlist">${rows.map(c =>
        `<button type="button" data-company="${esc(c.cik)}" aria-pressed="${c.cik === picked}">${esc(c.ticker)}${memory.companies[c.cik]?.error ? " · failed" : ""}</button>`).join("")}</div>`
        : "<p>Add a company to follow its filings. Your list stays in a private file on this computer.</p>"}
      ${chosen ? `<div class="split"><h3>${esc(chosen.name)}</h3>${connected ? '<button type="button" id="nwDrop">Remove</button>' : ""}</div>
        <div id="nwFilings">${filings(chosen, memory.companies[chosen.cik])}</div><div id="nwArticles" class="stack"></div>` : ""}
      <small>Insider reports are usually due within two business days of a trade. Purchases and sales can include private deals.</small>`;
    box.querySelectorAll("[data-company]").forEach(b => { b.onclick = () => {
      picked = b.dataset.company;
      companies();
      signals();
      links();
      box.querySelector(`[data-company="${picked}"]`).focus();
    }; });
    if (!connected) return;
    $("#nwRefresh").onclick = refresh;
    $("#nwAdd").onsubmit = e => { e.preventDefault(); e.stopPropagation(); find(e.target.elements.text.value, $("#nwFound"), m => ["newsAddCompany", { ticker: m.ticker, optIn: true }, "companies"]); };
    if (chosen) articles(chosen);
    if (chosen) $("#nwDrop").onclick = () => change("newsRemove", { list: "companies", cik: chosen.cik });
  }

  // Articles kept in Reading that name this company or came from it. They sit beside the filings and change nothing there.
  async function articles(chosen) {
    let found;
    try { found = await api("reading", { company: chosen.cik }); } catch { return; }
    const box = $("#nwArticles");
    if (!box || picked !== chosen.cik || !found.rows.length) return;
    box.innerHTML = `<h3>Articles about ${esc(chosen.name)}</h3>${found.rows.slice(0, 10).map(a => readingLine(a)).join("")}`;
    readingConnect(box);
  }

  // The owner types a name. One match is added at once, and several are offered to pick from.
  const find = (text, box, request) => run(async () => {
    say("Asking the SEC…");
    const { matches, more } = await api("newsFind", { text, optIn: true });
    if (!view.isConnected) return;
    if (matches.length === 1) return add(...request(matches[0]));
    say("");
    box.innerHTML = matches.length ? `<p>Which one do you mean?${more ? " More names fit, so you can also type more of it." : ""}</p><div class="row nwPick">${matches.map((m, i) =>
      `<button type="button" data-match="${i}">${esc(m.name)} (${esc(m.ticker)})</button>`).join("")}</div>` : "<p>The SEC’s list of companies has no such name or ticker. Check the spelling.</p>";
    box.querySelectorAll("[data-match]").forEach((b, i) => { b.onclick = () => change(...request(matches[i])); });
  });

  // Signals stay side by side. They are never added up, scored or ranked.
  function signals() {
    const chosen = data?.companies.find(c => c.cik === picked), stored = chosen && memory.numbers[chosen.cik];
    const found = stored?.error ? stored.last : stored, feed = chosen && memory.companies[chosen.cik];
    const groups = (feed?.error ? feed.last : feed)?.signals;
    $("#nwSignals").innerHTML = `${heading("Expansion signals", connected && chosen ? '<button type="button" id="nwNumbers">Load numbers</button>' : "")}
      ${chosen ? `<p>Signs in ${esc(chosen.name)}’s own filings that it may be growing or pulling back.</p>
        ${stored?.error ? `<p class="red">${esc(stored.error)}</p>` : ""}
        <h3>Reported numbers</h3>${found ? annual(found) : "<p>No numbers loaded yet. They come from the company’s annual reports.</p>"}
        <h3>Events in the last 12 months</h3>${groups ? grouped(groups) : "<p>Refresh company filings above to group them here.</p>"}`
        : "<p>Add a company above to see its signals.</p>"}
      <p>Growth does not mean a good stock. ${link("https://www.nber.org/papers/w9951.pdf", "One study", "www.nber.org")} found that companies that raised investment the most later trailed their benchmarks. ${link("https://www.journals.uchicago.edu/doi/10.1086/674549", "Another", "www.journals.uchicago.edu")} linked faster hiring to lower expected returns.</p>`;
    if (connected && chosen) $("#nwNumbers").onclick = () => run(async () => {
      say(`Asking the SEC for ${chosen.ticker}’s annual figures…`);
      await load("newsNumbers", { cik: chosen.cik }, memory.numbers, chosen.cik);
      if (!view.isConnected) return;
      signals(); say("");
    });
  }

  function annual(found) {
    if (!found.periods.length) return "<p>No full fiscal year in US dollars was found in this company’s annual reports. Foreign companies often file differently.</p>";
    const year = i => found.periods[i] ? "Year to " + date(found.periods[i].end, true) : "Year before";
    const cell = y => y ? `${filing(y.url, dollars(y.value))}${y.restated ? "<br><small>Changed in a later report</small>" : ""}` : "Not reported";
    const change = ([a, b]) => a && b && b.value > 0 ? sign(a.value - b.value) + pct(a.value / b.value - 1, 1) : "—";
    const rows = found.rows.map(r => [`${newsMeasures[r.key]}${r.note ? `<br><small>${esc(r.note)}</small>` : ""}`, cell(r.years[0]), cell(r.years[1]), change(r.years)]);
    rows.splice(3, 0, ["Capital spending ÷ depreciation", ...found.ratios.map(r => r == null ? "—" : esc(r) + "×"), ""]);
    return `<small>Received ${when(found.received)} · Figures as first filed</small>
      ${found.old ? '<p class="gold">The latest annual figures are more than 18 months old.</p>' : ""}
      ${found.periods.length < 2 ? "<p>The year just before was not found, so changes are not shown.</p>" : ""}
      ${table(["Measure", year(0), year(1), "Change"], rows)}
      ${found.hint ? `<p><b>Hint:</b> ${found.hint === "above" ? "spending was at least 1.2 times depreciation, which can point to expansion." : "spending was below 1.2 times depreciation, which can point to replacing old equipment."} Inflation, acquisitions and accounting choices also move this ratio.</p>` : ""}`;
  }

  function grouped(found) {
    return `${found.partial ? `<p class="gold">This company files so often that its recent list does not cover the full 12 months.</p>` : ""}
      <div class="nwGroups">${found.groups.map(g => `<div><h4>${esc(g.name)}</h4>${g.rows.length ? `<ul>${g.rows.map(r =>
        `<li>${date(r.accepted.slice(0, 10), true)} · ${filing(r.url, `<b>${esc(r.form)}</b>`)}<br>${r.items.length ? r.items.map(([code, text]) => esc(code + " " + text)).join("<br>") : esc(formNames[r.form.replace("/A", "")] || "")}</li>`).join("")}</ul>` : "<p>None found.</p>"}
        ${g.hidden ? `<small>${g.hidden} older not shown.</small>` : ""}</div>`).join("")}</div>
      <small>Leadership items also cover departures and routine pay changes. An S-3 can cover shares or debt. It is often routine paperwork, and nothing may be sold. Open the filing before drawing a conclusion.</small>`;
  }

  // The carrier list is public and fixed. It says nothing about the watchlist.
  function trucks() {
    const last = fleet?.latest, held = last?.held || [], attempt = fleet?.update || fleet?.attempt;
    const stateText = !attempt ? "" : attempt.skipped ? `Already checked. The next check is allowed after ${when(attempt.due)}.`
      : attempt.status === "OK" ? "" : attempt.status === "REVIEW" ? `The last reply did not pass Oracle’s checks, so no counts were saved.${attempt.reason ? ` Reason: ${attempt.reason}.` : ""}`
      : `The last check did not finish. The next one is allowed after ${when(attempt.due)}.`;
    $("#nwTrucks").innerHTML = `${heading("Truck counts", connected ? '<button type="button" id="nwTruckLoad">Check truck registry</button>' : "")}
      <p>Trucks that ${fleet ? Object.keys(fleet.carriers).length : "ten"} public carriers reported to the federal registry (FMCSA). History starts with your first check, at most one a day.</p>
      ${stateText ? `<p class="gold">${esc(stateText)}</p>` : ""}
      ${last ? `<small>Observed ${date(last.observed, true)}${fleet.stale ? " · Not current" : ""}</small>${table(["Carrier", "Power units", "Change since first check", "Form date"],
        Object.entries(fleet.carriers).map(([k, c]) => {
          const now = last.carriers[k], first = fleet.first[k];
          const old = now && Date.parse(last.observed) - Date.parse(now.form) > 365 * 86400000;
          return [`<b>${esc(k)}</b> ${esc(c.name)}<br><small>${esc(c.scope)}</small>`, now ? num(now.units, 0) + " <small>trucks</small>" : held.includes(k) ? `Held for review${last.reasons?.[k] ? `<br><small>${esc(last.reasons[k])}</small>` : ""}` : "Not checked yet",
            now && first.day !== last.observed ? `${sign(now.units - first.units)}${num(now.units - first.units, 0)}<br><small>since ${date(first.day, true)}</small>` : "—",
            now ? date(now.form, true) + (old ? "<br><small>Over a year old</small>" : "") : "—"];
        }))}` : "<p>No counts saved yet.</p>"}
      <p>The registry paused enforcement of its two-year updates while it moves to a new system, so ${link("https://www.fmcsa.dot.gov/registration/temporary-suspension-biennial-update-requirement", "counts can be old", "www.fmcsa.dot.gov")}. More trucks can also mean replacements, leases, acquisitions or a corrected form.</p>
      <ul>${newsIndustry.map(([name, url, use]) => `<li>${link(url, esc(name), new URL(url).hostname)} · ${use}</li>`).join("")}</ul>`;
    if (connected) $("#nwTruckLoad").onclick = () => run(async () => {
      say("Asking the federal truck registry…");
      fleet = await api("fleetUpdate", { optIn: true });
      if (!view.isConnected) return;
      trucks(); say("");
    });
  }

  function managers() {
    const box = $("#nwManagers");
    box.innerHTML = `${heading("Fund holdings")}
      <p>Large managers list US stock holdings in a 13F report. It shows one day, the end of the quarter, and can arrive 45 days later. It leaves out short positions. The manager may have traded since.</p>
      ${connected ? `<form id="nwFollow" class="row"><label>Manager’s name or SEC number<input name="text" maxlength="100" autocomplete="off" required></label><button>Follow manager</button></form><div id="nwFoundManager"></div>
        <small>A name works for managers with their own stock ticker, such as Berkshire Hathaway. For others, ${filing("https://www.sec.gov/edgar/searchedgar/companysearch", "look up the number at the SEC")}. You can follow ${data.limits.managers}.</small>` : ""}
      ${data.managers.map(m => `<div class="stack nwManager"><div class="split"><h3>${esc(m.name)}</h3>${connected ? `<div class="row"><button type="button" data-load="${esc(m.cik)}">Load holdings</button><button type="button" data-drop="${esc(m.cik)}">Remove</button></div>` : ""}</div>${portfolio(memory.managers[m.cik])}</div>`).join("")}`;
    if (!connected) return;
    $("#nwFollow").onsubmit = e => { e.preventDefault(); e.stopPropagation(); const text = e.target.elements.text.value, request = m => ["newsAddManager", { cik: m.cik, optIn: true }, "managers"];
      if (/^\s*\d+\s*$/.test(text)) change(...request({ cik: text })); else find(text, $("#nwFoundManager"), request); };
    box.querySelectorAll("[data-load]").forEach(b => { b.onclick = () => run(async () => {
      say("Asking the SEC for two quarters of holdings…");
      await load("newsManager", { cik: b.dataset.load }, memory.managers, b.dataset.load);
      managers(); say("");
    }); });
    box.querySelectorAll("[data-drop]").forEach(b => { b.onclick = () => change("newsRemove", { list: "managers", cik: b.dataset.drop }); });
  }

  function portfolio(found) {
    if (!found) return "<p>No holdings loaded yet.</p>";
    if (found.error) return `<p class="red">${esc(found.error)}</p>${found.last ? portfolio(found.last) : ""}`;
    const [now, before] = found.quarters, units = r => r.unit === "PRN" ? " principal" : "";
    return `<p>${date(now.period, true)}${before ? " compared with " + date(before.period, true) : ". The quarter before it was not found, so changes are not shown"}. ${found.count} ${found.count === 1 ? "position" : "positions"} worth ${dollars(found.total)} as filed.</p>
      ${found.quarters.map(q => `${q.notes.map(n => `<p class="gold">${date(q.period, true)} · ${esc(n)}</p>`).join("")}
        ${q.filings.length ? `<small>${date(q.period, true)} · ${q.filings.map(f => filing(f.url, `${esc(f.form)} filed ${date(f.filed, true)}${f.kind ? " · " + esc(f.kind) : ""}`)).join(" · ")}</small>` : ""}`).join("")}
      ${table(["Holding", "Change", "Shares now", "Shares before", "Value"], found.rows.map(r => [
        `${esc(r.issuer)}<br><small>${esc(r.class)}${r.option ? " · " + esc(r.option) + " options" : ""}</small>`, esc(r.change) || "—",
        r.shares == null ? "—" : amount(r.shares) + units(r), r.previous == null ? "—" : amount(r.previous) + units(r), dollars(r.value)]))}
      ${found.hidden ? `<p>${found.hidden} smaller rows are not shown.</p>` : ""}
      <small>“Not in latest” does not prove a sale. A holding can drop below the reporting limit, change its ID or be kept confidential. Share counts are not adjusted for splits.</small>`;
  }

  function links() {
    const chosen = data?.companies.find(c => c.cik === picked);
    $("#nwLinks").innerHTML = `${heading("Open in your browser")}
      <p>Oracle does not read these sites. ${chosen ? `A link marked ${esc(chosen.ticker)} tells that site which stock you are viewing.` : "Add a company to get links to its pages."}</p>
      ${table(["Source", "Good for", "Cost", chosen ? "Stock page" : ""], newsSources.map(([name, home, use, cost, page]) => {
        const url = chosen && (name === "SEC EDGAR" ? "https://www.sec.gov/edgar/browse/?CIK=" + chosen.cik : page?.(chosen.ticker));
        return [link(home, esc(name), new URL(home).hostname), use, cost, url ? link(url, esc(chosen.ticker), new URL(url).hostname) : chosen ? "—" : ""];
      }))}${readerTip}`;
  }

  // One request runs at a time. Pages the person leaves stop loading more.
  async function run(work) {
    if (busy) return;
    busy = true;
    const controls = () => view.querySelectorAll("button:not([data-company]):not([data-action]), input").forEach(el => { el.disabled = true; });
    controls();
    try { await work(controls); }
    catch (err) { if (view.isConnected) say(err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message, true); }
    finally {
      busy = false;
      if (view.isConnected) view.querySelectorAll("button, input").forEach(el => { el.disabled = el.id === "nwRefresh" && !data?.companies.length; });
    }
  }

  // A failure keeps the last good result beside the error.
  async function load(action, payload, place, key) {
    const last = place[key]?.error ? place[key].last : place[key];
    try { place[key] = await api(action, { ...payload, optIn: true }); }
    catch (err) {
      if (err instanceof TypeError) throw err;
      place[key] = { error: err.message, last };
    }
  }

  const refresh = () => run(async lock => {
    const rows = [...data.companies];
    for (const [i, c] of rows.entries()) {
      if (!view.isConnected) return;
      say(`Asking the SEC about ${c.ticker}, ${i + 1} of ${rows.length}…`);
      await load("newsCompany", { cik: c.cik }, memory.companies, c.cik);
      if (!view.isConnected) return;
      companies();
      signals();
      lock();
    }
    const failed = rows.filter(c => memory.companies[c.cik]?.error).length;
    say(failed ? `${failed} of ${rows.length} could not be refreshed. Select a company to see why.` : "Filings are up to date.", failed > 0);
  });

  const change = (...request) => run(() => add(...request));
  async function add(action, payload, added) {
    say(added ? "Asking the SEC…" : "Saving…");
    data = await api(action, payload);
    if (action === "newsRemove") {
      delete memory[payload.list][payload.cik];
      if (payload.list === "companies") delete memory.numbers[payload.cik];
    }
    if (!view.isConnected) return;
    if (added === "companies") picked = data.companies.at(-1).cik;
    draw();
    if (added === "companies") {  // The next thing anyone wants to see, so nobody has to ask for it.
      const c = data.companies.at(-1);
      say(`Added. Loading ${c.ticker}’s filings…`);
      await load("newsCompany", { cik: c.cik }, memory.companies, c.cik);
      if (!view.isConnected) return;
      companies(); signals(); say(`You now follow ${c.name}.`);
    } else if (added) say("Added. Load it to see its holdings.");
    else if (action === "newsUndo") say("It is back.");
    else {
      say("Removed.");
      status.insertAdjacentHTML("beforeend", ' <button type="button" id="nwUndo">Undo</button>');
      $("#nwUndo").onclick = () => change("newsUndo", {});
    }
  }

  function draw() { companies(); signals(); trucks(); managers(); links(); }

  if (!connected) return draw();
  links();
  run(async () => {
    data = await api("news", {});
    if (!view.isConnected) return;
    draw();
    // Reads the local truck journal only. A damaged journal must not hide the filings.
    try { fleet = await api("fleetReport"); }
    catch (err) {
      if (view.isConnected) $("#nwTrucks").insertAdjacentHTML("beforeend", '<p class="red">The local truck journal could not be read.</p>');
      return;
    }
    if (view.isConnected) trucks();
  }).then(() => {
    const text = newsFollow.text, form = $("#nwAdd");
    newsFollow.text = "";
    if (!text || !view.isConnected || !form) return;
    form.elements.text.value = text;
    form.requestSubmit();
  });
}
