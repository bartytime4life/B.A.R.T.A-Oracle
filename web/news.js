"use strict";

// For reading only. Results stay in this tab's memory and never reach the journal, exports or a study.
const newsMemory = { companies: {}, managers: {}, fed: null };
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
// Invented rows for the offline preview.
const newsSample = {
  overview: { contact: { ready: false, message: "" }, limits: { companies: 25, managers: 5 },
    companies: [{ cik: "0000000001", name: "Sample Widgets Inc.", ticker: "SMPL" }],
    managers: [{ cik: "0000000002", name: "Sample Capital LP" }] },
  company: { received: "2026-01-15T15:00:00Z", more: false, unread: 0, notice: "", rows: [
    { form: "8-K", accession: "a", accepted: "2026-01-14T21:10:00Z", filed: "2026-01-14", period: "2026-01-14", url: "", items: [["5.02", "Leadership change"], ["9.01", "Financial statements and exhibits"]], amendment: false, amends: null, insider: null, problem: "" },
    { form: "4", accession: "b", accepted: "2026-01-12T22:05:00Z", filed: "2026-01-12", period: "2026-01-09", url: "", items: [], amendment: false, amends: null, problem: "",
      insider: { owners: [{ name: "Example Person", roles: ["Director"] }], issuer: "Sample Widgets Inc.", otherIssuer: false, plan: false, original: null,
        purchases: [{ date: "2026-01-09", code: "P", meaning: "Open-market or private purchase", security: "Common Stock", derivative: false, acquired: true, shares: "1000", price: "12.5", indirect: false }], sales: [],
        other: [{ date: "2026-01-09", code: "A", meaning: "Grant or award", security: "Common Stock", derivative: false, acquired: true, shares: "250", price: "0", indirect: false }] } }] },
  manager: { received: "2026-01-15T15:00:00Z", count: 2, total: "3000000", hidden: 0,
    quarters: [{ period: "2025-12-31", notes: [], filings: [] }, { period: "2025-09-30", notes: [], filings: [] }],
    rows: [{ issuer: "Sample Widgets Inc.", class: "COM", option: "", unit: "SH", shares: "160000", previous: "100000", value: "2000000", change: "More" },
      { issuer: "Invented Foods Co.", class: "COM", option: "", unit: "SH", shares: "50000", previous: null, value: "1000000", change: "New" }] },
  fed: { received: "2026-01-15T15:00:00Z", rows: [{ title: "Sample announcement, not a real release", link: "", published: "2026-01-14T19:00:00Z" }] },
};

