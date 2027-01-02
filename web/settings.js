"use strict";

// The installed app: its version, updates and start at login. A press here is the only thing that starts a change.
// Notes come from GitHub, so they are always shown as plain text.
const changeSteps = { download: "Downloading the new version", check: "Trying the version on a copy of your records",
  wait: "Waiting a few minutes for the weather study’s check to pass", switch: "Closing Oracle and changing the version", leave: "Closing Oracle to remove it" };
const lastWords = {
  changed: l => `Oracle now runs version ${l.name}. Your records were checked and are all there.`,
  returned: l => `Version ${l.name} did not start, so Oracle went back to the one before it. Your records are unchanged.`,
  stayed: l => `The version was not changed. ${l.words}`,
};
const reopening = "Oracle is closing and opens again in a new tab. You can close this one.";
const removing = "Oracle is closing. Ubuntu then asks for your password to remove the program. You can close this tab.";
const clock = seconds => new Date(seconds * 1000).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

// Used by Settings and by the note on Decisions, so both work the same way.
function versionDesk(box, draw, look = false) {
  let timer = 0, leaving = "", busy = false;
  async function run(action, payload = {}) {
    clearTimeout(timer);
    let s;
    try {
      s = await api(action, payload);
    } catch (err) {
      if (!box.isConnected) return;
      if (leaving && err instanceof TypeError) return draw(null, leaving);
      const text = err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message;
      if (action === "appStatus") return draw(null, text);
      return run("appStatus").then(() => { const p = box.querySelector(".apSaid"); if (p) p.textContent = text; });
    }
    if (!box.isConnected) return;
    leaving = { switch: reopening, leave: removing }[s.work?.step] || "";
    draw(s);
    if (s.work) timer = setTimeout(run, 700, "appStatus");
    else if (look && s.back?.fits === null) timer = setTimeout(run, 1000, "appLook");
  }
  // Only a real press counts, and a second one does nothing while the first is on its way.
  const press = (el, action, payload, ready = () => true) => {
    if (el) el.onclick = async e => {
      if (!e.isTrusted || busy || !ready()) return;
      busy = true;
      box.querySelectorAll("button, input").forEach(b => { b.disabled = true; });
      try { await run(action, typeof payload === "function" ? payload() : payload); } finally { busy = false; }
    };
  };
  return { run, press };
}

const working = w => `<div role="status"><p><b>${changeSteps[w.step]}</b>${w.step === "download" ? ` · ${w.done}%` : ""}</p>
  <p>${w.step === "leave" ? removing : w.step === "switch" ? reopening : "You can keep using Oracle until it closes. It opens again by itself."}</p></div>`;

function newVersion(s) {
  const n = s.new, ends = s.ends === n.id;
  return `<h2>Version ${esc(n.name)} is ready</h2>
    <div class="apNotes">${esc(n.notes.trim())}</div>
    ${s.problem ? `<p class="red">${esc(s.problem)}</p>` : ""}
    ${ends ? `<p class="gold"><b>This version would end the AI’s locked test.</b> It changes the AI or its rules, so the test you locked no longer fits. Its results stay in your record, but a new test starts from zero. You can also stay on this version for as long as you like.</p>` : ""}
    ${s.wait ? `<p>${esc(s.wait)}</p>` : `<p>Oracle checks the download, tries it on a copy of your records, closes, and opens again. If the new version does not start, the old one comes back.</p>`}
    <div class="row"><button type="button" class="${ends ? "danger" : "primary"}" data-ap="${ends ? "end" : "update"}" ${s.wait ? "disabled" : ""}>${ends ? "End the test and update" : "Update"}</button>
      <button type="button" data-ap="later">Later</button></div><p class="apSaid red" role="status"></p>`;
}

function connectNew(box, desk, s) {
  const on = name => box.querySelector(`[data-ap="${name}"]`), version = s.new?.id;
  desk.press(on("update"), "appUpdate", { version, endTest: false });
  desk.press(on("end"), "appUpdate", { version, endTest: true });
  desk.press(on("later"), "appLater", { version });
}

// On the first page: a new version, a change on its way, or how the last one went.
function versionNote(box) {
  if (!connected || document.body.dataset.kalshiBalance !== "yes") return;
  const desk = versionDesk(box, (s, text) => {
    const show = s ? s.work || s.last || s.new && !s.new.later : text === reopening;
    box.innerHTML = !show ? "" : `<section class="card stack" id="apNote">${!s ? `<p role="status">${text}</p>` : s.work ? working(s.work)
      : s.last ? `<p role="status">${esc(lastWords[s.last.what](s.last))}</p><div><button type="button" data-ap="seen">OK</button></div>` : newVersion(s)}</section>`;
    if (!s) return;
    connectNew(box, desk, s);
    desk.press(box.querySelector('[data-ap="seen"]'), "appSeen");
  });
  desk.run("appStatus");
}

