"""What fixed rules can take from an article: companies, topics, dates and numbers. No AI takes part.

Each finding keeps the words it came from, so the owner can see why it is there. A name that could mean two
companies stays unmatched, and nothing here says whether an article is good or bad news.
"""
from __future__ import annotations

from datetime import date
import re

MONTHS = "January February March April May June July August September October November December".split()
TOPICS = {
    "Interest rates": r"interest rates?|federal funds|discount rate|monetary policy|FOMC|rate (?:cut|hike|increase|decision)s?|Treasury yields?",
    "Inflation": r"inflation|consumer price|price (?:stability|pressures)|cost of living|deflation",
    "Jobs": r"unemployment|labor market|payrolls?|jobless|employment|wages?|layoffs?|hiring",
    "Economy": r"GDP|gross domestic product|economic (?:growth|activity|outlook)|recession|consumer spending|productivity",
    "Banks": r"banks?|banking|bank holding|deposit insurance|capital requirements?|stress tests?|supervision",
    "Energy": r"crude oil|natural gas|gasoline|electricity|petroleum|coal|solar|wind power|renewables?|refiner(?:y|ies)|pipelines?|diesel",
    "Trade": r"tariffs?|exports?|imports?|supply chains?|trade polic(?:y|ies)",
    "Housing": r"housing|mortgages?|home (?:prices|sales|construction)|rents?",
    "Payments and digital money": r"stablecoins?|payments? systems?|crypto(?:currenc(?:y|ies)|assets?)?|digital assets?|FedNow",
    "Company results": r"earnings per share|quarterly results|net (?:income|sales|revenues?)|operating (?:income|margin)|fiscal (?:year|quarter)|guidance|dividends?",
}
TOPICS = {name: re.compile(rf"\b(?:{words})\b", re.I) for name, words in TOPICS.items()}
# The words that end a legal name. The name before them is what people write.
ENDS = {"inc", "incorporated", "corp", "corporation", "co", "company", "companies", "ltd", "limited", "plc", "llc", "lp", "nv", "sa", "ag", "se", "trust", "the", "de", "new"}
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’.&-]*|&")
TICKER = re.compile(r"\b(?:NYSE(?: American| Arca)?|N(?:asdaq|ASDAQ)(?:GS|GM|CM)?)\s*:\s*([A-Z][A-Z0-9]{0,5}(?:[.-][A-Z]{1,2})?)\b")
NUMBER = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:trillion|billion|million|thousand))?|\b\d[\d,]*(?:\.\d+)?(?:-\d+/\d+)?\s?(?:percent(?:age points?)?|%|basis points|trillion|billion|million|b/d|Bcf/d|MMBtu|gigawatts?|GW)(?!\w)", re.I)
DAY = re.compile(rf"\b({'|'.join(MONTHS)}) (\d{{1,2}}), (20\d\d)\b")
MOST = 12


def _bare(word) -> str:
    return re.sub(r"[^a-z0-9&]", "", re.sub(r"['’]s$", "", word.lower()))


def core(name) -> tuple:
    """"Walmart Inc." gives ("walmart",). SEC names can end in a state, such as /DE/."""
    parts = [w for w in map(_bare, WORD.findall(re.sub(r"/[^/]*/?\s*$", "", name))) if w]
    while len(parts) > 1 and parts[-1] in ENDS | {"&"}:
        parts.pop()
    return tuple(parts[1:] if len(parts) > 1 and parts[0] == "the" else parts)


class Companies:
    """The SEC's list, ready for looking up names. `rows` holds (ticker, number, name)."""

    def __init__(self, rows):
        self.names, self.tickers, self.titles = {}, {}, {}
        for ticker, cik, name in rows:
            self.names.setdefault(core(name), set()).add(cik)
            self.tickers.setdefault(ticker.upper().replace(".", "-"), set()).add(cik)
            self.titles.setdefault(cik, name)
        self.longest = min(8, max(map(len, self.names), default=0))

    def _hit(self, found, ciks, words):
        if len(ciks) == 1:
            cik = next(iter(ciks))
            found.setdefault(cik, {"cik": cik, "name": self.titles[cik], "words": words})

    def find(self, lines) -> list:
        found = {}
        for line in lines:
            for m in TICKER.finditer(line):
                self._hit(found, self.tickers.get(m[1].upper().replace(".", "-"), ()), m[0])
            parts = [(m[0], m.end(), m.start()) for m in WORD.finditer(line)]
            i = 0
            while i < len(parts):
                step = 1
                if re.match(r"[A-Z0-9]", parts[i][0]):
                    for n in range(min(self.longest, len(parts) - i), 0, -1):
                        taken = parts[i:i + n]
                        ciks = self.names.get(tuple(_bare(w) for w, _, _ in taken))
                        if not ciks or not all(re.match(r"[A-Z0-9&]|(?:of|and|the|for)$", w) for w, _, _ in taken):
                            continue
                        following = parts[i + n] if i + n < len(parts) else ("", 0, 0)
                        legal = _bare(following[0]) in ENDS - {"the", "new", "de"} and following[0][:1].isupper()
                        # One word, such as "Target" or "Gap", is often just a word. It counts only as a full legal name.
                        if n > 1 or legal:
                            self._hit(found, ciks, line[taken[0][2]:following[1] if legal else taken[-1][1]].rstrip("."))
                            step = n
                            break
                i += step
        return list(found.values())[:MOST]


def sentences(text) -> list:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[\"“A-Z$])", text) if s.strip()]


def facts(title, blocks, companies: Companies | None) -> dict:
    """`blocks` as in reading_sources. Headings are left out of the company search, because every word there has a capital."""
    from reading_sources import words
    lines = [words(b) for b in blocks if b[0] in ("p", "li", "quote")]
    whole = "\n".join(lines)
    topics = [name for name, pattern in TOPICS.items() if pattern.search(title) or len(pattern.findall(whole)) >= 3]
    days, numbers = {}, []
    for line in lines:
        for sentence in sentences(line):
            for m in DAY.finditer(sentence):
                try:
                    days.setdefault(str(date(int(m[3]), MONTHS.index(m[1]) + 1, int(m[2]))), sentence[:400])
                except ValueError:
                    pass  # Not a real day
            figure = NUMBER.search(sentence)
            if figure and len(numbers) < MOST and len(sentence) <= 400:
                numbers.append([figure[0], sentence])
    return {"companies": companies.find(lines) if companies else [], "listed": companies is not None, "topics": topics,
            "days": sorted(days.items())[:MOST], "numbers": numbers}
