"""One ledger selection policy shared by the Linux desktop and terminal."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys

WORKSPACE = Path(__file__).resolve().parent.parent / ".oracle-local"
CONFLICT = "Two paper ledgers exist. Select the intended directory with --home. Neither was changed."


def ledger_home(explicit=None):
    override = explicit or os.environ.get("ORACLE_HOME")
    if override:
        return Path(override).expanduser().resolve()
    default = Path.home() / ".barta-oracle"
    existing = WORKSPACE / "oracle.sqlite3"
    if sys.platform != "linux" or not existing.exists():
        return default
    other = default / "oracle.sqlite3"
    if other.exists() and other.resolve() != existing.resolve():
        raise ValueError(CONFLICT)
    # Never silently adopt a shared or redirected workspace database.
    if (WORKSPACE.is_symlink() or existing.is_symlink() or not existing.is_file()
            or any(p.stat().st_uid != os.geteuid() or p.stat().st_mode & 0o077
                   for p in (WORKSPACE, existing))):
        raise ValueError("Check ownership and private permissions on the workspace ledger.")
    return WORKSPACE


@contextmanager
def exclusive_ledger(home):
    """Keep one Linux application server per directory, including the paper-only launcher."""
    if sys.platform != "linux":
        yield
        return
    import fcntl
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(home, os.O_DIRECTORY | os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Ledger already in use. Close the other Oracle server first.") from None
        yield
    finally:
        os.close(fd)
