"""Isolated Oracle release slots and verified closed-ledger recovery. Python 3.12+."""
import argparse
from contextlib import closing, ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
from core import Core
import field55
import stock_feed
import stock_paper
import kalshi_paper
from storage import exclusive_ledger

LEDGERS = ("oracle.sqlite3", "stock-practice.sqlite3", "stock-real-prices.sqlite3",
           "kalshi-paper.sqlite3", "forward55/public.sqlite3")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(path, key):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, "Unsupported file")
    require(not any(Path(str(path)+ext).exists() for ext in ("-wal", "-journal", "-shm")),
            "Stop writers and resolve SQLite sidecars first")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite check failed")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        require(version == int(key in (LEDGERS[0], LEDGERS[-1])), "Unsupported schema")
        if key == LEDGERS[0]:
            head = Core.inspect(path)["head"]
        elif key == LEDGERS[-1]:
            events = field55.replay(db)
            head = events[-1]["hash"] if events else field55.GENESIS
        elif key == LEDGERS[3]:
            head = kalshi_paper._replay(db)[2]
        else:
            rules = stock_paper.POLICY if key == LEDGERS[1] else stock_paper.policy(stock_feed.Alpaca)
            head = stock_paper._replay(db, rules)[2]
    return dict(sha256=digest(path), schema=version, head=head)


def inventory(home):
    require(home.is_dir() and not (home/"forward55").is_symlink(), "Missing or redirected ledger home")
    found = {k: inspect(home/k, k) for k in LEDGERS if (home/k).exists() or (home/k).is_symlink()}
    require(LEDGERS[0] in found, "Main ledger required")
    return found


def verify(folder, expected):
    require(not (folder/".incomplete").exists(), "Unfinished copy")
    manifest = folder/"manifest.json"
    require(digest(manifest) == expected, "Keep and supply the independent manifest digest")
    record = json.loads(manifest.read_text())
    require(record == {"format": 1, "files": inventory(folder)}, "Snapshot mismatch")
    return record["files"]


def transfer(source, destination, expected=None):
    """Copy closed application files, with no writers and no database conversion."""
    src, dst = source.resolve(), destination.absolute()
    require(sys.platform == "linux", "Closed-ledger locking requires Linux")
    require(not source.is_symlink() and source.is_dir(), "Select the original directory")
    require(not dst.exists() and not dst.is_symlink() and not dst.resolve().is_relative_to(src),
            "Choose an unused destination outside the source")
    require(not (src/".incomplete").exists(), "Unfinished source")
    with ExitStack() as stack:
        stack.enter_context(exclusive_ledger(src))
        if (src/"forward55").exists():
            stack.enter_context(field55.guard(src/"forward55"))
        before = inventory(src) if expected is None else verify(src, expected)
        require(shutil.disk_usage(dst.parent).free >= sum((src/k).stat().st_size for k in before) + 8388608,
                "Insufficient free space")
        dst.mkdir(mode=0o700)
        marker = dst/".incomplete"
        marker.touch(exist_ok=False)
        for k in before:
            target = dst/k
            target.parent.mkdir(mode=0o700, exist_ok=True)
            with (src/k).open("rb") as reader, target.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
                writer.flush()
                os.fsync(writer)
            target.chmod(0o600)
        require(inventory(src) == before == inventory(dst), "Snapshot changed during copy")
        if expected is None:
            manifest = dst/"manifest.json"
            with manifest.open("x") as f:
                json.dump({"format": 1, "files": before}, f, sort_keys=True)
                f.flush()
                os.fsync(f)
            expected = digest(manifest)
        marker.unlink()
        return expected


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def preflight():
    require(sys.version_info >= (3, 12) and sqlite3.sqlite_version_info >= (3, 31, 0),
            "Use Python 3.12+ with SQLite 3.31+")
    require(shutil.which("git"), "Install Git first")


def check_slot(root, revision):
    require(re.fullmatch("[0-9a-f]{40}", revision), "Supply a full approved revision")
    slot = root/revision
    expected = json.loads((root/(revision+".json")).read_text())
    require(slot.is_dir() and not slot.is_symlink() and expected and
            not any(p.is_symlink() for p in slot.rglob("*")), "Invalid release")
    actual = {p.relative_to(slot).as_posix(): digest(p) for p in slot.rglob("*") if p.is_file()}
    require(actual == expected, "Release files changed")
    return slot


