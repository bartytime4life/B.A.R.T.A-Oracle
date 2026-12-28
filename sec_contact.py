"""Find, save and remove the name and email address the SEC asks for in each request.

The address is personal, not secret. It goes only to the SEC. Status results,
errors and anything sent to the browser never repeat it.
"""
from __future__ import annotations

import os
import sys

from filings import AGENT, valid_contact
import key_store

FOLDER = ".barta-oracle-sec"
FILE = "contact.txt"
MESSAGES = {
    "none": "No SEC contact is set up.",
    "folder": "Check ~/.barta-oracle-sec and make it private (chmod 700).",
    "files": "Use one private regular file, ~/.barta-oracle-sec/contact.txt, with mode 600.",
    "contact": "The saved SEC contact is not a name followed by an email address. Replace it.",
    "environment": f"{AGENT} is set but is not a name followed by an email address. Correct or remove it.",
}


def _saved() -> str:
    if sys.platform != "linux":
        raise key_store.Failure("none")
    try:
        folder = key_store._open_folder(FOLDER)
    except FileNotFoundError:
        raise key_store.Failure("none") from None
    except OSError:
        raise key_store.Failure("folder") from None
    try:
        data = key_store._file(folder, FILE, 256)
    except FileNotFoundError:
        raise key_store.Failure("none") from None
    except OSError:
        raise key_store.Failure("files") from None
    finally:
        os.close(folder)
    contact = data.decode("ascii", "replace")
    if not valid_contact(contact):
        raise key_store.Failure("contact")
    return contact


def read() -> str:
    """The environment variable wins, so existing setups keep working."""
    declared = os.environ.get(AGENT)
    if declared:
        if not valid_contact(declared):
            raise key_store.Failure("environment")
        return declared
    return _saved()


def state() -> dict:
    """Describe the contact without repeating it."""
    try:
        read()
        code = "saved"
    except key_store.Failure as failure:
        code = str(failure)
    where = "environment" if os.environ.get(AGENT) else None if code == "none" else "folder"
    return {"code": code, "where": where, "message": MESSAGES.get(code, "")}


def save(contact: str):
    key_store.require_desktop_user()
    if not valid_contact(contact):
        raise key_store.Failure("contact")
    folder = key_store._writable_folder(FOLDER)
    try:
        draft = key_store._draft(folder, contact.encode("ascii") + b"\n")
        try:
            key_store._place(folder, draft, FILE)
        except OSError:
            key_store._drop(folder, draft)
            raise
        os.fsync(folder)
    except OSError:
        raise key_store.Failure("files") from None
    finally:
        os.close(folder)


def remove():
    key_store.require_desktop_user()
    try:
        folder = key_store._open_folder(FOLDER)
    except OSError:
        raise key_store.Failure("folder") from None
    try:
        key_store._drop(folder, FILE)
        os.fsync(folder)
    except OSError:
        raise key_store.Failure("files") from None
    finally:
        os.close(folder)
