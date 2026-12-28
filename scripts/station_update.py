"""Check merged main. Apply only an operator-selected, verified fast-forward."""
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import field55
from physical import require
from storage import exclusive_ledger,ledger_home

REPO = "bartytime4life/B.A.R.T.A-Oracle"
ORIGINS = {"https://github.com/"+REPO, "https://github.com/"+REPO+".git", "git"+"@github.com:"+REPO+".git"}


def git(*args):
    result = subprocess.run(["git",*args],cwd=ROOT,check=True,capture_output=True,
                            env=dict(os.environ,GIT_TERMINAL_PROMPT="0"),timeout=90)
    return result.stdout.decode("utf8").strip()


def clean():
    require(git("branch","--show-current")=="main" and not git("status","--porcelain"),
            "Save local changes and switch to clean main first.")


def update(reviewed=None):
    require(git("remote","get-url","origin") in ORIGINS,"Check the repository origin.")
    require(reviewed is None or re.fullmatch("[a-f0-9]{40}",reviewed),"Provide the full reviewed commit.")
    clean()
    base = git("rev-parse","HEAD")
    git("fetch","--quiet","--no-tags","origin","refs/heads/main")
    target = git("rev-parse","FETCH_HEAD")
    git("merge-base","--is-ancestor",base,target)
    if reviewed is None:
        print("Installed",base)
        print("Remote main",target)
        return
    require(target==reviewed,"Remote revision changed. Review it again.")
    if base==target:
        print("Already current.")
        return
    home=ledger_home()
    require(field55.scheduler(home)=="off","Confirm the timer is stopped before updating.")
    with exclusive_ledger(home):
        folder=field55.directory(home)
        require(not field55.watching(folder),"Stop the watch before updating.")
        before=None
        if (folder/"public.sqlite3").exists():
            before=field55.audit(home)
            name,_=field55.backup(home)
            require(field55.verify_copy(home,name)==(before["entries"],0),"Retry after the journal settles.")
        with field55.guard(folder):
            clean()
            require(git("rev-parse","HEAD")==base,"Installed version changed.")
            require(field55.scheduler(home)=="off" and not field55.watching(folder),"Collector state changed.")
            if before:
                with field55.database(folder/"public.sqlite3") as db:
                    rows=field55.replay(db)
                    require(len(rows)==before["entries"] and (not rows or rows[-1]["hash"]==before["head"]),
                            "New receipts arrived. Retry.")
            git("merge","--ff-only","--no-overwrite-ignore","--quiet",target)
            require(git("rev-parse","HEAD")==target,"Check the installed revision.")
    print("Updated. Verify the journal before restarting.")


if __name__=="__main__":
    try:
        require(len(sys.argv)<=2,"Expected one reviewed revision.")
        update(*sys.argv[1:])
    except Exception:
        sys.exit("Update unavailable. Check connectivity, clean main, reviewed revision, locks and backup.")
