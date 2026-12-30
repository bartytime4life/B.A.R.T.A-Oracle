"use strict";

// This page never holds a key. It asks the local server to open a separate window and shows status.
const connectionStates = {
  none: ["Not set up", ""],
  saved: ["Saved", "green"],
  attention: ["Needs attention", "gold"],
};
const keyPlaces = { store: "Desktop password store", folder: "Private folder, not encrypted" };
const stockKeys = {
  alpaca: { use: "Oracle uses this key only to read stock prices for the managed account.",
    none: "Add a free paper account key to use real stock prices with pretend money.",
    site: "https://app.alpaca.markets/signup", open: "Create a paper account", warn: " Never use a live trading key here." },
  eodhd: { use: "Oracle uses this key only to give the AI daily closing prices.",
    none: "The AI needs these prices to work on the real price account. The free plan is enough.",
    site: "https://eodhd.com/", open: "Create a free account", warn: "" },
};
const kalshiSettings = '<a href="https://kalshi.com/account/profile" target="_blank" rel="noopener noreferrer">Kalshi settings</a>';

function connectionsPage() {
  main.innerHTML = title("Connections", "Keys and contact details for services Oracle can read");
  if (!connected || document.body.dataset.kalshiBalance !== "yes") {
    main.innerHTML += `<section class="card stack"><h2>Kalshi</h2>
      <p>For now, you can set up keys only in the Linux desktop app. Start it with the B.A.R.T.A Oracle shortcut or Start-Kalshi.sh.</p>
      <p>Public Kalshi prices need no key.</p></section>
      <section class="card stack"><h2>SEC contact</h2>
      <p>Filings need a name and email address for the SEC. The News &amp; filings guide explains how to set it without the Linux desktop app.</p></section>`;
    return;
  }
  main.insertAdjacentHTML("beforeend", `<div id="connections" class="stack">
    <p id="cnNotice" class="note" role="status">Checking saved keys…</p>
    <div id="cnList" class="stack"></div>
    <p>Keys and contact details are entered in a separate window, never on this page. Never paste a key into a browser, chat or command.</p>
  </div>`);
  const view = $("#connections"), notice = $("#cnNotice"), list = $("#cnList");

  function say(text, bad = false) {
    notice.textContent = text;
    notice.classList.toggle("red", bad);
    notice.hidden = !text;
  }

  async function send(action, payload = {}) {
    list.querySelectorAll("button, input").forEach(el => { el.disabled = true; });
    try {
      const data = await api(action, payload);
      if (view.isConnected) render(data);
    } catch (err) {
      if (!view.isConnected) return;
      const message = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
      if (action === "connections") {
        list.innerHTML = '<button type="button" id="cnRetry">Try again</button>';
        $("#cnRetry").onclick = () => send("connections");
      } else {
        await send("connections");
      }
      if (view.isConnected) say(message, true);
    }
  }

  function render(data) {
    say(data.notice);
    if (data.window) {
      say("A setup window is open. Finish there. This page updates when you close it.");
      list.innerHTML = "";
      setTimeout(() => { if (view.isConnected) send("connections"); }, 1500);
      return;
    }
    list.innerHTML = data.services.map(s => s.service === "sec" ? contactCard(s) : stockKeys[s.service] ? stockCard(s) : card(s)).join("");
    data.services.forEach(s => s.service === "sec" ? connectContact(s) : stockKeys[s.service] ? connectStock(s) : connect(s));
  }

  function card(s) {
    const [label, color] = connectionStates[s.state];
    document.body.dataset.kalshiKey = s.state === "saved" ? "ready" : "off";
    const about = s.state === "saved"
      ? "This key passed Oracle’s local checks. That does not mean Kalshi has accepted it."
      : s.state === "none" ? "Add a key to see your Kalshi balance. Everything else in Oracle works without one." : s.copies.length > 1 ? "Oracle found two keys, so it is using neither. Choose which one to use."
        : s.copies.length ? "Oracle found a key you have not chosen. Choose it to start using it, or add another." : esc(s.message);
    return `<section class="card stack" id="cn-${esc(s.service)}">
      <div class="split"><h2>${esc(s.name)}</h2>${tag(label, color)}</div>
      <p class="cnAbout">${about}</p>
      ${s.where ? lines([["Kept in", keyPlaces[s.where]]]) : ""}
      ${s.copies.length ? `<div class="row">${s.copies.map(place =>
        `<button type="button" data-use="${place}">Use the key in the ${place === "store" ? "password store" : "private folder"}</button>`).join("")}</div>` : ""}
      <div class="row">
        <button type="button" class="primary" data-key="add">${s.where ? "Replace key" : "Add key"}</button>
        ${s.movable ? '<button type="button" data-key="move">Move to password store</button>' : ""}
        ${s.where ? '<button type="button" data-key="remove">Remove key</button>' : ""}
      </div>
      ${s.state === "saved" ? `<hr><h3>Check with Kalshi</h3>
        <label class="ksPermission"><input type="checkbox" class="cnReadOnly" autocomplete="off">
          <span>I checked this key in ${kalshiSettings}. It allows balance reads and has no write permissions.</span></label>
        <div class="row"><button type="button" data-key="check" disabled>Check connection</button></div>
        <p class="cnResult" role="status">Sends one balance request to Kalshi. No amounts are shown here.</p>` : ""}
    </section>`;
  }

  function stockCard(s) {
    const [label, color] = connectionStates[s.state], saved = s.state === "saved", about = stockKeys[s.service];
    return `<section class="card stack" id="cn-${esc(s.service)}">
      <div class="split"><h2>${esc(s.name)}</h2>${tag(label, color)}</div>
      <p class="cnAbout">${saved ? about.use
        : s.state === "none" ? about.none : esc(s.message)}</p>
      ${saved ? lines([["Kept in", keyPlaces.store]]) : `<p><a href="${about.site}" target="_blank" rel="noopener noreferrer">${about.open}</a>.${about.warn}</p>`}
      <div class="row"><button type="button" class="primary" data-stock="Add">${saved ? "Replace key" : "Add key"}</button>
        ${saved ? `<button type="button" data-stock="Check">Check connection</button>` : ""}
        ${s.state === "none" ? "" : `<button type="button" data-stock="Remove">Remove key</button>`}</div></section>`;
  }

  function connectStock({ service }) {
    $("#cn-" + service).querySelectorAll("[data-stock]").forEach(el => {
      const action = "connection" + el.dataset.stock, removing = el.dataset.stock === "Remove";
      el.onclick = () => {
        if (!removing || window.confirm("Remove this key from this computer? It keeps working until you delete or replace it at the service."))
          send(action, removing ? { service, confirm: "remove" } : { service });
      };
    });
  }

  // The server never sends the address, so this can only say whether one is saved.
  function contactCard(s) {
    const [label, color] = connectionStates[s.state];
    const fixed = s.where === "environment";
    return `<section class="card stack" id="cn-sec">
      <div class="split"><h2>${esc(s.name)}</h2>${tag(label, color)}</div>
      <p class="cnAbout">${s.state === "attention" ? esc(s.message) : "The SEC asks for a name and email address with each filing request. Oracle sends them only to the SEC. A project address works well."}</p>
      ${s.where ? lines([["Kept in", fixed ? "ORACLE_SEC_USER_AGENT setting" : "Private file, not encrypted"]]) : ""}
      ${fixed ? "<p>Oracle is using the setting from your environment. Change it there.</p>" : `<div class="row">
        <button type="button" class="primary" data-contact="add">${s.where ? "Replace contact" : "Add contact"}</button>
        ${s.where ? '<button type="button" data-contact="remove">Remove contact</button>' : ""}</div>`}
    </section>`;
  }

  function connectContact() {
    const box = $("#cn-sec"), service = "sec";
    const add = box.querySelector('[data-contact="add"]'), remove = box.querySelector('[data-contact="remove"]');
    if (add) add.onclick = () => send("connectionAdd", { service });
    if (remove) remove.onclick = () => {
      if (window.confirm("Remove the SEC contact from this computer? Filings cannot refresh without one."))
        send("connectionRemove", { service, confirm: "remove" });
    };
  }

  function connect(s) {
    const box = $("#cn-" + s.service), service = s.service;
    const on = (name, run) => { const el = box.querySelector(`[data-key="${name}"]`); if (el) el.onclick = run; };
    on("add", () => send("connectionAdd", { service }));
    on("move", () => {
      if (window.confirm("Move this key into the desktop password store and delete the files in Oracle’s private folder?"))
        send("connectionMove", { service, confirm: "move" });
    });
    on("remove", async () => {
      if (!window.confirm("Remove the key Oracle uses from this computer? The key keeps working at Kalshi until you delete it there.")) return;
      await send("connectionRemove", { service, confirm: "remove" });
      if (view.isConnected && !notice.classList.contains("red")) {
        notice.innerHTML = `Oracle’s copy of the key was removed. This did not cancel it at Kalshi. You can delete it in ${kalshiSettings}.`;
        notice.hidden = false;
      }
    });
    box.querySelectorAll("[data-use]").forEach(el => {
      el.onclick = () => send("connectionChoose", { service, use: el.dataset.use });
    });
    const permission = box.querySelector(".cnReadOnly");
    if (!permission) return;
    const check = box.querySelector('[data-key="check"]'), result = box.querySelector(".cnResult");
    let waiting = false;
    const update = () => { check.disabled = waiting || !permission.checked; };
    permission.checked = false;
    permission.onchange = update;
    check.onclick = async () => {
      if (waiting || !permission.checked) return;
      waiting = true;
      update();
      result.className = "cnResult";
      result.textContent = "Checking Kalshi…";
      let delay = 2;
      try {
        const data = await api("kalshiVerify", { optIn: true, readOnlyConfirmed: true });
        result.textContent = data.verified === true ? "Kalshi accepted the key." : "Could not verify the connection.";
      } catch (err) {
        delay = err.retryAfter || delay;
        result.classList.add("red");
        result.textContent = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
      }
      setTimeout(() => { waiting = false; update(); }, delay * 1000);
    };
  }

  send("connections");
}