def stage(repo, root, revision):
    preflight()
    require(re.fullmatch("[0-9a-f]{40}", revision), "Supply a full approved revision")
    require(git(repo, "rev-parse", revision+"^{commit}").decode().strip() == revision, "Unknown revision")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    slot = root/revision
    slot.mkdir(mode=0o700)
    paths = {}
    for row in git(repo, "ls-tree", "-rz", revision).split(b"\0")[:-1]:
        meta, key = row.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        name = key.decode()
        target = slot/name
        require(mode in ("100644", "100755") and kind == "blob" and target.resolve().is_relative_to(slot.resolve()),
                "Unexpected release entry")
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(git(repo, "cat-file", "blob", blob))
        target.chmod(0o700 if mode == "100755" else 0o600)
        paths[name] = digest(target)
    require("oracle.py" in paths, "Oracle application missing")
    with (root/(revision+".json")).open("x") as f:
        json.dump(paths, f, sort_keys=True)
    return check_slot(root, revision)


def health(slot):
    probe = """import sys,tempfile
from pathlib import Path
sys.path.insert(0,'.')
from oracle import OracleServer
with tempfile.TemporaryDirectory() as tmp, OracleServer(Path(tmp)) as s:
    if not s.core.dispatch('status')['verified']: raise RuntimeError()
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", probe], cwd=slot, check=True, timeout=120)


def select(root, revision=None, current=None):
    """Only a sandbox pointer changes. There is no production launcher integration."""
    pointer = root/"selection.json"
    state = json.loads(pointer.read_text()) if pointer.exists() else {}
    old = state.get("current")
    require(revision is None or old == current, "Confirm the current revision before switching")
    if revision is None:
        revision = state.get("previous")
    require(revision and revision != old, "No distinct release selected")
    health(check_slot(root, revision))
    with tempfile.NamedTemporaryFile(dir=root, mode="w", delete=False) as tmp:
        json.dump(dict(current=revision, previous=old), tmp)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, pointer)
    return revision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices="diagnose check stage select rollback verify launch guide backup audit restore".split())
    parser.add_argument("--root", type=Path, required=True, help="Private, isolated release directory")
    parser.add_argument("--repo", type=Path, default=SOURCE)
    parser.add_argument("--revision")
    parser.add_argument("--current")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--digest")
    a = parser.parse_args()
    root = a.root.resolve()
    action = a.action
    preflight()
    if action == "diagnose":
        print(sys.version.split()[0], sqlite3.sqlite_version)
        for parent in (Path.cwd(), SOURCE.parent):
            for repo in (parent, parent/"oracle"):
                if (repo/".git").exists():
                    print(repo.name, git(repo, "rev-parse", "HEAD").decode().strip())
        if (root/"selection.json").exists():
            print((root/"selection.json").read_text())
    elif action == "check":
        print(git(a.repo, "ls-remote", "origin", "refs/heads/main").decode().split()[0])
    elif action == "stage":
        stage(a.repo, root, a.revision or "")
        print("Staged", a.revision)
    elif action in ("select", "rollback"):
        require(action == "rollback" or a.revision, "Select requires a revision")
        print("Sandbox selection", select(root, a.revision if action == "select" else None, a.current))
    elif action in ("backup", "restore", "audit"):
        require(a.source and (action == "backup" or a.digest), "Missing source or manifest digest")
        if action == "audit":
            print("Verified ledgers", len(verify(a.source.resolve(), a.digest)))
        else:
            require(a.destination, "Missing destination")
            print("Manifest SHA-256", transfer(a.source, a.destination, a.digest if action == "restore" else None))
    else:
        revision = json.loads((root/"selection.json").read_text())["current"]
        slot = check_slot(root, revision)
        if action == "verify":
            health(slot)
            print("Verified sandbox", revision)
        elif action == "guide":
            print((slot/"README.md").read_text(encoding="utf-8"))
        else:
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run([sys.executable, "-E", "-s", "-B", "oracle.py", "--home", tmp],
                               cwd=slot, check=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, KeyError, IndexError):
        sys.exit("Stopped. Check the pinned revision, private paths, available space and verified receipts.")
