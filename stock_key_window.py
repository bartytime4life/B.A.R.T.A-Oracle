"""Native window for one stock price key. Runs outside the browser and the server.

It prints one word, saved or cancelled. The key goes only to the desktop password store.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

import alpaca  # noqa: E402
import eodhd  # noqa: E402
import key_store  # noqa: E402

SERVICES = {
    "alpaca": {"module": alpaca, "title": "Alpaca paper key", "site": "https://app.alpaca.markets/", "open": "Open Alpaca",
               "about": "In Alpaca, switch to Paper Trading, then make a new key. Alpaca shows the secret once. "
                        "Oracle uses it to read prices, and to place practice orders you approved if you turn that on. Never enter a live trading key.",
               "fields": {"id": "Key ID, starts with PK", "key": "Secret key"}},
    "eodhd": {"module": eodhd, "title": "EODHD key", "site": "https://eodhd.com/", "open": "Open EODHD",
              "about": "Copy the API key from your EODHD settings. The free plan is enough. "
                       "Oracle uses it to give the AI daily closing prices.",
              "fields": {"key": "API key"}},
}


def submit(service: str, **values) -> str:
    """Save and return an empty string, or return a message that repeats nothing."""
    module = SERVICES[service]["module"]
    try:
        module.KEY.save(**values)
        return ""
    except Exception as error:
        code = str(error) if isinstance(error, key_store.Failure) else ""
        return module.ERRORS[code] if code in module.ERRORS else "The key could not be saved. Try again."


def show(service):
    about = SERVICES[service]
    errors = about["module"].ERRORS
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
    if not Gtk.init_check():
        raise RuntimeError("No desktop display.")

    saved = []
    loop = GLib.MainLoop()
    window = Gtk.Window(title=about["title"] + " · B.A.R.T.A Oracle", default_width=520, resizable=False)
    window.connect("close-request", lambda *_: loop.quit())
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for side in ("top", "bottom", "start", "end"):
        getattr(page, "set_margin_" + side)(22)
    window.set_child(page)

    def text(value, *classes, **options):
        label = Gtk.Label(label=value, xalign=0, wrap=True, max_width_chars=56, **options)
        for name in classes:
            label.add_css_class(name)
        page.append(label)
        return label

    def field(name, entry):
        text(name, "heading")
        entry.set_property("activates-default", True)
        entry.update_property([Gtk.AccessibleProperty.LABEL], [name])
        page.append(entry)
        return entry

    text("Add your " + about["title"], "title-2")
    text(about["about"])
    page.append(Gtk.LinkButton(uri=about["site"], label=about["open"], halign=Gtk.Align.START))
    entries = {name: field(label, Gtk.PasswordEntry(show_peek_icon=True) if name == "key" else Gtk.Entry(max_length=64))
               for name, label in about["fields"].items()}
    text("Saved in your desktop password store.")
    notice = text("", "error", visible=False)
    buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
    unlock = Gtk.Button(label="Unlock password store", visible=False)
    cancel, save = Gtk.Button(label="Cancel"), Gtk.Button(label="Save key")
    save.add_css_class("suggested-action")
    for button in (unlock, cancel, save):
        buttons.append(button)
    page.append(buttons)
    window.set_default_widget(save)

    def warn(value):
        notice.set_label(value)
        notice.set_visible(bool(value))

    def check_store(ask=False):
        try:
            store = key_store.PasswordStore(service)
            store.unlock() if ask else store.ready()
            code = ""
        except key_store.Failure as failure:
            code = str(failure)
        unlock.set_visible(code == "locked")
        save.set_sensitive(not code)
        warn(errors.get(code, errors["store"]) if code else "")

    def finish(*_):
        problem = submit(service, **{name: entry.get_text() for name, entry in entries.items()})
        if problem:
            warn(problem)
            return
        for entry in entries.values():
            entry.set_text("")
        saved.append(True)
        print("saved", flush=True)
        loop.quit()

    unlock.connect("clicked", lambda *_: check_store(True))
    save.connect("clicked", finish)
    cancel.connect("clicked", lambda *_: loop.quit())
    check_store()
    window.present()
    loop.run()
    window.destroy()
    if not saved:
        print("cancelled", flush=True)


def main() -> int:
    try:
        key_store.require_desktop_user()
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.umask(0o077)
        show(sys.argv[1])
        return 0
    except Exception:
        # No details. The parent shows a fixed message.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