// Everything Oracle does by itself, in one place. A switch here is the same as the one on the part's own page.
const autoSwitch = {
  week: on => ["managedJob", { on, prices: "real" }], reading: on => ["readingSwitch", { on }],
  arena: on => ["arenaSwitch", { on }], evening: on => ["eveningSwitch", { on }],
};
function automaticDesk(box) {
  const states = { on: ["On", "glow"], off: ["Off", ""], setup: ["Not set up", "gold"], always: ["On", "glow"] };
  async function load(text = "", bad = false) {
    let d;
    try { d = await api("automatic"); } catch (err) { d = { rows: [], unknown: [], failed: err instanceof TypeError ? "Reopen Oracle from the launcher to reconnect." : err.message }; }
    if (!box.isConnected) return;
    box.innerHTML = `<section class="card stack" id="auCard"><h2>What Oracle does by itself</h2>
      <p>None of this approves an order, locks a test or installs anything.</p>
      <p id="auSaid" role="status" class="${bad ? "red" : ""}">${esc(text)}</p>${d.failed ? `<p class="red">${esc(d.failed)}</p>` : ""}
      ${d.unknown.length ? `<p class="gold">Oracle could not read ${esc(d.unknown.join(", "))} just now.</p>` : ""}
      ${d.rows.map(r => `<article class="stack auRow" data-auto="${r.key}"><div class="split"><h3>${esc(r.name)}</h3>${tag(...states[r.state])}</div><p>${esc(r.what)}</p>
        ${(r.problems || []).map(p => `<p class="red">${esc(p)}</p>`).join("")}
        <div>${lines([["Last", r.last ? clock(r.last) : esc(r.lastWords || "Not yet")], ["Next", r.next ? clock(r.next) : esc(r.nextWords || (r.state === "always" ? "When there is something to do" : "Nothing planned"))], ["Contacts", esc(r.contacts)]])}</div>
        <div class="row">${r.switch ? `<button type="button" data-switch="${r.switch}" data-on="${r.state !== "on"}">${r.state === "on" ? "Turn off" : "Turn on"}</button>` : ""}
          ${r.link ? `<button type="button" data-action="go:${r.link.page}">${r.state === "setup" ? "Set it up" : esc(r.link.label)}</button>` : ""}</div></article>`).join("")}</section>`;
    box.querySelectorAll("[data-switch]").forEach(el => { el.onclick = async () => {
      const on = el.dataset.on === "true", name = el.closest("[data-auto]").querySelector("h3").textContent;
      el.disabled = true;
      try { await api(...autoSwitch[el.dataset.switch](on)); load(`${name}: ${on ? "on" : "off"}.`); } catch (err) { load(err.message, true); }
    }; });
  }
  load();
}

