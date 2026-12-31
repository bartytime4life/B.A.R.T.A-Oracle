"""Rehearse Oracle's Monday with real data. Reports dates and counts, never prices. Never asks the AI.

Use: /usr/bin/python3 -I -B scripts/rehearse_week.py <Oracle folder> [evidence] [live N]
  evidence  EODHD history, Treasury yields, Fed announcements (9 EODHD requests; once a day at most)
  live N    N live Alpaca reads, 30 seconds apart (market hours only)
The account it makes is a throwaway in a temporary folder with a made-up amount. Oracle's own files are not opened.
"""
import sys
sys.dont_write_bytecode = True
root = sys.argv[1]
sys.path.insert(0, root)

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import tempfile
import time

from connections import helper_env
import analyst, eodhd, stock_evidence, stock_feed, stock_job
import stock_prices as market
from news import NewsDesk
from stock_paper import StockPaper
from stock_public import Public

want, bad = sys.argv[2:], []


def refuse(*_):
    raise RuntimeError("The rehearsal never asks the AI.")


analyst.ask = refuse


def step(name, work):
    while stock_job.quiet(int(time.time())):
        time.sleep(15)
    began = time.monotonic()
    try:
        words = work()
        print(f"OK    {name}: {words} ({time.monotonic() - began:.1f}s)", flush=True)
        return True
    except ValueError as problem:  # Oracle's own fixed messages
        print(f"FAIL  {name}: {problem}", flush=True)
    except Exception as problem:   # Never the details: they could hold a reply
        print(f"FAIL  {name}: {type(problem).__name__}", flush=True)
    bad.append(name)
    return False


now = lambda: int(time.time())
print("Began", datetime.now(timezone.utc).isoformat(timespec="seconds"), "| market open:", market.is_open(now()),
      "| latest session:", market.latest(now()), "| next weekly day:", market.next_weekly(now()))
prices, study = stock_feed.Alpaca(helper_env), stock_feed.Eodhd(helper_env)
year_ago = market.latest(now()) - timedelta(days=360)
seen = {}

with tempfile.TemporaryDirectory(prefix="oracle-rehearsal-") as home:
    public = Public(NewsDesk(Path(home)).announced)
    desk = StockPaper(home, prices, public=public, ask=refuse, study=study)

    def events():
        found = prices.look(year_ago, now())
        seen["alpaca"] = {(a["fund"], a["kind"], a["day"]) for a in found["actions"]}
        ages = [now() - q["time"] for q in found["quotes"].values()]
        return f"{len(found['quotes'])} funds priced, oldest {max(ages)}s, events since {year_ago}: {dict(Counter((f, k) for f, k, _ in seen['alpaca']))}"

    def setup():
        desk.dispatch("managedSetup", {"setup": {"dollars": 10_000, "years": 10, "maxLossPct": 30, "reservePct": 10,
                                                "goal": "balance", "funds": ["us", "world", "bonds"]}, "restart": False})
        desk.dispatch("managedCheck", {})
        return "a throwaway account was set up and checked"

    def plan():
        made = desk.dispatch("managedPlan", {})["plan"]
        lines = [(r["fund"], r["plain"], r["target"]) for r in made["lines"]]
        said = f"mix (fund, plain %, target %) {lines}, {len(made['orders'])} orders"
        if market.is_open(now()) and made["orders"]:
            shown = desk.dispatch("managedPlanOrders", {"plan": made["id"]})
            said += f", {len(shown['waiting'])} waiting in the throwaway account"
        return said

    if step("Alpaca prices and a year of events", events) and step("Setup and price check", setup):
        step("Plain plan", plan)

    if "live" in want:
        tries, results = int(want[want.index("live") + 1]), Counter()
        for n in range(tries):
            if not market.is_open(now()):
                print("STOP  live reads: the market is closed")
                break
            time.sleep(30 if n else 0)
            try:
                found = prices.look(None, now())
                age = max(now() - q["time"] for q in found["quotes"].values())
                results["ok, oldest under 15s" if age < 15 else "ok, oldest 15s or more"] += 1
            except ValueError as problem:
                results[str(problem)] += 1
        print("LIVE ", dict(results), flush=True)
        worked = sum(n for words, n in results.items() if words.startswith("ok"))
        if worked < tries:
            bad.append(f"{tries - worked} of {tries} live reads")

    if "evidence" in want:
        def official():
            rates, news = public.load(now())
            recent = sorted(n["published"][:10] for n in news)
            own = sum(stock_evidence.announcement(n["title"]) != stock_evidence.OTHER for n in news)
            return (f"{len(rates)} yield days {rates[0]['date']} to {rates[-1]['date']}; {len(news)} Fed announcements "
                    f"{recent[0] if recent else '-'} to {recent[-1] if recent else '-'}, {own} recognized")
        ready = step("Treasury yields and Fed announcements", official)
        for fund in ("us", "world", "bonds"):
            def history(fund=fund):
                study.load(fund, now())
                closes = study.closes(fund, now())
                acts = study.actions(fund, date.min, date.max)
                paid = {(fund, a["kind"], a["day"]) for a in acts if a["day"] > str(year_ago)}
                said = (f"{len(closes)} closes {closes[0][0]} to {closes[-1][0]} (expected last {eodhd.finished(now())}), "
                        f"events {dict(Counter(a['kind'] for a in acts))}")
                if "alpaca" in seen:
                    other = {a for a in seen["alpaca"] if a[0] == fund}
                    said += f"; days only at EODHD {sorted(a[2] for a in paid - other)}, only at Alpaca {sorted(a[2] for a in other - paid)}"
                return said
            if step(f"EODHD history, {fund}", history) and ready:
                def evidence(fund=fund):
                    rates, news = public.load(now())
                    items, usual = stock_evidence.gather(study, fund, now(), rates, news, analyst.HORIZON)
                    kinds = Counter(e["kind"] for e in items)
                    if len(kinds) < analyst.SOURCES:
                        raise ValueError("too few kinds of evidence")
                    size = len(analyst.prompt(fund, items, usual))
                    return f"{dict(kinds)}, dates {items[0]['date']} to {items[-1]['date']}, usual rate {usual}, {size} characters"
                step(f"Evidence, {fund}", evidence)
    desk.close()

try:
    print("OK    AI model installed, fingerprint", analyst.version(wait=10)[:12], "(not asked)")
except ValueError as problem:
    bad.append("model"); print("FAIL  AI model:", problem)
print("Result:", "every step worked" if not bad else f"{len(bad)} failed: {', '.join(bad)}")
