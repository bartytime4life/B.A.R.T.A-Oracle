"""Native window for the SEC contact. Runs outside the browser and the server.

It prints one word, saved or cancelled. The address goes only to a private file.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

import key_store  # noqa: E402
import sec_contact  # noqa: E402

RULES = "https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data"
INVALID = "Enter a name of at least two letters and a full email address. Use plain letters and numbers."
FAILED = "Oracle could not write to its private folder. Any earlier contact was not changed."


def submit(name: str, email: str) -> str:
    """Save and return an empty string, or return a message that repeats nothing."""
    try:
        sec_contact.save(" ".join(name.split()) + " " + email.strip())
        return ""
    except key_store.Failure as failure:
        return INVALID if str(failure) == "contact" else sec_contact.MESSAGES.get(str(failure), FAILED)
    except Exception:
        return FAILED


def show():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
    if not Gtk.init_check():
        raise RuntimeError("No desktop display.")

    saved = []
    loop = GLib.MainLoop()
    window = Gtk.Window(title="SEC contact · B.A.R.T.A Oracle", default_width=520, resizable=False)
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

    def field(name):
        text(name, "heading")
        entry = Gtk.Entry(max_length=100, activates_default=True)
        entry.update_property([Gtk.AccessibleProperty.LABEL], [name])
        page.append(entry)
        return entry

    text("Add your SEC contact", "title-2")
    text("The SEC asks every program that reads its filings to give a name and email address. Oracle sends "
         "them only to the SEC. A project address works well if you prefer not to use a personal one.")
    page.append(Gtk.LinkButton(uri=RULES, label="Read the SEC’s access rules", halign=Gtk.Align.START))
    person, email = field("Name or organization"), field("Email address")
    text("Saved in a private file on this computer. The file is not encrypted.")
    notice = text("", "error", visible=False)
    buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
    cancel, save = Gtk.Button(label="Cancel"), Gtk.Button(label="Save contact")
    save.add_css_class("suggested-action")
    buttons.append(cancel)
    buttons.append(save)
    page.append(buttons)
    window.set_default_widget(save)

    def finish(*_):
        problem = submit(person.get_text(), email.get_text())
        if problem:
            notice.set_label(problem)
            notice.set_visible(True)
            return
        saved.append(True)
        print("saved", flush=True)
        loop.quit()

    save.connect("clicked", finish)
    cancel.connect("clicked", lambda *_: loop.quit())
    window.present()
    loop.run()
    window.destroy()
    if not saved:
        print("cancelled", flush=True)


def main() -> int:
    try:
        key_store.require_desktop_user()
        os.umask(0o077)
        show()
        return 0
    except Exception:
        # No details. The parent shows a fixed message.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
