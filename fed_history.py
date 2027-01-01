"""Fed decisions from 1994 to 2015 and one frozen forecast test. docs/FED-HISTORY-PROTOCOL.md came first."""
from datetime import date, datetime
from html import unescape
import json
from pathlib import Path
import re
from statistics import fmean

import cpi_lab
import event_lab
import macro
from physical import canonical, digest, require

PROTOCOL = "ecaf9601d95fea98d1d51be1d392f6d821112b31c0457cb44dadd27697e60ac7"
PIN = "37471c1f77ff6cb018333e19dfc3dc63b80003dd93d4b31c2cb6e7bf126b0426"
SIMPLE = ("flat", "expanding", "recent", "lastMove")
METHODS = (*SIMPLE, "logistic")
MONTH = "(January|February|March|April|May|June|July|August|September|October|November|December)"
FRACTIONS = {"": 0, "1/4": 25, "1/2": 50, "3/4": 75}


def plain(raw):
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw.decode("utf-8-sig", "replace"))
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).replace("\ufffd", " ").split())


def points(text):
    """Read a printed rate such as 5-3/4, 1/4 or 2 as basis points."""
    found = re.fullmatch(r"(\d+)(?:-(\d/\d))?|(\d/\d)", text)
    require(found is not None and (found[2] or found[3] or "") in FRACTIONS, "Unreadable rate")
    return int(found[1] or 0)*100 + FRACTIONS[found[2] or found[3] or ""]


def table(raw):
    """The Board's own list of changes. The level is the top of the range."""
    changes = {}
    text = plain(raw)
    for year, body in re.findall(r"\b((?:19|20)\d\d) Date Increase Decrease Level \(%\) (.*?)(?=Back to|$)", text):
        for month, day, up, down, level in re.findall(
                MONTH + r" (\d+) (\.\.\.|\d+) (\.\.\.|[\d-]+) ([\d.]+(?:-[\d.]+)?)", body):
            when = datetime.strptime(f"{month} {day} {year}", "%B %d %Y").date().isoformat()
            require(when not in changes and (up in ("...", "0")) != (down in ("...", "0")), "Ambiguous change")
            changes[when] = (round(float(level.split("-")[-1])*100), 1 if down in ("...", "0") else -1)
    return changes


def meetings(raw, year):
    """Regular meetings by their last day, and the statements the calendar links to."""
    text = raw.decode("utf-8-sig", "replace")
    text = text[text.index('id="article"'):]
    regular = set()
    for heading in re.findall(r"<h\d[^>]*>(.*?)</h\d>", text, re.S):
        found = re.fullmatch(rf"{MONTH} (\d+)(?:-(?:{MONTH} )?(\d+))? Meeting - {year}", plain(heading.encode()))
        if found:
            last = f"{found[3] or found[1]} {found[4] or found[2]} {year}"
            regular.add(datetime.strptime(last, "%B %d %Y").date().isoformat())
    linked = re.findall(r'<a[^>]+href="[^"]*?(\d{8})[^"]*"[^>]*>\s*Statement\s*</a>', text)
    # The June 28, 2007 statement sits at an address dated June 18. Its own text is checked below.
    return regular, {"2007-06-28" if d == "20070618" else f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in linked}


def rebuild(folder):
    """Recreate the public input from saved Board pages. See docs/FED-HISTORY.md for the file names."""
    files = {}

    def read(name):
        raw = (Path(folder)/name).read_bytes()
        files[name] = digest(raw)
        return raw
    changes = {**table(read("openmarket_archive")), **table(read("openmarket"))}
    changes = {d: v for d, v in changes.items() if "1994" <= d < "2012"}
    rows, level, used = [], 300, set()
    for year in range(1994, 2012):
        regular, stated = meetings(read(f"cal{year}"), year)
        if year == 2003:
            regular.discard("2003-09-15")  # Listed apart from the September 16 decision day.
        for day in sorted(regular | stated):
            change = changes.get(day)
            words = plain(read("fed"+day.replace("-", ""))) if day in stated else ""
            named = date.fromisoformat(day).strftime("%B %d, %Y")
            require(not words or named in words or named.replace(" 0", " ") in words, "Statement date")
            require(not change or words, "Change without a statement")
            require(words or day < "1999-05", "Missing statement")
            if change:
                used.add(day)
                require((change[0] > level) == (change[1] > 0) and change[0] != level, "Direction")
                level = change[0]
            if words and day >= "1999-05":
                rate = re.search(r"federal funds rate (?:unchanged )?(?:by \d+ basis points, to|[^.]{0,60}?(?:at|to|of)) "
                                 r"(?:a range of |a target range of )?((?:0 to )?(?:\d )?[\d/-]+) percent", words)
                if rate:
                    require(points(re.sub(r"^(\d) (?=\d/)", r"\1-", rate[1].removeprefix("0 to "))) == level, "Statement and table disagree")
                else:
                    require(not change, "Change without a stated rate")
            if day in regular or change:
                rows.append([day, int(day in regular), level, change[1] if change else 0, int(bool(words))])
    require(used == set(changes), "Change missing from the calendars")
    return dict(archives=files, rows=rows)