function newsPage() {
  main.innerHTML = title("News &amp; filings", "Original filings, official announcements and links to the press", tag("Reading only", "glow"));
  main.insertAdjacentHTML("beforeend", `<div id="newsDesk" class="stack">
    ${connected ? "" : `<p class="note gold"><b>Invented sample.</b> This preview makes no requests. Start the local app to follow real companies.</p>`}
    <p id="nwStatus" class="note" role="status" hidden></p>
    <section class="card stack" id="nwCompanies"></section>
    <section class="card stack" id="nwFed"></section>
    <section class="card stack" id="nwManagers"></section>
    <section class="card stack" id="nwLinks"></section>
    <p>Nothing on this page is advice or evidence. It never feeds a study, forecast or paper trade. Oracle asks for data only when you press a button.</p>
  </div>`);
  const view = $("#newsDesk"), status = $("#nwStatus");
  const clock = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric",
    hour: "numeric", minute: "2-digit", timeZone: "America/Chicago", timeZoneName: "short" });
  const when = value => clock.format(new Date(value));
  const memory = connected ? newsMemory : { companies: { "0000000001": newsSample.company },
    managers: { "0000000002": newsSample.manager }, fed: newsSample.fed };
  let data = connected ? null : newsSample.overview, busy = false, picked = "";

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
    "S-1": "Share offering registration", "S-3": "Share offering registration", "S-3ASR": "Share offering registration",
    "424B5": "Offering document", "25": "Delisting notice", "25-NSE": "Delisting notice from the exchange",
    "3": "Insider report, not read yet", "4": "Insider report, not read yet", "5": "Insider report, not read yet" };

  function companies() {
    const box = $("#nwCompanies"), rows = data.companies;
    if (!rows.some(c => c.cik === picked)) picked = rows[0]?.cik || "";
    const chosen = rows.find(c => c.cik === picked);
    box.innerHTML = `${heading("Company filings", connected ? `<button type="button" class="primary" id="nwRefresh" ${rows.length ? "" : "disabled"}>Refresh all</button>` : "")}
      ${connected && !data.contact.ready ? `<p class="gold">SEC refresh is off. ${esc(data.contact.message)} ${button("go:connections", "Open Connections")}</p>` : ""}
      ${connected ? `<form id="nwAdd" class="row"><label>US stock ticker<input name="ticker" maxlength="9" autocomplete="off" required></label><button>Add company</button></form>` : ""}
      ${rows.length ? `<div class="row nwPick" role="group" aria-label="Companies on your watchlist">${rows.map(c =>
        `<button type="button" data-company="${esc(c.cik)}" aria-pressed="${c.cik === picked}">${esc(c.ticker)}${memory.companies[c.cik]?.error ? " · failed" : ""}</button>`).join("")}</div>`
        : "<p>Add a ticker to follow its filings. Your list stays in a private file on this computer.</p>"}
      ${chosen ? `<div class="split"><h3>${esc(chosen.name)}</h3>${connected ? '<button type="button" id="nwDrop">Remove</button>' : ""}</div>
        <div id="nwFilings">${filings(chosen, memory.companies[chosen.cik])}</div>` : ""}
      <small>Insider reports are usually due within two business days of a trade. Purchases and sales can include private deals.</small>`;
    box.querySelectorAll("[data-company]").forEach(b => { b.onclick = () => {
      picked = b.dataset.company;
      companies();
      links();
      box.querySelector(`[data-company="${picked}"]`).focus();
    }; });
    if (!connected) return;
    $("#nwRefresh").onclick = refresh;
    $("#nwAdd").onsubmit = e => { e.preventDefault(); e.stopPropagation(); change("newsAddCompany", { ticker: e.target.elements.ticker.value, optIn: true }, "companies"); };
    if (chosen) $("#nwDrop").onclick = () => change("newsRemove", { list: "companies", cik: chosen.cik });
  }

  function fed() {
    const found = memory.fed, shown = found?.error ? found.last : found;
    $("#nwFed").innerHTML = `${heading("Federal Reserve", connected ? '<button type="button" id="nwFedLoad">Load announcements</button>' : "")}
      ${found?.error ? `<p class="red">${esc(found.error)}</p>` : ""}
      ${shown ? `<small>Received ${when(shown.received)}</small>${table(["Published", "Announcement"], shown.rows.map(r =>
        [when(r.published), link(r.link, esc(r.title), "www.federalreserve.gov")]))}` : "<p>Monetary policy announcements from the Federal Reserve’s own feed. No account or contact is needed.</p>"}`;
    if (connected) $("#nwFedLoad").onclick = () => run(async () => { say("Asking the Federal Reserve…"); await load("newsFed", {}, memory, "fed"); fed(); say(""); });
  }

  function managers() {
    const box = $("#nwManagers");
    box.innerHTML = `${heading("Fund holdings")}
      <p>Large managers list US stock holdings in a 13F report. It shows one day, the end of the quarter, and can arrive 45 days later. It leaves out short positions. The manager may have traded since.</p>
      ${connected ? `<form id="nwFollow" class="row"><label>Manager’s SEC company ID (CIK)<input name="cik" inputmode="numeric" maxlength="10" autocomplete="off" required></label><button>Follow manager</button></form>
        <small>${filing("https://www.sec.gov/edgar/searchedgar/companysearch", "Find a CIK at the SEC")}. You can follow ${data.limits.managers}.</small>` : ""}
      ${data.managers.map(m => `<div class="stack nwManager"><div class="split"><h3>${esc(m.name)}</h3>${connected ? `<div class="row"><button type="button" data-load="${esc(m.cik)}">Load holdings</button><button type="button" data-drop="${esc(m.cik)}">Remove</button></div>` : ""}</div>${portfolio(memory.managers[m.cik])}</div>`).join("")}`;
    if (!connected) return;
    $("#nwFollow").onsubmit = e => { e.preventDefault(); e.stopPropagation(); change("newsAddManager", { cik: e.target.elements.cik.value, optIn: true }, "managers"); };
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
      }))}`;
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
      lock();
    }
    const failed = rows.filter(c => memory.companies[c.cik]?.error).length;
    say(failed ? `${failed} of ${rows.length} could not be refreshed. Select a company to see why.` : "Filings are up to date.", failed > 0);
  });

  const change = (action, payload, added) => run(async () => {
    say(added ? "Asking the SEC…" : "Saving…");
    data = await api(action, payload);
    if (action === "newsRemove") delete memory[payload.list][payload.cik];
    if (!view.isConnected) return;
    if (added === "companies") picked = data.companies.at(-1).cik;
    draw();
    say(added ? "Added. Refresh or load it to see its reports." : "Removed.");
  });

  function draw() { companies(); fed(); managers(); links(); }

  if (!connected) return draw();
  links();
  run(async () => { data = await api("news", {}); if (view.isConnected) draw(); });
}
