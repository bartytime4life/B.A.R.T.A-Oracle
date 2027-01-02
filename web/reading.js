"use strict";

// The reading room. An article arrives as blocks of plain words, never as a site's own HTML. Everything in it is
// escaped, nothing is loaded from the site, and a link opens only when it is pressed.
const readingTo = { id: null, until: null };  // Set by other pages to open one article here
const readingMemory = { query: "", source: "", saved: false };
const readingSizes = ["Small", "Normal", "Large", "Largest"];
// Invented articles for the offline preview.
const readingSample = (() => {
  const day = (n, hour) => Date.UTC(2026, 0, n, hour) / 1000;
  const facts = { companies: [{ cik: "1", name: "Sample Widgets Inc.", words: "Sample Widgets Inc." }], topics: ["Interest rates"], days: [["2026-01-28", "The next meeting is on January 28, 2026."]], numbers: [["2 percent", "Inflation stays close to 2 percent in this invented text."]] };
  const article = (id, source, title, at, more = {}) => ({ id, source, key: "fed-speeches", link: "", title, published: at, received: at + 7200, saved: false, opened: false, allowed: true, unread: "",
    author: "Example Speaker", terms: "Invented", changed: null, noticed: null, earlier: [], ai: null, facts, companies: facts.companies.map(c => c.name), topics: facts.topics,
    blocks: [["p", ["This is an invented article. It shows how a real one looks: only the words, with no ads and no pictures."]], ["h", ["A heading"]],
      ["p", ["Inflation stays close to 2 percent in this invented text. The next meeting is on January 28, 2026."]], ["li", ["A first point"]], ["li", ["A second point"]],
      ["table", [["Year", "Sample growth"], ["2024", "1.9"], ["2025", "2.1"]]], ["image", "A chart of sample growth"], ["quote", ["A quoted line stands apart like this."]]], ...more });
  const rows = [article(1, "Federal Reserve speeches", "Sample speech, not a real one", day(14, 15)), article(2, "Today in Energy", "Sample energy article, not a real one", day(13, 13), { companies: [], topics: ["Energy"] })];
  return { articles: rows, state: { on: false, ai: false, size: 1, rows, further: false, total: rows.length, progress: null, headlines: null, now: day(15, 15), next: day(16, 12), sources: [],
    contacts: { sites: [], sec: false, companies: [] }, room: { now: 0, year: 0 } } };
})();

// Text with its links. Only a full https address becomes a link.
function readingRuns(runs) {
  return runs.map(run => typeof run === "string" ? esc(run) : /^https:\/\/[!-~]+$/.test(run[1])
    ? `<a href="${esc(run[1])}" target="_blank" rel="noopener noreferrer">${esc(run[0])}</a>` : esc(run[0])).join("");
}

