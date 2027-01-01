"""Check old accounting exceptions against the figures companies filed later. Nothing here changes a study."""
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path

import accounting
import cpi_lab
from physical import canonical, digest, require
import trajectory

PIN = "d7124576de9a11917b964a3b55c9003c242c63aa0a554f32b0e00c5794d7d6cc"
# Checked in this order. The first that fits is used.
KINDS = {
    "restated": "A later filing gives the earlier part again, with the amount that closes the gap",
    "scale": "The filing's data is in the wrong scale. A later filing has the full amounts",
    "cumulative": "The filing marks the year-to-date amount as the quarter's",
    "rounding": "The gap is two dollars or less, or within twice what the filing's own rounding allows",
    "recast": "Later filings give new figures for all three periods, and those add up",
    "open": "Nothing filed later settles it",
}
SCHEDULE = "LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths"
LINES = ("LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "DebtCurrent", "ShortTermBorrowings",
         "NotesPayableCurrent", "LoansPayableCurrent")


def days(fact):
    return (date.fromisoformat(fact["end"])-date.fromisoformat(fact["start"])).days


def usd(data):
    """US dollar facts by tag, from one SEC company facts file."""
    return {tag: entry["units"]["USD"] for group in data["facts"].values() for tag, entry in group.items()
            if "USD" in entry["units"]}


def line(row, facts):
    """Classify one gap. The original says: to date, less this quarter, less the earlier part, is not zero."""
    first, radius = row["first"], float(row["radius"])
    need, found = row["ytd"]-row["direct"], {}
    for tag, entries in facts.items():
        timed = [f for f in entries if "start" in f]
        here = [f for f in timed if f["accn"] == row["follow"]]
        for quarter in (f for f in here if f["val"] == row["direct"] and days(f) < 100):
            for total in (f for f in here if f["val"] == row["ytd"] and days(f) > 100 and f["end"] == quarter["end"]):
                split = str(date.fromisoformat(quarter["start"])-timedelta(1))
                if not any(f["accn"] == first and f["val"] == row["earlier"] and f["end"] == split for f in timed):
                    continue

                def later(start, end, skip):
                    return [f for f in timed if (f["start"], f["end"]) == (start, end) and f["accn"] not in skip]
                before = later(total["start"], split, {first})
                both = {first, row["follow"]}
                quarters, totals = later(quarter["start"], quarter["end"], both), later(total["start"], total["end"], both)

                def note(kind, *used):
                    found.setdefault(kind, dict(tag=tag, later=[[f["accn"], f["filed"], f["val"]] for f in used]))
                for part in before:
                    if abs(part["val"]-need) <= radius and part["val"] != row["earlier"]:
                        note("restated", part)
                for whole in totals:
                    if row["ytd"] and whole["val"] in (row["ytd"]*1000, row["ytd"]*1_000_000):
                        note("scale", whole)
                    for now in quarters:
                        for part in before:
                            if abs(whole["val"]-now["val"]-part["val"]) <= radius:
                                note("recast", whole, now, part)
    if row["direct"] == row["ytd"]:
        found["cumulative"] = {}
    if abs(row["delta"]) <= max(2*radius, 2):
        found["rounding"] = {}
    kind = next((k for k in KINDS if k in found), "open")
    return dict(kind=kind, **found.get(kind, {}))


def debt(row, facts):
    """A current debt line counts as supported when the same filing's repayment schedule gives the same amount."""
    def value(tag):
        found = {f["val"] for f in facts.get(tag, []) if f["accn"] == row["acc"] and f["end"] == row["end"]}
        return found.pop() if len(found) == 1 else None
    due, lines = value(SCHEDULE), {tag: value(tag) for tag in LINES}
    if not due:
        return dict(kind="open")
    for tag, amount in lines.items():
        if amount == due:
            return dict(kind="agrees", lines=[tag], amount=due)
    pair = ("LongTermDebtAndCapitalLeaseObligationsCurrent", "ShortTermBorrowings")
    if all(lines[t] for t in pair) and sum(lines[t] for t in pair) == due:
        return dict(kind="agrees", lines=list(pair), amount=due)
    return dict(kind="open")


def questions():
    """The open cases, from the two pinned studies."""
    controls = [dict(r, first=r["a"], follow=r["b"], earlier=r["prior"]) for r in trajectory.release()["controls"]
                if r["status"] == "outside"]
    lines = [dict(r, first=r["acc"], earlier=r["original"]) for r in trajectory.release()["issues"]]
    return dict(lines=lines, controls=controls, debt=[r for r in accounting.release()["debt"] if r["status"] == "Pending"])


def rebuild(folder):
    files, result = {}, {}
    for group, rows in questions().items():
        result[group] = []
        for row in rows:
            raw = (Path(folder)/f"{row['cik']}.json").read_bytes()
            files[str(row["cik"])] = digest(raw)
            result[group].append((debt if group == "debt" else line)(row, usd(json.loads(raw))))
    return dict(files=files, **result)


def release():
    saved, asked = json.loads(cpi_lab.checked("evidence/exceptions.json", PIN)), questions()
    groups = {}
    for group, rows in asked.items():
        require(len(rows) == len(saved[group]), "Population")
        groups[group] = [dict(cik=r["cik"], name=r.get("name"), item=r.get("key") or r.get("fp") or r["end"],
                              gap=r.get("delta"), **s) for r, s in zip(rows, saved[group])]
    return dict(counts={g: dict(Counter(r["kind"] for r in rows)) for g, rows in groups.items()}, **groups)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", type=Path, metavar="FOLDER", help="Recreate the record from saved SEC company facts")
    folder = parser.parse_args().rebuild
    print(json.dumps(rebuild(folder), separators=(",", ":"), sort_keys=True) if folder else canonical(release()))
