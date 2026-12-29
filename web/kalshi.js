"use strict";

// All exchange state belongs to this view. Never send it to the journal or report.
// A paper order takes only the ticker from here. The server fetches its own prices.
function kalshiMarkets() {
  main.innerHTML = title("Kalshi markets", "Event contracts · Manual snapshots", tag("Read only", "glow"));
  if (!connected) {
    main.innerHTML += `<section class="card stack"><h2>Offline preview</h2>
      <p>Start the local Python app and open Kalshi markets to request public prices and order books. No market data is bundled here.</p></section>`;
    return;
  }

  main.insertAdjacentHTML("beforeend", `<div class="gridy" id="kalshiView">
    <section class="card stack">
      <form id="ksForm" class="row">
        <label>Series<select name="preset">
          <option value="KXCPI">Monthly CPI · KXCPI</option>
          <option value="KXFED">Federal funds rate · KXFED</option>
          <option value="KXHIGHNY">NYC high · KXHIGHNY</option>
          <option value="">Other series…</option>
        </select></label>
        <label hidden>Public series ticker only<input name="custom" maxlength="64" autocomplete="off" disabled required></label>
        <button class="primary">Load markets</button>
      </form>
      <p>For Kalshi members’ own trading under the <a href="https://kalshi.com/developer-agreement" target="_blank" rel="noopener noreferrer">Developer Agreement</a>.
      Loading sends the selected ticker to Kalshi. Never enter keys or personal data.</p>
    </section>
    <div id="ksResult" class="stack"></div>
  </div>`);
  const form = $("#ksForm"), result = $("#ksResult"), load = form.querySelector("button");
  const { preset, custom } = form.elements;
  const clock = new Intl.DateTimeFormat("en-US", {
    month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit",
    second: "2-digit", timeZone: "America/Chicago", timeZoneName: "short",
  });
  const when = value => clock.format(new Date(value));
  if (document.body.dataset.kalshiBalance === "yes") setupBalanceView(when);
  const cents = units => units == null ? "—" : (units / 100).toFixed(2).replace(/\.?0+$/, "") + "¢";
  const quantity = value => value.replace(/\B(?=(\d{3})+(?!\d))/g, ",").replace(/\.00$/, "");
  const failure = err => `<p role="alert" class="note red">${esc(err.message)}</p>`;

  function reset() {
    custom.disabled = Boolean(preset.value);
    custom.parentElement.hidden = custom.disabled;
    load.textContent = "Load markets";
    result.innerHTML = `<div class="note">Choose a series to compare Yes bids, asks and spreads. Select a contract to see its rules and request up to five bid levels per side. Market queries use no credentials.</div>`;
  }
  preset.onchange = reset;
  custom.oninput = reset;
  reset();

  function ladder(label, levels, peak) {
    const rows = levels.map(([price, size]) =>
      `<div class="ksLevel"><span style="width:${100 * Number(size) / peak}%"></span>
        <b>${cents(price)}</b><span>${quantity(size)}</span></div>`);
    return `<div><div class="split small"><b>${label} bids</b><span>Contracts</span></div>
      ${rows.join("") || '<p>No bids returned</p>'}</div>`;
  }

  function inspect(m, received, rows) {
    const panel = $("#ksDetail");
    const noBid = m.ask == null ? null : 10000 - m.ask;
    const noAsk = m.bid == null ? null : 10000 - m.bid;
    panel.innerHTML = `
      <div><div class="eyebrow">${esc(m.ticker)}</div><h2>${esc(m.title || m.label || m.ticker)}</h2>
        <p>Scheduled close · ${when(m.close)}</p></div>
      <div class="ksQuotes">
        <div><small>Yes · bid / ask</small><b class="green">${cents(m.bid)} / ${cents(m.ask)}</b></div>
        <div><small>No · bid / ask</small><b class="blue">${cents(noBid)} / ${cents(noAsk)}</b></div>
      </div>
      <div>${lines([["24h volume", quantity(m.volume24h)], ["Open interest", quantity(m.openInterest)]])}</div>
      <details><summary>Contract rules</summary><p>${esc(m.primary || "Primary rules unavailable.")}</p>
        ${m.secondary ? `<p>${esc(m.secondary)}</p>` : ""}</details>
      <div>${button("go:paperOrders", "Write paper order", "primary", 'id="ksPaper"')}</div>
      <div class="split"><h3>Order book</h3><button type="button" id="ksBook">Load bids</button></div>
      <div id="ksDepth" class="stack" role="status"><p>Depth is a separate snapshot. It may differ from the listing.</p></div>
      <hr><div id="ksLab" class="stack"></div>`;
    $("#ksPaper").onclick = () => { paperPick = { market: m }; };
    const updateLab = contractPanel($("#ksLab"), m, received, rows, when);
    const book = $("#ksBook"), depth = $("#ksDepth");
    book.onclick = async () => {
      book.disabled = true;
      updateLab(null);
      depth.textContent = "Requesting bids…";
      try {
        const d = await api("kalshi", { ticker: m.ticker, optIn: true });
        if (!depth.isConnected) return;
        if (d.ticker !== m.ticker) throw Error("Order book ticker mismatch.");
        updateLab(d);
        const peak = Math.max(0, ...[...d.yes, ...d.no].map(pair => Number(pair[1]))) || 1;
        depth.innerHTML = `<small>Book received · ${when(d.received)}</small>
          <div class="ksLadders">${ladder("Yes", d.yes, peak)}${ladder("No", d.no, peak)}</div>
          <p>Highest bids first. A No bid of 40¢ implies a Yes ask of 60¢. An empty book gives no price.</p>`;
        book.textContent = "Refresh bids";
      } catch (err) {
        depth.innerHTML = failure(err);
      } finally {
        book.disabled = false;
      }
    };
  }

  function render(data, previous) {
    const groups = new Map();
    for (const m of data.markets) {
      if (!groups.has(m.event)) groups.set(m.event, []);
      groups.get(m.event).push(m);
    }
    result.innerHTML = `<div class="split">
      <b>${esc(data.series)} · ${data.markets.length} contracts across ${groups.size} events</b>
      <small>List received · ${when(data.received)}</small></div>
      ${data.partial ? '<p class="gold">Partial list. More contracts exist beyond the page limit.</p>' : ""}
      ${data.excluded ? `<p>Excluded ${data.excluded} past scheduled close.</p>` : ""}
      <p>Kalshi may cache prices. Receipt times use the local clock. Quotes can change or expire and do not update automatically.</p>`;
    if (!groups.size) {
      result.insertAdjacentHTML("beforeend", '<div class="note">No open contracts returned. Check the series ticker or choose a different series.</div>');
      return;
    }
    const selected = data.markets.find(m => m.ticker === previous) || data.markets[0];
    result.insertAdjacentHTML("beforeend", `<div class="columns equal">
      <section class="card stack">
        <label>Event<select id="ksEvent">${choose([...groups].map(([id, rows]) => [id, id + " · " + rows.length + " contracts"]), selected.event)}</select></label>
        <div id="ksList"></div>
        <small>Prices in cents per contract. A dash means no quote. Spreads exclude fees.</small>
      </section>
      <section class="card stack" id="ksDetail" aria-label="Selected contract"></section>
    </div>`);
    const event = $("#ksEvent"), list = $("#ksList");
    function show(ticker) {
      const rows = groups.get(event.value);
      list.innerHTML = table(["Contract", "Yes bid", "Yes ask", "Spread"], rows.map(m => [
        `<button type="button" data-ticker="${esc(m.ticker)}">${esc(m.label || m.ticker)}</button>`,
        cents(m.bid), cents(m.ask), cents(m.bid == null || m.ask == null ? null : m.ask - m.bid),
      ]));
      const buttons = [...list.querySelectorAll("button")];
      function select(m) {
        for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.ticker === m.ticker));
        inspect(m, data.received, rows);
      }
      buttons.forEach((b, index) => b.onclick = () => {
        select(rows[index]);
        if (matchMedia("(max-width: 770px)").matches) $("#ksDetail").scrollIntoView({ block: "start" });
      });
      select(rows.find(m => m.ticker === ticker) || rows[0]);
    }
    event.onchange = () => show();
    show(selected.ticker);
  }

  form.onsubmit = async e => {
    e.preventDefault();
    e.stopPropagation();
    if (load.disabled) return;
    const series = preset.value || custom.value.trim().toUpperCase();
    const previous = result.querySelector('[aria-pressed="true"]')?.dataset.ticker;
    preset.disabled = custom.disabled = load.disabled = true;
    result.innerHTML = '<p role="status">Requesting open markets…</p>';
    try {
      const data = await api("kalshi", { series, optIn: true });
      if (!result.isConnected) return;
      render(data, previous);
      load.textContent = "Refresh markets";
    } catch (err) {
      result.innerHTML = failure(err);
    } finally {
      preset.disabled = load.disabled = false;
      custom.disabled = Boolean(preset.value);
    }
  };
}