function readingBlocks(blocks) {
  let html = "", list = [];
  const end = () => { if (list.length) html += `<ul>${list.join("")}</ul>`; list = []; };
  for (const [kind, body] of blocks) {
    if (kind === "li") { list.push(`<li>${readingRuns(body)}</li>`); continue; }
    end();
    if (kind === "h") html += `<h3>${readingRuns(body)}</h3>`;
    else if (kind === "quote") html += `<blockquote>${readingRuns(body)}</blockquote>`;
    else if (kind === "table") html += `<div class="scroll" tabindex="0" role="group" aria-label="Table"><table><tbody>${body.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    else if (kind === "image") html += `<p class="reImage">A picture was left out${body ? `: ${esc(body)}` : ""}.</p>`;
    else html += `<p>${readingRuns(body)}</p>`;
  }
  end();
  return html;
}

const readingDay = seconds => new Date(seconds * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "America/New_York" });
const readingBytes = n => n < 1e6 ? `${num(Math.ceil(n / 1000), 0)} KB` : `${num(n / 1e6, n < 1e7 ? 1 : 0)} MB`;

// One line of a list. Decisions, a company's filings and Ask Oracle use the same one.
const readingLine = (a, why = "") => `<article class="reRow" data-article="${a.id}"><button type="button" class="link">${esc(a.title)}</button>
  <small>${esc(a.source)} · ${a.published ? readingDay(a.published) : `added ${readingDay(a.received)}`}${a.opened ? " · opened" : ""}${a.saved ? " · saved" : ""}${a.unread ? " · only the headline could be read" : ""}</small>
  ${why ? `<small>${esc(why)}</small>` : a.companies?.length || a.topics?.length ? `<small>${esc([...a.companies, ...a.topics].join(" · "))}</small>` : ""}</article>`;
function readingConnect(box, until = null) {
  box.querySelectorAll("[data-article] > button").forEach(el => { el.onclick = () => guard(() => {
    Object.assign(readingTo, { id: Number(el.closest("[data-article]").dataset.article), until });
    return navigate("reading");
  }); });
}

function reading() {
  main.innerHTML = title("Reading", "Official articles as clean text, without ads", tag("Reading only", "glow") + button("go:moves", "See news beside prices"));
  main.insertAdjacentHTML("beforeend", `<div id="reading" class="stack">${connected ? "" : '<p class="note gold"><b>Invented sample.</b> This preview makes no requests. Start the local app to read real articles.</p>'}
    <p id="reSaid" class="note" role="status" hidden></p><div id="reBody" class="stack"><p role="status">Opening…</p></div></div>`);
  const view = $("#reading"), said = $("#reSaid"), box = $("#reBody");
  let data = null, article = null, timer = 0, shown = [], sure = "", setting = false;

  function say(text, undo) {
    said.hidden = !text;
    said.textContent = text;
    if (!undo) return;
    said.insertAdjacentHTML("beforeend", ' <button type="button" id="reUndo">Undo</button>');
    $("#reUndo").onclick = undo;
  }
  async function send(action, payload = {}) {
    try { return await api(action, payload); }
    catch (err) { if (view.isConnected) say(offline(err)); return null; }
  }
  const filter = () => Object.fromEntries(Object.entries(readingMemory).filter(([, v]) => v));

  async function load(more = 0) {
    clearTimeout(timer);
    const d = connected ? await send("reading", more ? { ...filter(), more } : filter()) : readingSample.state;
    if (!view.isConnected || article) return;
    if (!d) return box.querySelector('[role="status"]')?.remove();
    const before = data?.progress;
    data = d;
    shown = more ? [...shown, ...d.rows] : d.rows;
    if (before && !d.progress) say(problems().length ? "Done. Some sources gave nothing. See Sources below." : "Done. Everything new is in the list.");
    // A half-typed search or pasted text is never redrawn away.
    if (!before || !d.progress || !box.contains(document.activeElement?.closest("form, details"))) draw();
    else progress();
    if (d.progress) timer = setTimeout(load, 900);
  }
  const problems = () => data.sources.filter(s => s.problem && !s.hidden);

  function progress() {
    const p = data.progress, el = $("#reProgress");
    if (el) el.textContent = p ? `${p.source ? `Asking ${p.source}` : "Starting"} · ${p.done} of ${p.of} sources done · ${p.articles} new` : "";
  }

  function contacts() {
    const c = data.contacts;
    return `<ul>${c.sites.map(s => `<li>${esc(s)}</li>`).join("")}${c.sec ? `<li>sec.gov · ${c.companies.length ? `it also receives your saved contact, and learns that you follow ${esc(c.companies.join(", "))}`
      : "only once its contact is saved and you follow a company"}</li>` : ""}</ul>`;
  }

  function desk() {
    const busy = Boolean(data.progress);
    return `<section class="card stack" id="reDesk"><div class="split"><div class="row">
        <button type="button" class="primary" id="reRefresh" ${busy ? "disabled" : ""}>Refresh</button>${busy ? '<button type="button" id="reStop">Stop</button>' : ""}
        ${tag(data.on ? "Loads each weekday morning" : "Loads only when you press Refresh", data.on ? "glow" : "")}</div>
        <button type="button" id="reSwitch">${data.on ? "Turn off morning loading" : "Load each morning…"}</button></div>
      <p id="reProgress" role="status"></p>
      ${setting ? `<div class="stack" id="reAsk"><p><b>Load new articles each weekday morning from 7 AM New York time?</b> If Oracle was closed, it catches up once. It asks these sites:</p>${contacts()}
        <p>Articles are only for you to read. They never reach the AI that forecasts investments.</p>
        <div class="row"><button type="button" class="primary" id="reOn">Turn on</button><button type="button" id="reNo">Not now</button></div></div>` : ""}</section>`;
  }

  function list() {
    const f = readingMemory, filtered = f.query || f.source || f.saved;
    return `<section class="card stack" id="reList"><form id="reFind" class="row" role="search"><label>Search everything kept<input type="search" name="query" maxlength="200" value="${esc(f.query)}" autocomplete="off"></label>
        <label>Source<select name="source"><option value="">All sources</option>${choose(data.sources.filter(s => s.count).map(s => [s.key, s.name]), f.source)}</select></label>
        <label class="labCheck"><input type="checkbox" name="saved" ${f.saved ? "checked" : ""}> Saved only</label><button>Search</button></form>
      ${shown.length ? shown.map(a => readingLine(a)).join("") : filtered ? "<p>Nothing here fits. Try fewer words.</p>"
        : data.total ? "<p>Every source with articles is hidden. Show one again under Sources.</p>" : `<p id="reEmpty"><b>No articles yet.</b> Press Refresh to load the newest from the Federal Reserve and the Energy Information Administration. No account is needed.</p>`}
      ${data.further ? '<div><button type="button" id="reMore">Show more</button></div>' : ""}
      ${connected ? '<form id="reFollow" class="row"><label>Follow a company<input name="text" maxlength="100" autocomplete="off" placeholder="Name or ticker" required></label><button>Follow</button></form>' : ""}</section>`;
  }

  // TechCrunch allows its feed in a reader when headlines are unchanged, credited and linked to the full story.
  const safe = url => { try { const u = new URL(url); return u.protocol === "https:" && u.hostname === "techcrunch.com"; } catch { return false; } };
  const press = () => data.headlines ? `<section class="card stack" id="rePress"><h2>Headlines from TechCrunch</h2><small>Supplied by TechCrunch. Received ${clock(data.headlines.received)}. Not saved.</small>
    <ul>${data.headlines.rows.map(r => `<li>${safe(r.link) ? `<a href="${esc(r.link)}" target="_blank" rel="noopener noreferrer">${esc(r.title)} ↗</a>` : esc(r.title)}</li>`).join("")}</ul></section>` : "";

  function keep() {
    return `<details class="card stack" id="reKeep"><summary>Keep an article you have open on another site</summary>
      <p>Copy the text on that page, then paste it here. Oracle keeps it only on this computer, and asks that site for nothing. Leave out what you don’t need, such as menus.</p>
      <form id="reAdd" class="stack"><div><button type="button" id="rePaste">Add from clipboard</button></div>
        <label>Text<textarea name="text" rows="6" required maxlength="1000000"></textarea></label>
        <label>Title, or empty to use the first line<input name="title" maxlength="300" autocomplete="off"></label>
        <label>Link, if you want to keep it<input name="link" type="url" maxlength="1000" autocomplete="off" placeholder="https://"></label>
        <div><button class="primary">Keep this article</button></div></form>${readerTip}</details>`;
  }

  function settings() {
    const ask = (key, words) => sure === key ? `<span>Delete for good? It can’t be undone.</span> <button type="button" class="danger" data-delete="${key}">Yes, delete</button> <button type="button" data-sure="">Keep</button>`
      : `<button type="button" data-sure="${key}">${words}</button>`;
    return `<details class="card stack" id="reSources"><summary>Sources, summaries and storage${problems().length ? ` · ${problems().length} with a problem` : ""}</summary>
      ${table(["Source", "Kept", "Last asked", ""], data.sources.map(s => [esc(s.name) + (s.problem ? `<br><small class="red">${esc(s.problem)}</small>` : ""), s.key === "press" ? "Headlines only" : num(s.count, 0), s.at ? clock(s.at) : "—",
        `<div class="row">${s.key === "own" ? "" : `<button type="button" data-hide="${s.key}">${s.hidden ? "Show" : "Hide"}</button>`}${s.count ? ask(s.key, "Delete all") : ""}</div>`]))}
      <p>A hidden source is not asked, and its articles are out of sight until you show it again.</p>
      <h3>Summaries by the AI on this computer</h3>
      <label class="labCheck"><input type="checkbox" id="reAI" ${data.ai ? "checked" : ""}> Add a short summary to new articles, with quotes that code checks. It can still misread an article. It runs when nothing else needs the computer.</label>
      <h3>Storage</h3><p>${num(data.total, 0)} ${data.total === 1 ? "article takes" : "articles take"} ${readingBytes(data.room.now)}. With all official sources, expect about ${readingBytes(data.room.year)} after a year.
        If you chose a folder for second copies, articles are copied there too, and a deleted one stays in older copies until they are replaced.</p>
      ${data.total ? `<div class="row">${ask("everything", "Delete all articles")}</div>` : ""}</details>`;
  }

  function draw() {
    const open = [...box.querySelectorAll("details[id]")].filter(el => el.open).map(el => el.id), at = document.activeElement;
    // What the owner typed but has not sent yet stays, and so does the cursor.
    const typed = [...box.querySelectorAll("form[id] :is(input:not([type=checkbox]), textarea)")].map(el => ({ form: el.form.id, name: el.name, value: el.value, changed: el.value !== el.defaultValue, here: el === at, from: el.selectionStart, to: el.selectionEnd }));
    box.innerHTML = connected ? desk() + list() + press() + keep() + settings() : list();
    open.forEach(id => { if ($("#" + id)) $("#" + id).open = true; });
    typed.forEach(t => {
      const el = $("#" + t.form)?.elements[t.name];
      if (!el) return;
      if (t.changed) el.value = t.value;
      if (t.here) { el.focus({ preventScroll: true }); if (t.from !== null) el.setSelectionRange(t.from, t.to); }
    });
    progress();
    box.querySelectorAll("[data-article] > button").forEach(el => { el.onclick = () => show(Number(el.closest("[data-article]").dataset.article)); });
    $("#reFind").onsubmit = e => {
      e.preventDefault(); e.stopPropagation();
      const f = e.target.elements;
      Object.assign(readingMemory, { query: f.query.value.trim(), source: f.source.value, saved: f.saved.checked });
      say("");
      load();
    };
    if (!connected) return;
    $("#reFollow").onsubmit = e => { e.preventDefault(); e.stopPropagation(); newsFollow.text = e.target.elements.text.value; navigate("news"); };
    $("#reRefresh").onclick = async () => { say(""); const d = await send("readingRefresh", { optIn: true }); if (d) { data.progress = d.progress || { source: "", done: 0, of: 0, articles: 0 }; load(); } };
    if ($("#reStop")) $("#reStop").onclick = async () => { await send("readingHalt"); load(); };
    $("#reSwitch").onclick = async () => {
      if (data.on) { await send("readingSwitch", { on: false }); say("Morning loading is off."); return load(); }
      setting = !setting;
      draw();
      $("#reOn")?.focus();
    };
    if (setting) {
      $("#reOn").onclick = async () => { setting = false; if (await send("readingSwitch", { on: true })) say("Morning loading is on."); load(); };
      $("#reNo").onclick = () => { setting = false; draw(); };
    }
    if ($("#reMore")) $("#reMore").onclick = () => load(shown.length);
    $("#rePaste").onclick = async () => {
      try { $("#reAdd").elements.text.value = await navigator.clipboard.readText(); say("Pasted. Check it, then press Keep this article."); }
      catch { $("#reAdd").elements.text.focus(); say("The browser did not share the clipboard. Press Ctrl V in the text field."); }
    };
    $("#reAdd").onsubmit = async e => {
      e.preventDefault(); e.stopPropagation();
      const f = e.target.elements, d = await send("readingAdd", { text: f.text.value, title: f.title.value, link: f.link.value });
      if (d) { say("Kept on this computer."); render(d.article); }
    };
    box.querySelectorAll("[data-hide]").forEach(el => { el.onclick = () => hide(el.dataset.hide, !data.sources.find(s => s.key === el.dataset.hide).hidden); });
    box.querySelectorAll("[data-sure]").forEach(el => { el.onclick = () => { sure = el.dataset.sure; draw(); box.querySelector("[data-delete]")?.focus(); }; });
    box.querySelectorAll("[data-delete]").forEach(el => { el.onclick = async () => {
      sure = "";
      if (await send("readingDelete", el.dataset.delete === "everything" ? { everything: true } : { source: el.dataset.delete })) say("Deleted. They will not be loaded again.");
      load();
    }; });
    $("#reAI").onchange = async e => { await send("readingAI", { on: e.target.checked }); load(); };
  }

  async function hide(source, hidden) {
    if (!await send("readingHide", { source, hidden })) return;
    say(hidden ? "Hidden. Its articles are still kept." : "Shown again.", () => hide(source, !hidden));
    if (!article) load();
  }

  // One article

  async function show(id, until = null) {
    clearTimeout(timer);
    const d = connected ? await send("readingOpen", until ? { id, until } : { id }) : { article: readingSample.articles.find(a => a.id === id) };
    if (!view.isConnected) return;
    if (d) return render(d.article, until);
    article = null;
    load();
  }

  function found(a) {
    const f = a.facts, parts = [];
    if (f.companies.length) parts.push(`<h4>Companies</h4>${lines(f.companies.map(c => [esc(c.name), `“${esc(c.words)}”`]))}`);
    if (f.topics.length) parts.push(`<h4>Topics</h4><p>${esc(f.topics.join(" · "))}</p>`);
    if (f.days.length) parts.push(`<h4>Dates</h4>${f.days.map(([day, text]) => `<p><b>${date(day, true)}</b> · ${esc(text)}</p>`).join("")}`);
    if (f.numbers.length) parts.push(`<h4>Numbers</h4>${f.numbers.map(([n, text]) => `<p><b>${esc(n)}</b> · ${esc(text)}</p>`).join("")}`);
    return parts.length ? `<details class="card stack" id="reFacts"><summary>What Oracle found in it</summary><p>Fixed rules picked these out. They say nothing about what to buy or sell.</p>${parts.join("")}</details>` : "";
  }

  function summary(a) {
    const s = a.ai;
    if (!s) return "";
    if (s.problem) return `<section class="card" id="reSummary"><p>The AI gave no usable summary of this article. ${esc(s.problem)}</p></section>`;
    return `<section class="card stack" id="reSummary"><div class="split"><h2>Summary</h2>${tag("AI", "blue")}</div><p>${esc(s.summary)}</p>
      ${s.claims.map(([claim, quote]) => `<div><p>${esc(claim)}</p><blockquote>${esc(quote)}</blockquote></div>`).join("")}
      <p><small>Written by ${esc(s.model)} on this computer. The quotes are in the article, word for word. That does not prove the AI understood them.${s.part ? " It read only the first part of this long article." : ""}${s.dropped ? ` ${s.dropped} ${s.dropped === 1 ? "claim was" : "claims were"} left out, because the quote was not in the article.` : ""}</small></p></section>`;
  }

  function render(a, until = null) {
    article = a;
    const size = data?.size ?? 1, link = a.link && /^https:\/\/[!-~]+$/.test(a.link);
    box.innerHTML = `<div class="split"><button type="button" id="reBack">${ico("left")} All articles</button><div class="row"><div class="segment" role="group" aria-label="Text size">${readingSizes.map((name, i) =>
        `<button type="button" data-size="${i}" aria-pressed="${i === size}" class="${i === size ? "active" : ""}">${name}</button>`).join("")}</div>${connected ? `<button type="button" id="reSave" aria-pressed="${a.saved}">${a.saved ? "Saved" : "Save"}</button>` : ""}</div></div>
      ${until ? `<p class="note">This is how Oracle had it on the evening of ${date(until, true)}.</p>` : ""}
      <article class="card reText" id="reArticle" data-size="${size}" lang="en"><h2>${esc(a.title)}</h2>
        <p class="small">${[a.author, a.source, a.published ? readingDay(a.published) : "", a.changed ? `changed ${a.changed}` : ""].filter(Boolean).map(esc).join(" · ")}</p>
        ${a.unread ? `<p class="gold">${esc(a.unread)}</p>` : readingBlocks(a.blocks)}</article>
      ${summary(a)}${found(a)}
      <section class="card stack"><div>${lines([["Original", link ? `<a href="${esc(a.link)}" target="_blank" rel="noopener noreferrer">${esc(new URL(a.link).hostname)} ↗</a>` : "No link was kept"],
        ["Received by Oracle", clock(a.received)], ...(a.noticed ? [["Oracle noticed a change", clock(a.noticed)]] : []), ["Kept as", esc(a.terms)]])}</div>
        ${a.earlier.map(v => `<details><summary>As it was on ${clock(v.received)}</summary><div class="reText">${readingBlocks(v.blocks)}</div></details>`).join("")}
        ${connected ? `${a.key === "own" ? `<label class="labCheck"><input type="checkbox" id="reAllow" ${a.allowed ? "checked" : ""}> Let the AI on this computer summarize this article, if summaries are on. Some publishers forbid that.</label>` : ""}
          <div class="row" id="reEnd">${a.key === "own" ? "" : '<button type="button" id="reHide">Hide this source</button>'}<button type="button" id="reDrop">Delete this article</button></div>` : ""}</section>`;
    window.scrollTo(0, 0);
    $("#reBack").onclick = () => { article = null; say(""); load(); };
    box.querySelectorAll("[data-size]").forEach(el => { if (el.tagName === "BUTTON") el.onclick = () => {
      const size = Number(el.dataset.size);
      data = { ...data, size };
      $("#reArticle").dataset.size = size;
      box.querySelectorAll("button[data-size]").forEach(b => { b.classList.toggle("active", b === el); b.setAttribute("aria-pressed", b === el); });
      if (connected) send("readingLetters", { size });
    }; });
    if (!connected) return;
    $("#reSave").onclick = async () => { const d = await send("readingSave", { id: a.id, saved: !a.saved }); if (d) { Object.assign(a, { saved: d.article.saved }); $("#reSave").textContent = a.saved ? "Saved" : "Save"; $("#reSave").setAttribute("aria-pressed", a.saved); } };
    if ($("#reHide")) $("#reHide").onclick = () => hide(a.key, true);
    if ($("#reAllow")) $("#reAllow").onchange = e => send("readingAllow", { id: a.id, on: e.target.checked });
    $("#reDrop").onclick = () => {
      $("#reEnd").innerHTML = '<span>Delete for good? It can’t be undone.</span><button type="button" class="danger" id="reYes">Yes, delete</button><button type="button" id="reKeepIt">Keep</button>';
      $("#reKeepIt").onclick = () => render(a, until);
      $("#reYes").onclick = async () => { if (!await send("readingDelete", { id: a.id })) return; article = null; say("Deleted. It will not be loaded again."); load(); };
      $("#reYes").focus();
    };
  }

  const { id, until } = readingTo;
  Object.assign(readingTo, { id: null, until: null });
  (async () => {
    if (!id) return load();
    if (connected) data = await send("reading");  // For the text size
    if (view.isConnected) show(id, until);
  })();
}

// Two lines beside links to other sites.
const readerTip = `<p class="small"><b>Fewer ads on other sites:</b> most browsers can show an article as plain text. In Firefox, press the page symbol in the address bar. In Chrome, right-click the page and choose Open in reading mode. Neither opens an article you have not paid for.</p>`;
