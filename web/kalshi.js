"use strict";

// All exchange state belongs to this view. Never send it to the journal or report.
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

  function inspect(m) {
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
      <div class="split"><h3>Order book</h3><button type="button" id="ksBook">Load bids</button></div>
      <div id="ksDepth" class="stack" role="status"><p>Depth is a separate snapshot. It may differ from the listing.</p></div>`;
    const book = $("#ksBook"), depth = $("#ksDepth");
    book.onclick = async () => {
      book.disabled = true;
      depth.textContent = "Requesting bids…";
      try {
        const d = await api("kalshi", { ticker: m.ticker, optIn: true });
        if (!depth.isConnected) return;
        if (d.ticker !== m.ticker) throw Error("Order book ticker mismatch.");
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
        inspect(m);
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
  $("#kalshiView").insertAdjacentHTML("afterbegin", `
    <section id="ksAccount" class="card stack">
      <div class="split">
        <div><div class="eyebrow">Production · Real funds</div><h2>Private balance</h2></div>
        <div class="row"><button type="button" id="ksHideBalance" hidden>Hide</button>
          <button type="button" id="ksReadBalance" class="primary">Show balance</button></div>
      </div>
      <p>Each click sends one signed request to Kalshi. Confirm your key is read-only before continuing.
        Amounts clear after 60 seconds or when you leave this view. No orders or transfers.</p>
      <div id="ksAmounts" hidden></div>
    </section>`);
  const read = $("#ksReadBalance"), hide = $("#ksHideBalance"), box = $("#ksAmounts");
  let version = 0, timer;
  function clear() {
    version++;
    clearTimeout(timer);
    box.replaceChildren();
    box.hidden = hide.hidden = true;
    read.textContent = "Show balance";
  }
  hide.onclick = clear;
  read.onclick = async () => {
    clear();
    const current = version;
    const active = () => current === version && box.isConnected && !document.hidden;
    read.disabled = true;
    box.hidden = hide.hidden = false;
    box.textContent = "Checking Kalshi…";
    try {
      const data = await api("kalshiBalance", { optIn: true });
      if (!active()) return;
      const amount = s => esc(s.replace(/^(-?)([0-9]+)(\.[0-9]{2})0*$/, "$1$2$3"));
      const updated = data.updated ? when(data.updated) : "Unavailable";
      box.innerHTML = `<div class="ksQuotes">
        <div><small>Available balance · USD</small><b>${amount(data.available)}</b></div>
        <div><small>Portfolio value · USD</small><b>${amount(data.portfolio)}</b></div>
        </div><p>Balance updated · ${updated}<br>Received · ${when(data.received)}</p>`;
      read.textContent = "Refresh balance";
      timer = setTimeout(clear, 60000);
    } catch (err) {
      if (active()) box.innerHTML = `<p role="alert" class="red">${esc(err.message)}</p>`;
    } finally {
      read.disabled = false;
    }
  };
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) document.getElementById("ksHideBalance")?.click();
});
window.addEventListener("pagehide", () => document.getElementById("ksHideBalance")?.click());
