"""Build one version of Oracle from a commit: the package to install, and the archive an update downloads.

    python3 packaging/build.py <number> <commit> <output folder>

Files come straight from Git, not from the working folder. Needs git and dpkg-deb, and no other package.
"""
import gzip
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check_public import scan  # noqa: E402
from versions import included, label, safe_name  # noqa: E402

APP_ID = "com.barta.Oracle"
CONTROL = """Package: barta-oracle
Version: {version}
Architecture: all
Maintainer: bartytime4life on GitHub
Depends: python3 (>= 3.12), python3-gi, gir1.2-gtk-4.0, gir1.2-secret-1, zenity, libglib2.0-bin
Recommends: python3-cryptography
Section: misc
Priority: optional
Homepage: https://github.com/bartytime4life/B.A.R.T.A-Oracle
Description: Local financial research with pretend money
 Oracle runs on this computer only. All money is pretend, and it cannot
 place a real order. Your records stay in your own folder, and removing
 this package leaves them there.
"""
ENTRY = f"""[Desktop Entry]
Type=Application
Version=1.0
X-BARTA-Oracle-Launcher=true
Name=B.A.R.T.A Oracle
Comment=Local financial research with pretend money
Exec=/usr/bin/barta-oracle
Icon={APP_ID}
Terminal=false
Categories=Office;Finance;
StartupNotify=false
"""
START = "#!/bin/sh\nexec /usr/bin/python3 -I -B /usr/lib/barta-oracle/launcher.py \"$@\"\n"


def git(*args) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def files(commit) -> dict:
    """{name: (bytes, runnable)}, exactly as committed. The privacy check runs on each one again."""
    found = {}
    for row in git("ls-tree", "-rz", commit).split(b"\0")[:-1]:
        meta, name = row.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        name = name.decode()
        if not included(name):
            continue
        if kind != "blob" or mode not in ("100644", "100755") or not safe_name(name):
            raise SystemExit(f"Unexpected entry in the commit: {name}")
        data = git("cat-file", "blob", blob)
        scan(name, data)
        found[name] = data, mode == "100755"
    return found


def archive(found, target):
    """The same commit always gives the same bytes."""
    with target.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as packed, \
            tarfile.open(fileobj=packed, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, (data, runnable) in sorted(found.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode = len(data), 0o755 if runnable else 0o644
            tar.addfile(item, io.BytesIO(data))


def package(found, number, commit, target):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "package"

        def put(name, data, mode=0o644):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data if type(data) is bytes else data.encode())
            path.chmod(mode)
        for name, (data, runnable) in found.items():
            put(f"usr/share/barta-oracle/app/{name}", data, 0o755 if runnable else 0o644)
        put("usr/share/barta-oracle/version.json", json.dumps({"version": number, "commit": commit}))
        put("usr/lib/barta-oracle/launcher.py", found["packaging/launcher.py"][0])
        put("usr/bin/barta-oracle", START, 0o755)
        put(f"usr/share/applications/{APP_ID}.desktop", ENTRY)
        put(f"usr/share/icons/hicolor/scalable/apps/{APP_ID}.svg", found["web/oracle.svg"][0])
        put("DEBIAN/control", CONTROL.format(version=label(number)))
        for path in (root, *root.rglob("*")):
            if path.is_dir():
                path.chmod(0o755)
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(root), str(target)], check=True, stdout=subprocess.DEVNULL)


def main(number, commit, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    commit = git("rev-parse", f"{commit}^{{commit}}").decode().strip()
    found = files(commit)
    names = [out / f"oracle-{label(number)}.tar.gz", out / f"barta-oracle_{label(number)}_all.deb"]
    archive(found, names[0])
    package(found, number, commit, names[1])
    return names


if __name__ == "__main__":
    for made in main(int(sys.argv[1]), sys.argv[2], sys.argv[3]):
        print(made)
