"""Key window for Windows and Mac. Runs outside the browser and the server.

It prints one word, saved or cancelled. The key goes only to Windows Credential Manager or the macOS
Keychain. If that store cannot be used, nothing is saved and nothing else is offered.
"""
from __future__ import annotations

from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

import key_store  # noqa: E402
import key_window  # noqa: E402
import stock_key_window  # noqa: E402

KALSHI = {"title": "Kalshi key", "site": key_window.SETTINGS, "open": "Open Kalshi settings",
          "about": "Use a key made only for Oracle, with just the read::portfolio_balance permission. "
                   "Oracle cannot check which permissions a key has.",
          "fields": {"id": "Key ID"}}
STORE_NAME = {"win32": "Windows Credential Manager", "darwin": "the macOS Keychain"}.get(sys.platform, "the system's password store")


def problem(service, code) -> str:
    """A fixed message. It never offers a less safe place for the key."""
    if service != "kalshi":
        errors = stock_key_window.SERVICES[service]["module"].ERRORS
    else:
        errors = {**key_store.ERRORS, **{k: key_window.MESSAGES[k] for k in ("id", "key", "none", "failed")}}
    if code == "locked":
        return "Your password store is locked. Unlock it, then save the key."
    return errors.get(code, errors["failed"])


def save(service, values, path="") -> str:
    """Save and return an empty string, or return a message that repeats nothing."""
    if service != "kalshi":
        return stock_key_window.submit(service, **values)
    try:
        ident = values["id"].strip().encode("utf-8")
        key_store.parse_id(ident)
        if not path:
            raise key_store.Failure("none")
        key_store.save(ident, key_window.read_download(path), "store")
        return ""
    except Exception as error:
        return problem(service, str(error) if isinstance(error, key_store.Failure) else "failed")


class Window:
    def __init__(self, root, service, done):
        import tkinter as tk
        from tkinter import filedialog, ttk
        import webbrowser
        about = KALSHI if service == "kalshi" else stock_key_window.SERVICES[service]
        self.root, self.service, self.done, self.path, self.pick_file = root, service, done, "", filedialog.askopenfilename
        root.title(about["title"] + " · B.A.R.T.A Oracle")
        root.resizable(False, False)
        page = self.page = ttk.Frame(root, padding=22)
        page.grid()

        def text(value, **options):
            label = ttk.Label(page, text=value, wraplength=460, justify="left", **options)
            label.grid(sticky="w", pady=(0, 10))
            return label
        text("Add your " + about["title"], font=("TkDefaultFont", 15, "bold"))
        text(about["about"])
        ttk.Button(page, text=about["open"], command=lambda: webbrowser.open(about["site"])).grid(sticky="w", pady=(0, 12))
        self.entries = {}
        for name, label in about["fields"].items():
            text(label)
            entry = self.entries[name] = ttk.Entry(page, width=56, show="•" if name == "key" else "")
            entry.grid(sticky="we", pady=(0, 12))
            entry.bind("<Return>", self.submit)
        if service == "kalshi":
            text("Private key file")
            ttk.Button(page, text="Choose file…", command=self.choose).grid(sticky="w")
            self.chosen = text("The file you downloaded from Kalshi")
        text(f"Oracle keeps the key in {STORE_NAME}.")
        self.notice = text("", foreground="#b3261e")
        row = ttk.Frame(page)
        row.grid(sticky="e")
        self.unlock = ttk.Button(row, text="Unlock password store", command=lambda: self.check(True))
        self.saver = ttk.Button(row, text="Save key", command=self.submit)
        for column, button in enumerate((self.unlock, ttk.Button(row, text="Cancel", command=root.destroy), self.saver)):
            button.grid(row=0, column=column, padx=(8, 0))
        self.check()
        next(iter(self.entries.values())).focus_set()

    def check(self, ask=False):
        code = ""
        try:
            store = key_store.PasswordStore(self.service)
            store.unlock() if ask else store.ready()
        except key_store.Failure as failure:
            code = str(failure)
        self.unlock.grid() if code == "locked" else self.unlock.grid_remove()
        self.saver.state(["disabled" if code else "!disabled"])
        self.notice["text"] = problem(self.service, code) if code else ""

    def choose(self):
        self.path = self.pick_file(parent=self.root, title="Choose the Kalshi private key file") or self.path
        if self.path:
            self.chosen["text"] = Path(self.path).name

    def submit(self, *_):
        if self.saver.instate(["disabled"]):
            return
        said = save(self.service, {name: entry.get() for name, entry in self.entries.items()}, self.path)
        self.notice["text"] = said
        if said:
            return
        for entry in self.entries.values():
            entry.delete(0, "end")
        self.done()
        if not self.path:
            return self.root.destroy()
        from tkinter import ttk
        for child in self.page.winfo_children():
            child.destroy()
        for line in ("Key saved", f"Oracle saved a copy in {STORE_NAME}. The file you picked is still here:", self.path,
                     "Anyone who can open that file can use the key. Delete it yourself if you do not need it. "
                     "Kalshi shows a private key only once.", "Go back to Oracle to check the connection."):
            ttk.Label(self.page, text=line, wraplength=460, justify="left").grid(sticky="w", pady=(0, 10))
        ttk.Button(self.page, text="Close", command=self.root.destroy).grid(sticky="e")


def main() -> int:
    try:
        service = sys.argv[1]
        key_store.require_desktop_user()
        key_store.no_core_dump()
        import tkinter
        saved = []

        def done():
            # Report now, so a crash after this point cannot hide a saved key.
            print("saved", flush=True)
            saved.append(True)
        root = tkinter.Tk()
        Window(root, service, done)
        root.mainloop()
        if not saved:
            print("cancelled", flush=True)
        return 0
    except Exception:
        # No details. The parent shows a fixed message.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