def decisions(source):
    """Join the older rows with the 2012 to 2015 decisions the event study already holds."""
    rows = [dict(day=d, regular=bool(r), level=level, move=move, stated=bool(s)) for d, r, level, move, s in source["rows"]]
    for day, _, _, _, upper, move in event_lab.source("fed")["rows"]:
        if day < "2016":
            rows.append(dict(day=day, regular=True, level=upper, move=int(move == "raise"), stated=True))
    require(all(a["day"] < b["day"] for a, b in zip(rows, rows[1:])) and rows[-1]["day"] < "2016", "Decision order")
    return rows


def replay(rows, prices):
    """Forecast each regular decision from earlier decisions and earlier price releases only."""
    history, scored = [], []
    for before, now in zip(rows, rows[1:]):
        if not now["regular"]:
            continue
        known = [p for p in prices if p[1][:10] < now["day"]]
        require(known, "No price release")
        row = dict(day=now["day"], y=int(now["move"] > 0), last=before["move"], release=known[-1][0],
                   x=[before["move"], known[-1][3][7]/10 - 2])
        # The first decision, in February 1994, starts the history without inputs of its own.
        past = [int(r["move"] > 0) for r in rows if r["regular"] and r["day"] < now["day"]]
        if len(past) >= 60 and min(sum(past), len(past)-sum(past)) >= 20:
            def rate(outcomes):
                return event_lab.smooth(sum(outcomes), len(outcomes))
            row.update(n=len(past), flat=.5, expanding=rate(past), recent=rate(past[-16:]),
                       lastMove=rate([r["y"] for r in history if r["last"] == row["last"]]),
                       logistic=event_lab.logistic(history, row["x"]))
            scored.append(row)
        history.append(row)
    return history, scored


def judge(rows):
    def loss(row, method, metric):
        return (row[method]-row["y"])**2 if metric == "brier" else event_lab.log_loss(row[method], row["y"])
    scores = {m: {k: fmean(loss(r, m, k) for r in rows) for k in ("brier", "log")} for m in METHODS}
    passed, against = True, {}
    for metric in ("brier", "log"):
        best = min(SIMPLE, key=lambda m: scores[m][metric])
        for ref in dict.fromkeys(("expanding", best)):
            gap = cpi_lab.paired([loss(r, "logistic", metric)-loss(r, ref, metric) for r in rows])
            against.setdefault(metric, {})[ref] = gap
            passed &= gap[2] < 0 and (metric == "log" or gap[0] <= -.01)
    return dict(n=len(rows), rises=sum(r["y"] for r in rows), scores=scores, against=against, passed=passed)


def release():
    cpi_lab.checked("docs/FED-HISTORY-PROTOCOL.md", PROTOCOL)
    rows = decisions(json.loads(cpi_lab.checked("evidence/fed-history.json", PIN)))
    history, scored = replay(rows, macro.release()["cpi"])
    regular = [r for r in rows if r["regular"]]
    result = dict(verdict="ABSTAIN", tradeEligible=False, decisions=len(regular),
                  rises=sum(r["move"] > 0 for r in regular), cuts=sum(r["move"] < 0 for r in regular),
                  between=len(rows)-len(regular), silent=sum(not r["stated"] for r in regular), forecasts=len(scored))
    if len(scored) >= 30:
        result.update(result=judge(scored), rows=scored)
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", type=Path, metavar="FOLDER", help="Recreate the input from saved Board pages")
    folder = parser.parse_args().rebuild
    print(json.dumps(rebuild(folder), separators=(",", ":"), sort_keys=True) if folder else canonical(release()))