function settingsPage() {
  main.innerHTML = title("Settings", "What runs by itself, version, updates and start at login");
  if (!connected || document.body.dataset.kalshiBalance !== "yes") {
    main.innerHTML += '<section class="card stack"><h2>Not available here</h2><p>These settings belong to the installed Linux desktop app.</p></section>';
    return;
  }
  main.insertAdjacentHTML("beforeend", '<div id="auto" class="stack"></div><div id="settings" class="stack"><p class="note" role="status">Opening…</p></div>');
  automaticDesk($("#auto"));
  const box = $("#settings");
  const desk = versionDesk(box, (s, text) => {
    if (!s) box.innerHTML = `<p class="note" role="status">${esc(text)}</p>`;
    else if (!s.installed) box.innerHTML = `<section class="card stack"><h2>This copy runs from a folder</h2>
      <p>It was not installed from the Oracle package, so it can’t update itself here. The Start guide explains how to install it with a click. Your records stay where they are.</p></section>`;
    else show(s);
  }, true);
  desk.run("appStatus");

  // What the owner chose so far. Records are kept unless chosen otherwise, and deleting them takes a second page.
  const choice = { records: "keep", keys: false, sure: false };
  function removal(s) {
    const asks = choice.sure ? `<p class="red"><b>Delete all of your records?</b></p>
        <p>This moves the folder <code style="overflow-wrap:anywhere">${esc(s.home)}</code> to the Trash, with everything in it: ${esc(s.contents.join(", "))}.
          It holds your decisions, forecasts and the AI’s test. After you empty the Trash, nobody can bring them back. A second copy on another drive stays where it is.</p>
        <div class="row"><button type="button" class="danger" data-ap="delete">Yes, delete my records and uninstall</button><button type="button" data-ap="keep">No, go back</button></div>`
      : `<label class="labCheck"><input type="radio" name="apRecords" value="keep" ${choice.records === "keep" ? "checked" : ""}> Keep my records. They stay in the folder above, and Oracle finds them if you install it again.</label>
        <label class="labCheck"><input type="radio" name="apRecords" value="delete" ${choice.records === "delete" ? "checked" : ""}> Delete everything. Oracle asks once more first.</label>
        <label class="labCheck"><input type="checkbox" id="apKeys" ${choice.keys ? "checked" : ""}> Also remove the saved keys and the SEC contact from this computer. They keep working at each service until you cancel them there.</label>
        <p>Ollama and its AI models are never removed.</p>${s.wait ? `<p>${esc(s.wait)}</p>` : ""}
        <div><button type="button" class="danger" data-ap="uninstall" ${s.wait ? "disabled" : ""}>Uninstall</button></div>`;
    return `<section class="card stack" id="apRemove"><h2>Uninstall Oracle</h2>${asks}</section>`;
  }

  function connectRemoval(s) {
    const on = name => box.querySelector(`[data-ap="${name}"]`);
    box.querySelectorAll('[name="apRecords"]').forEach(el => { el.onchange = () => { choice.records = el.value; }; });
    if ($("#apKeys")) $("#apKeys").onchange = e => { choice.keys = e.target.checked; };
    if (choice.sure) {
      desk.press(on("delete"), "appUninstall", { records: "delete", keys: choice.keys, confirm: "delete" });
      on("keep").onclick = () => { Object.assign(choice, { records: "keep", sure: false }); show(s); };
    } else if (on("uninstall")) {
      desk.press(on("uninstall"), "appUninstall", () => ({ records: "keep", keys: choice.keys, confirm: "" }), () => {
        if (choice.records === "keep") return true;
        choice.sure = true;
        show(s);
        return false;
      });
    }
  }

  function show(s) {
    const back = s.back, busy = s.work ? "disabled" : "", ends = back && s.ends === back.id;
    box.innerHTML = `<section class="card stack" id="apVersion"><div class="split"><h2>Version ${esc(s.version)}</h2>${s.new || s.checkProblem || !s.checked ? "" : tag("Up to date", "glow")}</div>
        ${s.last ? `<p>${esc(lastWords[s.last.what](s.last))}</p>` : ""}
        ${s.work ? working(s.work) : ""}
        ${s.problem && !s.new ? `<p class="red">${esc(s.problem)}</p>` : ""}
        <p>${s.checked ? `Last looked ${clock(s.checked)}. ` : ""}Oracle asks GitHub once a day. It sends nothing about you, and never installs anything by itself.</p>
        ${s.checkProblem ? `<p class="red">${esc(s.checkProblem)}</p>` : ""}
        <div><button type="button" data-ap="check" ${busy}>Check for updates</button></div>${s.new && !s.work ? "" : '<p class="apSaid red" role="status"></p>'}</section>
      ${s.new && !s.work ? `<section class="card stack" id="apNew">${newVersion(s)}</section>` : ""}
      ${back && !s.work ? `<section class="card stack" id="apBack"><h2>Go back to version ${esc(back.name)}</h2>
        <p>${back.fits === null ? "Checking whether it can read your records…" : back.fits ? esc(s.wait) || "It can read all of your records. Nothing you saved is lost."
          : `This is off, because the older version can’t read your records as they are now. ${esc(back.why)}`}</p>
        ${ends ? '<p class="gold"><b>Going back would end the AI’s locked test,</b> because the older version has a different AI or different rules.</p>' : ""}
        <div><button type="button" class="${ends ? "danger" : ""}" data-ap="back" ${back.fits && !s.wait ? "" : "disabled"}>${ends ? "End the test and go back" : "Go back"}</button></div></section>` : ""}
      <section class="card stack" id="apLogin"><h2>Start at login</h2>
        <label class="labCheck"><input type="checkbox" ${s.login ? "checked" : ""} ${busy}> Start Oracle quietly when I log in, so the weekly work can run with no window open.</label></section>
      <section class="card stack"><h2>Your records</h2><p>They are kept in <code style="overflow-wrap:anywhere">${esc(s.home)}</code>. Updates never move them, and Oracle makes a checked copy before each one.</p></section>
      ${s.work ? "" : removal(s)}`;
    if (!s.work) connectRemoval(s);
    connectNew(box, desk, s);
    desk.press(box.querySelector('[data-ap="check"]'), "appCheck");
    if (back) desk.press(box.querySelector('[data-ap="back"]'), "appBack", { version: back.id, endTest: ends });
    desk.press(box.querySelector("#apLogin input"), "appLogin", { on: !s.login });
  }
}