// Only present when the operator starts an explicitly enabled local session.
function setupBalanceView(when) {
  $("#kalshiView").insertAdjacentHTML("afterbegin", `<section id="ksAccount" class="card stack">
    <div class="split">
      <div><div class="eyebrow">Production · Real funds</div><h2>Private balance</h2></div>
      <button type="button" id="ksShutdown">Shut down Oracle</button>
    </div>
    <p id="ksStatus" role="status">Local checks passed · No balance requested</p>
    <label class="ksPermission"><input type="checkbox" id="ksReadOnly" autocomplete="off">
      <span>I checked this key in Kalshi. It allows balance reads and has no write permissions.</span>
    </label>
    <div class="row">
      <button type="button" id="ksVerify" disabled>Check connection</button>
      <button type="button" id="ksReadBalance" class="primary" disabled>Show balance</button>
      <button type="button" id="ksHideBalance" hidden>Hide</button>
    </div>
    <small id="ksRetry" hidden></small>
    <div id="ksAmounts" hidden></div>
    <p>Check connection hides amounts. Each click sends one request. Amounts clear after 60 seconds or when you leave this view.
       No orders or transfers. Paper funds stay separate.</p>
  </section>`);
  const off = document.body.dataset.kalshiKey === "off";
  if (off) $("#ksStatus").innerHTML = `Private balance is off. ${button("go:connections", "Open Connections")}`;
  const read = $("#ksReadBalance"), hide = $("#ksHideBalance"), box = $("#ksAmounts");
  const permission = $("#ksReadOnly"), status = $("#ksStatus"), stop = $("#ksShutdown");
  const verify = $("#ksVerify"), retry = $("#ksRetry");
  let version = 0, timer, pending = false, next = 0;
  function countdown() {
    if (!retry.isConnected) return;
    const seconds = Math.ceil((next - Date.now()) / 1000);
    retry.hidden = seconds <= 0;
    retry.textContent = retry.hidden ? "" : "Retry manually in " + seconds + "s";
    update();
    if (!retry.hidden) setTimeout(countdown, 1000);
  }
  permission.checked = false;
  permission.disabled = off;
  function update() {
    verify.disabled = read.disabled = pending || Date.now() < next || !permission.checked || stop.disabled;
  }
  function clear() {
    version++;
    clearTimeout(timer);
    if (!box.hidden) status.textContent = "Amounts hidden · No automatic refresh";
    box.replaceChildren();
    box.hidden = hide.hidden = true;
    read.textContent = "Show balance";
  }
  permission.onchange = () => {
    clear();
    update();
  };
  hide.onclick = clear;
  read.onclick = () => request(false);
  verify.onclick = () => request(true);
  async function request(checkOnly) {
    if (pending || Date.now() < next || !permission.checked || stop.disabled) return;
    clear();
    const current = version;
    const active = () => current === version && box.isConnected && !document.hidden;
    pending = true;
    update();
    box.hidden = hide.hidden = false;
    status.textContent = "Checking Kalshi…";
    try {
      const data = await api(checkOnly ? "kalshiVerify" : "kalshiBalance",
        { optIn: true, readOnlyConfirmed: true });
      if (!active()) return;
      if (checkOnly) {
        box.hidden = hide.hidden = true;
        status.textContent = data.verified === true
          ? "Kalshi accepted the read · Amounts hidden" : "Could not verify the connection.";
        return;
      }
      const amount = s => esc(s.replace(/^(-?)([0-9]+)(\.[0-9]{2})0*$/, "$1$2$3"));
      const updated = data.updated ? when(data.updated) : "Unavailable";
      status.textContent = `Kalshi read succeeded · ${when(data.received)}`;
      box.innerHTML = `<div class="ksQuotes">
        <div><small>Available balance · USD</small><b>${amount(data.available)}</b></div>
        <div><small>Portfolio value · USD</small><b>${amount(data.portfolio)}</b></div>
        </div><p>Balance updated · ${updated}</p>`;
      read.textContent = "Refresh balance";
      timer = setTimeout(clear, 60000);
    } catch (err) {
      if (active()) {
        if (err.retryAfter) {
          next = Date.now() + err.retryAfter * 1000;
          countdown();
        }
        status.textContent = "Read failed · No balance displayed";
        if (!checkOnly) read.textContent = "Retry balance";
        const message = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
        box.innerHTML = `<p role="alert" class="red">${esc(message)}</p>`;
      }
    } finally {
      pending = false;
      update();
    }
  }
  stop.onclick = async () => {
    clear();
    if (!window.confirm("Shut down this local Oracle server for all its tabs?")) return;
    stop.disabled = permission.disabled = true;
    permission.checked = false;
    update();
    status.textContent = "Closing Oracle…";
    try {
      await api("shutdownOracle", { confirm: "shutdown" });
      shutdownChannel?.postMessage("stopped");
      stoppedView();
    } catch {
      status.textContent = "Could not confirm shutdown. Reopen Oracle from the launcher to check.";
      stop.disabled = false;
      permission.disabled = off;
    }
  };
}

const shutdownChannel = document.body.dataset.kalshiBalance === "yes" && "BroadcastChannel" in window
  ? new BroadcastChannel("oracle-local-shutdown") : null;
if (shutdownChannel) shutdownChannel.onmessage = e => {
  if (e.data === "stopped") stoppedView();
};

function stoppedView() {
  document.getElementById("ksHideBalance")?.click();
  token = "";
  try { sessionStorage.removeItem("session"); } catch {}
  document.body.innerHTML = `<main><section class="card stack"><h1>Oracle stopped</h1>
    <p>You can close this tab. Open B.A.R.T.A Oracle again to start a new local session.</p>
    </section></main>`;
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) document.getElementById("ksHideBalance")?.click();
});
window.addEventListener("pagehide", () => document.getElementById("ksHideBalance")?.click());
