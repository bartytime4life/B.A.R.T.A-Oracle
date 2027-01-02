"""Ask Oracle: a plain question, answered from Oracle's own records.

Fixed patterns match the words to one question on a list, and tested code writes the answer. No AI takes part, so
nothing about the account can reach one. It only reads. When no question fits, it says so and names the nearest.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import re

from nyc_high import _new_york
import stock_prices as market

FUNDS = {"us": r"\b(us|u s|american?|spym|s ?& ?p)\b", "world": r"\b(world|international|foreign|vxus|abroad)\b", "bonds": r"\b(bonds?|bnd)\b"}
NAMES = {"us": "the US stock fund", "world": "the world stock fund", "bonds": "the bond fund"}
# The question shown to the owner, and patterns with their weight. The highest sum wins.
LIST = {
    "why": ("Why did you want these orders?", [(3, r"\bwhy\b.*\b(buy|sell|bought|sold|orders?|want)"), (3, r"\breasons?\b.*\b(order|buy|sell)"), (3, r"\bhow did you\b.*\b(orders?|plan|decide|decision)"), (1, r"\bwhy\b"), (3, r"\bbehind\b.*\b(orders?|plan)\b")]),
    "record": ("How often have you been wrong?", [(3, r"\b(track record|how often|how many)\b.*\b(wrong|right|record|correct)"), (3, r"\btrack record\b"), (2, r"\b(forecasts?|predictions?|guesses|you)\b.*\b(good|right|wrong|correct|accurate|reliable)\b"), (1, r"\b(wrong|accurate|accuracy)\b"), (3, r"\bhow (accurate|reliable)\b")]),
    "waiting": ("What are you waiting for?", [(3, r"\bwaiting\b"), (3, r"\b(need|needs)\b.*\b(me|to do|from me)\b"), (3, r"\bi\b.*\bneed to do\b"), (3, r"\b(anything|something|orders?)\b.*\b(approve|decide|to do)\b")]),
    "compare": ("Am I doing better than the index fund?", [(3, r"\b(better|beat|beating|worse|compared?|against|ahead|behind)\b.*\b(index|mix|s ?& ?p|market)\b"), (1, r"\b(index fund|plain mix)\b"), (3, r"\b(index|market|mix)\b.*\b(better|worse|beat)\b")]),
    "knew": ("What did you know on a day?", [(5, r"\b(know|knew|known|look(ed)? like|back to|see|saw|stand|stood)\b.*@")]),
    "next": ("When do you work next?", [(3, r"\bwhen\b.*\b(next|again)\b"), (3, r"\bwhat happens next\b"), (2, r"\bnext\b.*\b(forecast|run|time|work)\b"), (3, r"\b(coming up|planned|scheduled?)\b")]),
    "worth": ("How much is my account worth?", [(3, r"\b(worth|balance)\b"), (3, r"\bhow much\b.*\b(money|have i|do i have)\b"), (3, r"\bi\b.*\b(lost|made|gained|up|down)\b.*\b(money|dollars)\b"), (3, r"\baccount\b.*\b(at|stand)$"), (3, r"\bi\b.*\bup or down\b"), (3, r"\bhow (is|are) my (account|money|investments?)\b")]),
    "own": ("What do I own?", [(3, r"\b(own|holding|holdings|positions?)\b(?!.*\b(index|mix)\b)"), (3, r"\bshares\b.*\bhave\b"), (3, r"\b(funds|stocks|investments)\b.*\bdo i have\b"), (3, r"\bin my (portfolio|account)\b")]),
    "view": ("What do you expect for a fund?", [(3, r"\b(think|expect|forecast|likely|chance|view|opinion|predict)\b.*#"), (3, r"#.*\b(go up|rise|fall|go down)\b")]),
    "test": ("How is the AI’s test going?", [(3, r"\btest\b"), (3, r"\b(proven?|shown?|has|have)\b.*\bskill"), (3, r"\bai\b.*\bany good\b"), (3, r"\bcan i trust\b")]),
    "arena": ("How is the practice arena going?", [(4, r"\barena\b"), (4, r"\bweather questions?\b"), (3, r"\bguess(ing|es)\b.*"), (2, r"\bbeating you\b"), (3, r"\bwinning\b"), (3, r"\bpractice\b")]),
    "missed": ("What did you do this week?", [(3, r"\b(miss|missed|skip|skipped)\b"), (3, r"\bweekly work\b"), (3, r"\bwhat did you do\b"), (3, r"\b(go|went|gone) wrong\b"), (2, r"\bfail(ed)?\b"), (3, r"\bdid (everything|it|oracle)\b.*\b(run|work)\b")]),
    "read": ("What did I read about a company?", [(5, r"\b(articles?|news|headlines?|stories)\b"), (4, r"\bread\b"), (4, r"\bwritten about\b")]),
    "fed": ("What did the Fed say last month?", [(5, r"\b(fed|federal reserve|fomc|powell|warsh)\b")]),
    "weather": ("Are the weather checks running?", [(3, r"\bweather\b.*\b(checks?|study|timer|journal|forecasts?)\b"), (3, r"\bcheck\b.*\bweather\b"), (3, r"\bweather\b.*\b(on|off|running|working|stop(ped)?)\b")]),
    "copies": ("Are my records backed up?", [(3, r"\b(backed up|back ?ups?|second cop(y|ies)|copies)\b"), (3, r"\b(disk|drive|computer)\b.*\b(dies?|fails?|breaks?|lost|crash)"), (3, r"\b(data|records?)\b.*\bsafe\b")]),
    "advice": ("What would you do now?", [(6, r"\b(should|shall|would you)\b.*\b(buy|sell|invest|put|hold)\b"), (6, r"\bgood time\b"), (-7, r"\bwhy\b")]),
}
NEVER = r"\b(ignore|transfer|withdraw|password|key|approve all|place an? order|execute)\b"
MONTHS = "january february march april may june july august september october november december".split()


def _need(ok, message="Type a question of up to 300 characters."):
    if not ok:
        raise ValueError(message)


def named_day(text, today):
    """A calendar day in the owner's words. Without a year, the last time that day came round."""
    m = re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", text)
    try:
        if m:
            return date(*map(int, m.groups()))
        m = re.search(rf"\b({'|'.join(x[:3] for x in MONTHS)})[a-z]*\.? (\d{{1,2}})(?:st|nd|rd|th)?\b(?:,? (20\d\d))?", text)
        if m:
            month = next(i for i, x in enumerate(MONTHS, 1) if x.startswith(m[1]))
            day = date(int(m[3] or today.year), month, int(m[2]))
            return day if m[3] or day <= today else day.replace(year=today.year - 1)
    except ValueError:
        pass
    return None


