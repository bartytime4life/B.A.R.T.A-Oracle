"""Native window for adding a Kalshi key. Runs outside the browser and the server.

It prints one word, saved or cancelled. The key goes only to the place the person picks.
"""
from __future__ import annotations

import os
from pathlib import Path
import stat
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

import key_store  # noqa: E402

SETTINGS = "https://kalshi.com/account/profile"
MESSAGES = {
    "id": "That does not look like a Kalshi key ID. Copy it again from your Kalshi settings.",
    "key": "That file is not a complete Ed25519 or RSA-2048 private key. Pick the file Kalshi gave you.",
    "none": "Choose your private key file first.",
    "choose": "Pick where to save the key.",
    "files": "Oracle could not write to its private folder. Your earlier key was not changed.",
    "store": "Oracle could not reach the desktop password store. You can use the private folder instead.",
    "locked": "The desktop password store is locked. Unlock it, or use the private folder instead.",
    "failed": "The key could not be saved. Try again.",
}


def message(error) -> str:
    code = str(error) if isinstance(error, key_store.Failure) else "failed"
    return MESSAGES.get(code) or key_store.ERRORS.get(code, MESSAGES["failed"])


def read_download(path: str) -> bytes:
    """Read a picked key file once. Leave it where it is."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "rb") as source:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise key_store.Failure("key")
            data = source.read(key_store.KEY_LIMIT + 1)
    except OSError:
        raise key_store.Failure("key") from None
    if len(data) > key_store.KEY_LIMIT:
        raise key_store.Failure("key")
    return data


def show():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
    if not Gtk.init_check():
        raise RuntimeError("No desktop display.")

    saved = []
    loop = GLib.MainLoop()
    window = Gtk.Window(title="Kalshi key · B.A.R.T.A Oracle", default_width=520, resizable=False)
    window.connect("close-request", lambda *_: loop.quit())

    def box(spacing=12):
        return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)

    def text(value, *classes, **options):
        label = Gtk.Label(label=value, xalign=0, wrap=True, max_width_chars=56, **options)
        for name in classes:
            label.add_css_class(name)
        return label

    page = box()
    for side in ("top", "bottom", "start", "end"):
        getattr(page, "set_margin_" + side)(22)
    window.set_child(page)

    page.append(text("Add your Kalshi key", "title-2"))
    page.append(text("Use a key made only for Oracle, with just the read::portfolio_balance "
                     "permission. Oracle cannot check which permissions a key has."))
    page.append(Gtk.LinkButton(uri=SETTINGS, label="Open Kalshi settings", halign=Gtk.Align.START))

    page.append(text("Key ID", "heading"))
    ident = Gtk.Entry(max_length=64)
    ident.update_property([Gtk.AccessibleProperty.LABEL], ["Key ID"])
    page.append(ident)

    page.append(text("Private key file", "heading"))
    picked = {"path": None}
    row = Gtk.Box(spacing=12)
    pick = Gtk.Button(label="Choose file…")
    chosen = text("The file you downloaded from Kalshi", hexpand=True)
    row.append(pick)
    row.append(chosen)
    page.append(row)

    page.append(text("Save in", "heading"))
    store = Gtk.CheckButton(label="Desktop password store (recommended)")
    folder = Gtk.CheckButton(label="Private folder, not encrypted", group=store)
    unlock = Gtk.Button(label="Unlock password store", halign=Gtk.Align.START, visible=False)
    page.append(store)
    page.append(unlock)
    page.append(folder)

    notice = text("", "error", visible=False)
    page.append(notice)
    buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
    cancel, save = Gtk.Button(label="Cancel"), Gtk.Button(label="Save key")
    save.add_css_class("suggested-action")
    buttons.append(cancel)
    buttons.append(save)
    page.append(buttons)
    window.set_default_widget(save)
    ident.set_activates_default(True)

    def warn(value=""):
        notice.set_label(value)
        notice.set_visible(bool(value))

    def check_store(ask=False):
        # Never switch to the folder without the person picking it.
        try:
            password_store = key_store.PasswordStore()
            password_store.unlock() if ask else password_store.ready()
            code = ""
        except key_store.Failure as failure:
            code = str(failure)
        store.set_sensitive(not code)
        store.set_active(not code)
        unlock.set_visible(code == "locked")
        warn(message(key_store.Failure(code)) if code else "")
        return code

    try:
        in_use = key_store.locate()
    except key_store.Failure:
        in_use = None
    if not check_store() and in_use == "folder":
        folder.set_active(True)
    unlock.connect("clicked", lambda *_: check_store(True))

    def opened(dialog, task):
        try:
            found = dialog.open_finish(task)
        except GLib.Error:
            return
        picked["path"] = found.get_path() if found else None
        chosen.set_label(found.get_basename() if picked["path"] else "Pick a file on this computer")

    pick.connect("clicked", lambda *_: Gtk.FileDialog(title="Choose the Kalshi private key file").open(
        window, None, opened))

    def finish(place):
        # Report now, so a crash after this point cannot hide a saved key.
        print("saved", flush=True)
        saved.append(place)
        page_done = box()
        for side in ("top", "bottom", "start", "end"):
            getattr(page_done, "set_margin_" + side)(22)
        page_done.append(text("Key saved", "title-2"))
        page_done.append(text("Oracle saved a copy in " + (
            "your desktop password store." if place == "store" else "its private folder.")))
        page_done.append(text("The file you picked is still here. Oracle did not change it:"))
        page_done.append(text(picked["path"], "monospace", selectable=True))
        page_done.append(text("Anyone who can open that file can use the key. Delete it yourself if you "
                              "do not need it. Kalshi shows a private key only once."))
        page_done.append(text("Go back to Oracle to check the connection."))
        close = Gtk.Button(label="Close", halign=Gtk.Align.END)
        close.connect("clicked", lambda *_: loop.quit())
        page_done.append(close)
        window.set_child(page_done)
        close.grab_focus()

    def submit(*_):
        warn()
        place = "store" if store.get_active() else "folder" if folder.get_active() else ""
        try:
            key_store.parse_id(ident.get_text().strip().encode("utf-8"))
            if not picked["path"]:
                raise key_store.Failure("none")
            if not place:
                raise key_store.Failure("choose")
            key_store.save(ident.get_text().encode("ascii"), read_download(picked["path"]), place)
        except Exception as error:
            warn(message(error))
            return
        ident.set_text("")
        finish(place)

    save.connect("clicked", submit)
    cancel.connect("clicked", lambda *_: loop.quit())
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
