"""Used by GitHub only: turn a commit on main, whose checks all passed, into a draft release.

The version number is the count of merges on main, so it always rises and always names the same commit.
"""
import json
from pathlib import Path
import subprocess
import sys

import build
from versions import label

REPO = "bartytime4life/B.A.R.T.A-Oracle"
CHECKS = {"Verify offline research build", "Verify on macOS", "Keep personal data out"}


def api(path, *options):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}", *options]) or b"null")


def passed(runs) -> bool:
    """Every check ran for this commit on main, and the newest run of each succeeded."""
    newest = {}
    for run in sorted(runs, key=lambda r: r["id"]):
        if run["event"] == "push" and run["head_branch"] == "main" and run["name"] in CHECKS:
            newest[run["name"]] = run["conclusion"]
    return set(newest) == CHECKS and set(newest.values()) == {"success"}


def notes(before, commit) -> str:
    """The title of every pull request since the last published version. The owner can edit this on GitHub."""
    log = build.git("log", "--first-parent", "--format=%b%x00", f"{before}..{commit}" if before else f"{commit}~1..{commit}").decode()
    titles = [next((line.strip() for line in body.splitlines() if line.strip()), "") for body in log.split("\0")]
    return "\n".join(f"- {title}" for title in titles if title) or "- Small fixes"


def main(commit):
    if not passed(api(f"actions/runs?head_sha={commit}&per_page=100")["workflow_runs"]):
        return print("Some checks have not passed yet. The last one to finish starts this again.")
    if api("commits/main")["sha"] != commit:
        return print("A newer commit is on main. It gets its own version.")
    number = int(build.git("rev-list", "--count", "--first-parent", commit))
    releases = api("releases?per_page=100")
    if any(r["tag_name"] == f"v{label(number)}" for r in releases):
        return print("This version was already prepared.")
    published = [r["tag_name"] for r in releases if not r["draft"] and not r["prerelease"]]
    made = build.main(number, commit, "out")
    for old in releases:  # Only drafts this program made, and only once the new one is built
        if old["draft"] and old["tag_name"].startswith("v1.") and old["author"]["login"] == "github-actions[bot]":
            api(f"releases/{old['id']}", "-X", "DELETE")
    before = published[0] if published else ""
    if before:
        subprocess.run(["git", "fetch", "--quiet", "origin", "tag", before], cwd=build.ROOT, check=True)
    Path("out/notes.md").write_text(notes(before, commit), encoding="utf-8")
    subprocess.run(["gh", "release", "create", f"v{label(number)}", "--repo", REPO, "--draft", "--target", commit,
                    "--title", f"Oracle {label(number)}", "--notes-file", "out/notes.md", *map(str, made)], check=True)


if __name__ == "__main__":
    main(sys.argv[1])
