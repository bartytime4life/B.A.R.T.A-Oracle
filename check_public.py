"""Run on staged changes before committing to the public repository."""
import re
import subprocess
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git",*args])


def scan(path,data):
    if re.search(r"(?i)(?:^|/)(?:\.barta-oracle-kalshi|\.oracle-local)/|"
                 r"(?:^|[./])key-id\.txt(?:$|[.~])|\.(?:desktop|pem|key)~?$", path):
        raise ValueError("private local launcher or credential path")
    # A bare Base64 body may have no PEM label. Avoid matching hex digests.
    if re.search(rb"(?m)^[ \t]*(?![a-fA-F0-9]{64})[a-zA-Z0-9+/]{64}[ \t]*\r?$", data):
        raise ValueError("possible unlabelled key material")
    if re.search(r"(?i)(?:^|/)(?:\.env(?:\.|$)|\.private/|credentials/|raw/)|\.(?:key|pem|p12|pfx|db|sqlite\d?|zip|bundle|partial)$",path):
        raise ValueError("restricted path")
    if b"\x00" in data or re.search(rb"(?im)-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:api[_-]?key|token|password)\s*[:=]\s*['\"][^'\"]{12,}|[\\/]Users[\\/][^\\/\s]+[\\/]|/hom[e]/[^/\s]+/|github_pat_[a-zA-Z0-9_]{20,}",data):
        raise ValueError("sensitive pattern or binary, inspect locally")
    if re.search(rb"[\w.+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",data):
        raise ValueError("review email-like text before publication")


if __name__=="__main__":
    for role in ("AUTHOR","COMMITTER"):
        identity=git("var","GIT_"+role+"_IDENT").decode()
        if not identity.startswith("bartytime4life <203533328+bartytime4life"+"@users.noreply.github.com> "):
            raise SystemExit("Set the approved Git no-reply identity locally")
    for raw in git("diff","--cached","--diff-filter=ACMRT","--name-only","-z").split(b"\0"):
        if raw:
            name=raw.decode()
            scan(name,git("show",":"+name))
    print("Staged privacy checks passed. Review the full patch before publishing.")


def inspect_range(base,head):
    """Inspect each intervening commit, including content removed later."""
    identity="bartytime4life <203533328+bartytime4life"+"@users.noreply.github.com>"
    if not all(re.fullmatch("[0-9a-f]{40}",x) for x in (base,head)) or base=="0"*40:
        raise ValueError("expected a verified parent and head")
    git("merge-base","--is-ancestor",base,head)
    commits=git("rev-list",base+".."+head).decode().splitlines()
    for commit in commits:
        meta=git("show","-s","--format=%an <%ae>%n%cn <%ce>",commit).decode().splitlines()
        if meta!=[identity,identity]:
            raise ValueError("unapproved author or committer")
        scan("message",git("show","-s","--format=%B",commit))
        for name in git("diff","--no-renames","--diff-filter=ACMT","--name-only","-z",commit+"^",commit).split(b"\0"):
            if name:
                scan(name.decode(),git("show",commit+":"+name.decode()))
    return len(commits)
