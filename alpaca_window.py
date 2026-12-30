"""Native window for the Alpaca paper key. Runs outside the browser and the server.

It prints one word, saved or cancelled. The key goes only to the desktop password store.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

import alpaca  # noqa: E402
import key_store  # noqa: E402

DASHBOARD = "https://app.alpaca.markets/"


def submit(ident: str, secret: str) -> str:
    """Save and return an empty string, or return a message that repeats nothing."""
    try:
        alpaca.save(ident, secret)
        return ""
    except Exception as error:
        code = str(error) if isinstance(error, key_store.Failure) else ""
        return alpaca.ERRORS[code] if code in alpaca.ERRORS else "The key could not be saved. Try again."


def show():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
    if not Gtk.init_check():
        raise RuntimeError("No desktop display.")

    saved = []
    loop = GLib.MainLoop()
    window = Gtk.Window(title="Alpaca paper key · B.A.R.T.A Oracle", default_width=520, resizable=False)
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

    text("Add your Alpaca paper key", "title-2")
    text("In Alpaca, switch to Paper Trading, then make a new key. Alpaca shows the secret once. "
         "Oracle uses it only to read prices. Never enter a live trading key.")
    page.append(Gtk.LinkButton(uri=DASHBOARD, label="Open Alpaca", halign=Gtk.Align.START))
    ident = field("Key ID, starts with PK", Gtk.Entry(max_length=64))
    secret = field("Secret key", Gtk.PasswordEntry(show_peek_icon=True))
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
            store = key_store.PasswordStore("alpaca")
            store.unlock() if ask else store.ready()
            code = ""
        except key_store.Failure as failure:
            code = str(failure)
        unlock.set_visible(code == "locked")
        save.set_sensitive(not code)
        warn(alpaca.ERRORS.get(code, alpaca.ERRORS["store"]) if code else "")

    def finish(*_):
        problem = submit(ident.get_text(), secret.get_text())
        if problem:
            warn(problem)
            return
        ident.set_text("")
        secret.set_text("")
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
        show()
        return 0
    except Exception:
        # No details. The parent shows a fixed message.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