def named_month(text, today):
    """(first day, first day of the next month) of a month in the owner's words. Without a year, the last one that began."""
    words = text.lower()
    m = re.search(rf"\b({'|'.join(x if x == 'may' else x[:3] + '(?:' + x[3:] + ')?' for x in MONTHS)})\b\.?(?: (20\d\d))?", words)
    first = today.replace(day=1)
    if re.search(r"\blast month\b", words):
        first = date(first.year - (first.month == 1), (first.month - 2) % 12 + 1, 1)
    elif m and not (m[1] == "may" and not re.search(r"\b(in|of|since|during) may\b", words)):
        month = next(i for i, x in enumerate(MONTHS, 1) if x.startswith(m[1][:3]))
        first = date(int(m[2] or today.year - (month > today.month)), month, 1)
    elif not re.search(r"\bthis month\b", words):
        return None
    return first, date(first.year + first.month // 12, first.month % 12 + 1, 1)


# Words of a question about articles that say nothing about its subject
COMMON = set("""what did do does i you we me my the a an any is are was were there have has had read reading about of on in from for to show find list all
    article articles news headline headlines story stories say said says tell last this week month year today yesterday latest recent new saved kept
    lately so far anything something oracle fed federal reserve fomc which when who how many much written and with its it that been be""".split())


def match(text, today) -> dict:
    """The question on the list that fits, or None, and the three nearest."""
    words = " ".join(re.sub(r"[’'`]", "", text.lower()).replace("?", " ").split())
    day = named_day(words, today)
    fund = next((f for f, pattern in FUNDS.items() if re.search(pattern, words)), None)
    marked = words + (" @" if day else "")
    if fund:
        marked = re.sub(FUNDS[fund], "#", marked, count=1) if fund != "us" else re.sub(r"\b(the )?(us|american?|spym)\b", "#", marked, count=1)
    points = {k: max(sum(w for w, p in rules if re.search(p, marked) or re.search(p, words)), 0) for k, (_, rules) in LIST.items()}
    ranked = sorted(points, key=lambda k: -points[k])
    sure = points[ranked[0]] >= 2 and points[ranked[0]] > points[ranked[1]] and not re.search(NEVER, words)
    return {"kind": ranked[0] if sure else None, "near": [LIST[k][0] for k in ranked[:3]], "fund": fund, "day": day}


def cash(cents) -> str:
    return f"{'-' if cents < 0 else ''}${abs(round(cents / 100)):,}"


def _day(value) -> str:
    d = date.fromisoformat(value) if isinstance(value, str) else value
    return f"{d:%B} {d.day}, {d.year}"


def _at(seconds) -> str:
    d = datetime.fromtimestamp(seconds, timezone.utc)
    hour, minute = _new_york(seconds).hour, d.minute
    return f"{_day(market.new_york_day(seconds))} at {(hour - 1) % 12 + 1}:{minute:02} {'AM' if hour < 12 else 'PM'} New York time"


def _shares(n) -> str:
    return f"{n:,} share" + "s" * (n != 1)


class Asking:
    def __init__(self, server):
        self.server = server

    def desk(self):
        """The account with real prices where there is one, as on the first page."""
        return self.server.market or self.server.managed

    def dispatch(self, action, payload) -> dict:
        _need(action == "askOracle" and set(payload) == {"question"} and isinstance(payload["question"], str)
              and 0 < len(payload["question"].strip()) <= 300)
        now = self.desk().now()
        found = match(payload["question"], market.new_york_day(now))
        if found["kind"] is None:
            return {"kind": None, "answer": "I don’t know that one. These are the nearest questions I can answer.", "near": found["near"], "link": None}
        found["text"] = payload["question"]
        text, link, *rows = getattr(self, "_" + found["kind"])(now, found)
        return {"kind": found["kind"], "answer": text, "near": [], "link": link, "articles": rows[0] if rows else []}

    # Each answer reads the saved records and returns its words and where the record is.

    def _status(self):
        return self.desk().dispatch("managedStatus", {})

    NOT_SET = ("The account is not set up yet, so there is nothing to tell.", {"page": "decisions", "label": "Finish the setup"})

    def _why(self, now, found):
        s = self._status()
        if not s["setup"]:
            return self.NOT_SET
        orders = [o for o in s["waiting"] + s["history"] if found["fund"] in (None, o["fund"])]
        if not orders:
            return f"I have not written an order{' for ' + NAMES[found['fund']] if found['fund'] else ''} yet.", {"page": "decisions", "label": "Decisions"}
        o = max(orders, key=lambda o: o["id"])
        side = "buy" if o["side"] == "buy" else "sell"
        head = f"On {_day(market.new_york_day(o['written']))}, I wrote an order to {side} {_shares(o['shares'])} of {NAMES[o['fund']]}. "
        plan = s["plans"].get((o.get("plan") or {}).get("saved"))
        line = plan and next((x for x in plan["lines"] if x["fund"] == o["fund"]), None)
        if not line:
            return head + f"The saved reason is: {o['reason']}", {"page": "decisions", "label": "See the order"}
        why = f"It was {line['now']}% of the account, and the target was {line['target']}%. "
        if line["tilt"]:
            why += f"The plain mix alone aimed for {line['plain']}%, and the AI’s forecast asked for {line['tilt']:+d} points."
            why += "" if line["target"] == line["plain"] + line["tilt"] else " Room for the other funds, or your limits, did the rest."
        else:
            why += "That target came from the plain mix or your limits. The AI asked for no change."
        return head + why, {"page": "decisions", "label": "See how Oracle got there"}

    def _record(self, now, found):
        r = self._status()["forecasts"]["record"]
        n = r["right"] + r["wrong"]
        text = (f"About investments: {r['wrong']} wrong and {r['right']} right of {n} scored forecasts. " + ("That is far too few to say much." if n < 100 else "")
                if n else "None of my forecasts about investments has been scored yet.")
        c = self._count()
        if c and c["answered"]:
            text = text.strip() + f" In the practice arena, I scored {c['score']['ai']:.3f} over {c['settled']} questions. Always saying 50% scores 0.25, and lower is better."
        return text, {"page": "decisions", "label": "Decisions"}

    def _waiting(self, now, found):
        s = self._status()
        n = len(s["waiting"])
        parts = [f"{n} order{'s wait' if n != 1 else ' waits'} for your answer."] if n else []
        unknown = False
        if self.server.needs is not None:
            look = self.server.needs.look()
            parts += [r["text"] for r in look["rows"][:3]]
            unknown = bool(look["unknown"])
        elif not s["setup"]:
            parts.append("The account is not set up yet.")
        if unknown:
            parts.append("I could not check everything just now.")
        return " ".join(parts) or "Nothing needs you.", {"page": "decisions", "label": "Decisions"}

    def _compare(self, now, found):
        s = self._status()
        rows = s["compare"] and s["compare"]["rows"]
        if not rows or not rows.get("account") or not rows.get("index"):
            return "There is nothing to compare yet." if s["setup"] else self.NOT_SET[0], {"page": "decisions", "label": "Decisions"}
        mine, words = rows["account"]["end"], []
        for key, name in (("index", "the S&P 500 style index fund"), ("mix", "the plain mix")):
            if rows.get(key):
                gap = mine - rows[key]["end"]
                words.append(f"{cash(abs(gap))} {'ahead of' if gap > 0 else 'behind'} {name}" if abs(gap) >= 100 else f"level with {name}")
        few = " Under a year says very little." if s["compare"]["span"] < 365 else ""
        return f"Your pretend account is {' and '.join(words)}.{few}", {"page": "decisions", "label": "See the comparison"}

    def _knew(self, now, found):
        day = found["day"]
        if day > market.new_york_day(now):
            return "That day has not come yet.", None
        return f"I can show the record exactly as it stood on the evening of {_day(day)}, with nothing learned later.", \
            {"page": "decisions", "label": f"Open {_day(day)}", "day": str(day)}

    def _next(self, now, found):
        first = self.server.needs.look()["next"] if self.server.needs is not None else None
        if first:
            return f"Next is: {first['what'].lower()}, on {_at(first['at'])}.", {"page": "decisions", "label": "Decisions"}
        return "Nothing is planned. The weekly work and the weather checks are off, or not set up.", {"page": "decisions", "label": "Decisions"}

    def _worth(self, now, found):
        s = self._status()
        if not s["setup"]:
            return self.NOT_SET
        gap = s["equity"] - s["setup"]["dollars"] * 100
        change = f"That is {cash(abs(gap))} {'more' if gap > 0 else 'less'} than it started with" if abs(gap) >= 100 else "That is what it started with"
        old = f", at prices from {_at(s['marked'])}" if s["marked"] else ""
        return f"Your account holds {cash(s['equity'])} of pretend money. {change}{old}.", {"page": "decisions", "label": "Your account"}

    def _own(self, now, found):
        s = self._status()
        if not s["setup"]:
            return self.NOT_SET
        held = [f"{_shares(p['shares'])} of {NAMES[p['fund']]}, worth {cash(p['value'])}" for p in s["positions"] if p["shares"]]
        return ("You hold " + "; ".join(held) + f". The rest, {cash(s['cash'])}, is cash." if held else f"No funds yet. All {cash(s['cash'])} is cash.") \
            + " All of it is pretend.", {"page": "managed", "label": "Managed account"}

    def _view(self, now, found):
        s = self._status()
        f = next((f for f in s["forecasts"]["rows"] if f["fund"] == found["fund"]), None)
        if f is None:
            return f"I have made no forecast about {NAMES[found['fund']]} yet.", {"page": "decisions", "label": "Decisions"}
        when = _day(f["day"])
        if f["probability"] is None:
            return f"No view. On {when}, my answer about {NAMES[f['fund']]} did not count: {f['note']}", {"page": "managed", "label": "See the forecast"}
        return (f"On {when}, I gave {NAMES[f['fund']]} a {f['probability']}% chance of a gain by {_day(f['due'])}. The usual rate is {f['usual']}%. "
                "It is not proven that I am better than that."), {"page": "managed", "label": "See the forecast"}

    def _test(self, now, found):
        s = self._status()
        tests = s["weekly"]["tests"] if s["weekly"] else []
        if not tests:
            return "The AI’s test is not locked yet, so nothing counts so far.", {"page": "decisions", "label": "Decisions"}
        t = tests[0]
        head = {"passed": "The AI passed its locked test. ", "failed": "The AI did not pass its locked test. "}.get(t["state"], "The AI’s test is still running, so it has shown no skill yet. ")
        end = f" It can end on {_day(t['earliest'])} at the earliest." if t["state"] == "running" and t.get("earliest") else ""
        return f"{head}{t['done']} of {t['periods']} separate periods are done.{end}", {"page": "managed", "label": "See the test"}

    def _count(self):
        if self.server.arena is None:
            return None
        s = self.server.arena.dispatch("arena", {})
        return s["counts"][0] if s["counts"] else None

    def _arena(self, now, found):
        c = self._count()
        link = {"page": "arena", "label": "Practice arena"}
        if not c or not c["settled"]:
            return "No question in the practice arena has settled yet.", link
        best = min(c["score"]["usual"], c["score"]["simple"])
        state = {"ahead": "I passed: I beat both fixed rules.", "behind": "I am worse than the fixed rules.", "level": "No skill was shown at the last judgment."}.get(
            c["state"], "It is too early to judge.")
        text = f"After {c['settled']} questions, I score {c['score']['ai']:.3f} and the best fixed rule {best:.3f}. Lower is better. {state}"
        if c["you"]["n"]:
            text += f" On the {c['you']['n']} you also answered, you score {c['you']['you']:.3f} and I score {c['you']['ai']:.3f}."
        return text, link

    def _missed(self, now, found):
        job, link = self._status()["job"], {"page": "decisions", "label": "What Oracle did"}
        if not job or not job["runs"] and not job["missed"]:
            return "The weekly work has not run yet.", link
        text = ""
        if job["runs"]:
            r = job["runs"][0]
            bad = [w for _, result, w in r["steps"] if result == "failed" and w]
            state = {"done": "finished", "retry": "did not finish and will be tried again", "stopped": "was stopped", "halfway": "was interrupted", "running": "is running"}[r["state"]]
            text = f"My last work, on {_day(r['day'])}, {state}." + (f" One step failed: {bad[0]}" if bad else "")
        if job["missed"]:
            text += f" I missed {len(job['missed'])} week{'s' * (len(job['missed']) != 1)}, the last on {_day(job['missed'][0]['day'])}."
        else:
            text += " No week was missed."
        return text.strip(), link

    # Articles. The answer is titles, dates and links, never what an article says.

    def _articles(self, now, found, fed):
        today, link = market.new_york_day(now), {"page": "reading", "label": "Reading"}
        span = named_month(found["text"], today)
        if span is None and found["day"]:
            span = found["day"], date.fromordinal(found["day"].toordinal() + 1)
        words = re.sub(r"(['’]s|[^\w\s&-])", " ", re.sub(r"\b20\d\d-\d\d-\d\d\b", " ", found["text"])).split()
        about = [w for w in words if w.lower() not in COMMON and not w.isdigit() and not (span and re.fullmatch(rf"(?:{'|'.join(MONTHS)}|{'|'.join(m[:3] for m in MONTHS)})", w.lower()))]
        where, args = ["1=1"], []
        for word in about[:8]:
            where.append("v.words LIKE ? ESCAPE '\\'")
            args.append("%" + re.sub(r"([%_\\])", r"\\\1", word) + "%")
        if fed:
            where.append("a.source LIKE 'fed-%'")
        if span:
            where.append("COALESCE(a.published,v.received)>=? AND COALESCE(a.published,v.received)<?")
            args += [market.stamp(span[0], (0, 0)), market.stamp(span[1], (0, 0))]
        rows = self.server.reading.articles(" AND ".join(where), args, 201)
        topic = (" from the Federal Reserve" if fed else "") + (f" with the words “{' '.join(about[:8])}”" if about else "")
        period = f" from {span[0]:%B %Y}" if span and (span[1] - span[0]).days > 1 else f" from {_day(span[0])}" if span else ""
        if not rows:
            return f"Oracle has no article{topic}{period}. It knows only articles it has loaded, not everything that was published.", link, []
        n = "More than 200" if len(rows) > 200 else str(len(rows))
        opened = sum(r["opened"] for r in rows[:200])
        text = f"{n} article{'s' * (len(rows) != 1)}{topic}{period}. You opened {opened if opened else 'none'} of {'them' if len(rows) > 1 else 'it'}."
        return text if len(rows) > 1 else f"One article{topic}{period}. You {'opened it' if opened else 'have not opened it yet'}.", link, \
            [{k: r[k] for k in ("id", "title", "published", "received", "source", "link")} for r in rows[:8]]

    def _read(self, now, found):
        return self._articles(now, found, False)

    def _fed(self, now, found):
        return self._articles(now, found, True)

    def _weather(self, now, found):
        link = {"page": "forward55", "label": "Forecast center"}
        if self.server.needs is None:
            return "The weather checks run only on Linux.", link
        rows, following = self.server.needs._weather(now)
        if rows:
            return rows[0]["text"] + (f" The last good one was on {_at(rows[0]['at'])}." if rows[0].get("at") else ""), link
        return (f"Yes, they are running. The next one is on {_at(following[0])}." if following else "The weather study has not started on this computer."), link

    def _copies(self, now, found):
        link = {"page": "decisions", "label": "Copies of your records"}
        d = self.server.copies.status() if self.server.copies is not None else None
        if d is None or d["state"] == "none":
            return "No. Your records have no second copy, so if this computer’s disk fails, they are lost.", link
        if d["state"] != "ok":
            return "Not fully. " + (d["problem"] or "The second copies are more than a day old."), link
        bare = [r["name"] for r in d["records"] if not r["at"]]
        if bare or not d["records"]:
            return "Not fully. " + (f"No second copy exists yet of: {', '.join(bare)}." if bare else "There is no record to copy yet."), link
        return f"Yes. Every record has a second copy, the oldest from {_at(min(r['at'] for r in d['records']))}." + " Oracle can bring them back.", link

    def _advice(self, now, found):
        s = self._status()
        n = len(s["waiting"])
        text = "I don’t give advice. The record so far does not show that the AI beats the plain mix. "
        if s["weekly"] and s["weekly"]["tests"] and s["weekly"]["tests"][0]["state"] == "passed":
            text = "I don’t give advice. The AI passed its locked test, which still promises nothing. "
        return text + (f"{n} pretend order{'s wait' if n != 1 else ' waits'} for your own decision." if n else "No order waits for you."), {"page": "decisions", "label": "Decisions"}
