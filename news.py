"""Current SEC filings, Federal Reserve announcements and TechCrunch headlines, on request only.

For reading, never evidence. Nothing here reaches a study, model, forecast or the
ledger. Results stay in memory. The watchlist is a private file in the ledger folder.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from html import unescape
import json
import os
from pathlib import Path
import re
import secrets
from statistics import median
import threading
import time
from urllib import error, request
from xml.etree import ElementTree

import expansion
import filings
from key_store import Failure
import sec_contact

FILE = "news.json"
TICKERS = "https://www.sec.gov/files/company_tickers.json"
FED = "https://www.federalreserve.gov/feeds/press_monetary.xml"
FED_LINK = "https://www.federalreserve.gov/"
# TechCrunch lets applications show its feed unmodified, with credit and a link. See docs/SOURCES.md.
PRESS = "https://techcrunch.com/feed/"
PRESS_LINK = "https://techcrunch.com/"
MAX_COMPANIES, MAX_MANAGERS = 25, 5
MAX_ROWS = 40             # Filings shown per company
MAX_TRADES = 200          # Rows read from each table of an insider report
MAX_DETAILS = 6           # Insider reports read per refresh, newest first
MAX_REPORTS = 4           # 13F filings read per quarter, original plus amendments
MAX_HOLDINGS = 60
MOST_FOUND = 8            # Companies offered for a name
MAX_RELEASES, RELEASE_DAYS = 3, 30  # Company news read per company at once, and how old it may be
PAPER_BYTES = 6 * 1024 * 1024
FORM4_BYTES, FEED_BYTES = 2 * 1024 * 1024, 1024 * 1024
REPORT_BYTES = 24 * 1024 * 1024
PACE = 0.2                # Seconds between SEC requests, half the published limit
PAUSE = 600               # Wait after the SEC refuses a request
REPEAT = 60               # Do not refetch the same item sooner than this
TICKER = re.compile(r"[A-Z][A-Z0-9]{0,5}(?:[.-][A-Z]{1,2})?")
INSIDER = {"3", "4", "5"}
FORMS = filings.FORMS | {form + end for end in ("", "/A") for form in (
    *INSIDER, "6-K", "20-F", "NT 10-K", "NT 10-Q", "S-1", "S-3", "S-4", "25", "25-NSE")} | {"S-3ASR", "424B5", "425"}
HOLDINGS = {"13F-HR", "13F-HR/A"}
DOLLARS_FROM = "2023-01-03"  # Earlier 13F values were filed in thousands
QUARTER_ENDS = ("03-31", "06-30", "09-30", "12-31")

ITEMS = {
    "1.01": "Major agreement signed", "1.02": "Major agreement ended", "1.03": "Bankruptcy or receivership",
    "1.04": "Mine safety", "1.05": "Cybersecurity incident", "2.01": "Acquisition or sale completed",
    "2.02": "Earnings results", "2.03": "New debt or obligation", "2.04": "Debt due early or increased",
    "2.05": "Restructuring costs", "2.06": "Asset write-down", "3.01": "Delisting or listing-rule notice",
    "3.02": "Unregistered share sale", "3.03": "Shareholder rights changed", "4.01": "Auditor changed",
    "4.02": "Past financials no longer reliable", "5.01": "Change of control", "5.02": "Leadership change",
    "5.03": "Bylaws or fiscal year changed", "5.04": "Employee plan trading paused",
    "5.05": "Ethics code changed or waived", "5.06": "Shell company status changed",
    "5.07": "Shareholder vote", "5.08": "Shareholder nominations", "7.01": "Public disclosure (Regulation FD)",
    "8.01": "Other event", "9.01": "Financial statements and exhibits",
}
CODES = {
    "P": "Open-market or private purchase", "S": "Open-market or private sale", "A": "Grant or award",
    "D": "Returned to the company", "F": "Withheld for tax or exercise cost", "M": "Option or award exercised",
    "C": "Converted", "X": "Option exercised", "O": "Out-of-the-money option exercised",
    "E": "Short option expired", "H": "Option expired or cancelled", "G": "Gift", "I": "Discretionary plan trade",
    "J": "Other, see the filing", "K": "Equity swap", "L": "Small acquisition", "U": "Tendered in a takeover",
    "W": "Inheritance", "Z": "Voting trust",
}


class Unavailable(Exception):
    """Only fixed, operator-safe messages cross the loopback API."""


TOO_LONG = "This report is too long to show here. Open the filing."
BAD_DATA = "The reply was not in the expected format, so nothing from it is shown."
BUSY = "Another refresh is still running. Try again in a moment."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _check(condition, message=BAD_DATA):
    if not condition:
        raise Unavailable(message)


def _xml(raw: bytes, limit: int):
    """Parse one small document. Entities and external definitions are never allowed."""
    _check(0 < len(raw) <= limit)
    try:
        text = raw.decode("utf-8-sig").strip()
        _check(not re.search(r"<!(?:DOCTYPE|ENTITY)", text, re.I))
        root = ElementTree.fromstring(text)
    except (ValueError, ElementTree.ParseError, RecursionError):
        raise Unavailable(BAD_DATA) from None
    for node in root.iter():
        node.tag = node.tag.rpartition("}")[2]
    return root


def _text(node, path: str, limit: int = 200) -> str:
    """Ownership forms wrap most fields in a value element. Accept either shape."""
    if node is None:
        return ""
    found = node.find(path + "/value")
    if found is None:
        found = node.find(path)
    return "" if found is None else " ".join("".join(found.itertext()).split())[:limit]


def _flag(node, path: str):
    value = _text(node, path).lower()
    return {"1": True, "true": True, "0": False, "false": False}.get(value)


def _amount(value: str):
    """Keep an amount as exact text. A missing amount stays missing, never zero."""
    if not value:
        return None
    _check(re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,10})?|\.[0-9]{1,10}", value))
    return format(Decimal(value), "f")


def _day(value: str):
    value = value[:10]
    if not value:
        return None
    try:
        return filings.calendar_day(value).isoformat()
    except ValueError:
        raise Unavailable(BAD_DATA) from None


def ownership(raw: bytes, cik: str) -> dict:
    """Read one Form 3, 4 or 5. Purchases, sales and everything else stay separate."""
    root = _xml(raw, FORM4_BYTES)
    _check(root.tag == "ownershipDocument" and _text(root, "documentType").split("/")[0] in INSIDER)
    issuer = _text(root, "issuer/issuerCik")
    _check(re.fullmatch(r"[0-9]{1,10}", issuer))
    people = root.findall("reportingOwner")
    _check(len(people) <= 20, TOO_LONG)
    owners = []
    for owner in people:
        link = owner.find("reportingOwnerRelationship")
        roles = [label for name, label in (("isDirector", "Director"), ("isOfficer", "Officer"),
                                           ("isTenPercentOwner", "10% owner"), ("isOther", "Other"))
                 if _flag(link, name)]
        owner_title = _text(link, "officerTitle", 80)
        if owner_title and "Officer" in roles:
            roles[roles.index("Officer")] = owner_title
        owners.append({"name": _text(owner, "reportingOwnerId/rptOwnerName", 100) or "Not named",
                       "roles": roles})
    _check(owners)
    groups = {"purchases": [], "sales": [], "other": []}
    for table, derivative in (("nonDerivativeTable/nonDerivativeTransaction", False),
                              ("derivativeTable/derivativeTransaction", True)):
        rows = root.findall(table)
        _check(len(rows) <= MAX_TRADES, TOO_LONG)
        for row in rows:
            code = _text(row, "transactionCoding/transactionCode", 2)
            direction = _text(row, "transactionAmounts/transactionAcquiredDisposedCode", 2)
            _check(re.fullmatch(r"[A-Z]", code) and direction in ("A", "D"))
            # Trades in options and other derivatives are not trades in the shares.
            group = "other" if derivative else {"P": "purchases", "S": "sales"}.get(code, "other")
            groups[group].append({
                "date": _day(_text(row, "transactionDate")), "code": code,
                "meaning": CODES.get(code, "Code not recognized, see the filing"),
                "security": _text(row, "securityTitle", 80), "derivative": derivative,
                "acquired": direction == "A",
                "shares": _amount(_text(row, "transactionAmounts/transactionShares")),
                "price": _amount(_text(row, "transactionAmounts/transactionPricePerShare")),
                "indirect": _text(row, "ownershipNature/directOrIndirectOwnership") == "I"})
    return {"owners": owners, "issuer": _text(root, "issuer/issuerName", 100),
            "otherIssuer": int(issuer) != int(cik), "plan": _flag(root, "aff10b5One"),
            "original": _day(_text(root, "dateOfOriginalSubmission")), **groups}


def holdings(raw: bytes, filed: str) -> dict:
    """Read the cover page and table from one complete 13F submission."""
    _check(0 < len(raw) <= REPORT_BYTES, "This 13F report is too large to show here. Open it at the SEC.")
    try:
        text = raw.decode("utf-8-sig")
    except ValueError:
        raise Unavailable(BAD_DATA) from None
    parts = {}
    for block in re.findall(r"<DOCUMENT>(.*?)</DOCUMENT>", text, re.S):
        kind = re.search(r"<TYPE>([^\r\n<]+)", block)
        body = re.search(r"<XML>(.*?)</XML>", block, re.S)
        if kind and body:
            name = "table" if kind[1].strip() == "INFORMATION TABLE" else "cover" if kind[1].startswith("13F") else ""
            _check(name not in parts or not name)
            parts[name] = body[1]
    _check("cover" in parts and "table" in parts)
    cover = _xml(parts["cover"].encode(), REPORT_BYTES)
    page = cover.find("formData/coverPage")
    _check(page is not None)
    period = re.fullmatch(r"([0-9]{2})-([0-9]{2})-([0-9]{4})", _text(page, "reportCalendarOrQuarter"))
    _check(period)
    amended = _flag(page, "isAmendment") is True or _text(cover, "headerData/submissionType").endswith("/A")
    kind = _text(page, "amendmentInfo/amendmentType").upper() if amended else ""
    _check(not amended or kind in ("RESTATEMENT", "NEW HOLDINGS"),
           "A 13F amendment does not say whether it replaces or adds to the original. Open it at the SEC.")
    scale = 1 if filed >= DOLLARS_FROM else 1000
    rows, count, prices = {}, 0, []
    for row in _xml(parts["table"].encode(), REPORT_BYTES).findall("infoTable"):
        cusip = _text(row, "cusip").upper()
        value, shares = _amount(_text(row, "value")), _amount(_text(row, "shrsOrPrnAmt/sshPrnamt"))
        unit, option = _text(row, "shrsOrPrnAmt/sshPrnamtType"), _text(row, "putCall").capitalize()
        _check(re.fullmatch(r"[0-9A-Z]{9}", cusip) and value and shares
               and unit in ("SH", "PRN") and option in ("", "Put", "Call"))
        value, shares = Decimal(value) * scale, Decimal(shares)
        # A manager can list one security several times, once per co-manager.
        entry = rows.setdefault((cusip, unit, option), {
            "issuer": _text(row, "nameOfIssuer", 100), "class": _text(row, "titleOfClass", 60),
            "value": Decimal(0), "shares": Decimal(0)})
        entry["value"] += value
        entry["shares"] += shares
        count += 1
        if unit == "SH" and shares:
            prices.append(value / shares)
    expected = _text(cover, "formData/summaryPage/tableEntryTotal")
    return {"period": f"{period[3]}-{period[1]}-{period[2]}", "kind": kind, "rows": rows,
            "complete": expected.isdigit() and int(expected) == count,
            "unitsDoubtful": len(prices) >= 5 and median(prices) < 1}


def compare(new: dict, old: dict | None) -> list[dict]:
    """Line up two quarters. A missing row says nothing about why it is missing."""
    result = []
    for key in new.keys() | (old or {}).keys():
        now, before = new.get(key), (old or {}).get(key)
        shares, previous = (row["shares"] if row else Decimal(0) for row in (now, before))
        change = ("" if old is None else "New" if before is None else "Not in latest" if now is None
                  else "More" if shares > previous else "Fewer" if shares < previous else "Same")
        row = now or before
        result.append({"issuer": row["issuer"], "class": row["class"], "option": key[2], "unit": key[1],
                       "shares": format(shares, "f") if now else None,
                       "previous": format(previous, "f") if before else None,
                       "value": format(now["value"], "f") if now else None, "change": change,
                       "size": max(entry["value"] for entry in (now, before) if entry)})
    result.sort(key=lambda row: (-row.pop("size"), row["issuer"], row["option"]))
    return result


def announcements(raw: bytes, site: str = FED_LINK) -> list[dict]:
    root = _xml(raw, FEED_BYTES)
    _check(root.tag == "rss")
    rows = []
    for item in root.findall("channel/item")[:20]:
        link, heading = _text(item, "link", 500), _text(item, "title", 501)
        # Publishers require their headlines unchanged, so a long one is refused and never cut.
        _check(len(heading) <= 500)
        heading = unescape(heading)
        _check(link.startswith(site) and re.fullmatch(r"[!-~]+", link) and heading)
        try:
            published = parsedate_to_datetime(_text(item, "pubDate"))
            _check(published.tzinfo is not None)
        except (ValueError, TypeError, IndexError):
            raise Unavailable(BAD_DATA) from None
        rows.append({"title": heading, "link": link, "published": filings.stamp(published)})
    _check(rows)
    return rows


def _amends(row: dict, rows: list[dict], details: dict):
    """Find the one filing an amendment replaces. If that is not certain, return nothing."""
    base, report = row["form"].removesuffix("/A"), details.get(row["accession"])
    earlier = [r for r in rows if r["form"] == base and r["acceptedUTC"] < row["acceptedUTC"]]
    if base in INSIDER:
        if not report or not report["original"]:
            return None
        names = {owner["name"] for owner in report["owners"]}
        earlier = [r for r in earlier if r["filingDate"] == report["original"] and
                   names == {owner["name"] for owner in details.get(r["accession"], {}).get("owners", [])}]
    else:
        earlier = [r for r in earlier if row["periodEnd"] and r["periodEnd"] == row["periodEnd"]]
    return earlier[0]["accession"] if len(earlier) == 1 else None


def _still(ticker: str, source: dict) -> bool:
    """Whether the SEC still lists this ticker for the company."""
    tickers = source.get("tickers")
    return type(tickers) is list and ticker in [str(value).upper().replace(".", "-") for value in tickers]


class NewsDesk:
    ACTIONS = {
        "news": set(), "newsAddCompany": {"ticker"}, "newsAddManager": {"cik"},
        "newsRemove": {"list", "cik"}, "newsCompany": {"cik"}, "newsManager": {"cik"}, "newsFed": set(),
        "newsPress": set(),
        "newsNumbers": {"cik"}, "newsFind": {"text"}, "newsUndo": set(),
    }
    Unavailable = Unavailable  # So the reading room can tell a refusal from a mistake
    ONLINE = {"newsFind", "newsAddCompany", "newsAddManager", "newsCompany", "newsManager", "newsFed", "newsPress", "newsNumbers"}

    def __init__(self, home: Path):
        self.path = Path(home) / FILE
        self._lock = threading.Lock()
        self._sent = self._blocked = float("-inf")
        self._tickers, self._rows = None, []   # The SEC's list: by ticker, and in its own order
        self._removed = None                   # What the owner removed last, to bring it back
        # Parsed filings by the company asked about and accession. A filing never changes, but
        # whether an insider report concerns another issuer depends on the company.
        self._reports: dict[tuple, dict] = {}
        self._failed: dict[tuple, str] = {}    # Why an insider report could not be read last time
        self._recent: dict[tuple, tuple] = {}  # Last result per item, to space out repeat requests

    # The private watchlist

    def _load(self) -> dict:
        try:
            with self.path.open("rb") as source:
                raw = source.read(65537)
        except FileNotFoundError:
            return {"companies": [], "managers": []}
        try:
            saved = json.loads(raw.decode("utf-8"))
            valid = (len(raw) <= 65536 and set(saved) == {"companies", "managers"}
                     and len(saved["companies"]) <= MAX_COMPANIES and len(saved["managers"]) <= MAX_MANAGERS
                     and all(set(row) == {"cik", "name", "ticker"} and TICKER.fullmatch(row["ticker"])
                             for row in saved["companies"])
                     and all(set(row) == {"cik", "name"} for row in saved["managers"])
                     and all(filings.cik10(row["cik"]) == row["cik"] and type(row["name"]) is str
                             for rows in saved.values() for row in rows))
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            valid = False
        # Never replace a damaged list with an empty one.
        _check(valid, "The saved watchlist is damaged and was not changed. Restore or rename "
                      "news.json in your Oracle data folder.")
        return saved

    def _store(self, saved: dict):
        draft = self.path.with_name(f".{FILE}-{secrets.token_hex(8)}")
        try:
            fd = os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as target:
                json.dump(saved, target)
                target.flush()
                os.fsync(target.fileno())
            os.replace(draft, self.path)
        except OSError:
            draft.unlink(missing_ok=True)
            raise Unavailable("The watchlist could not be saved. Check local storage.") from None

    # Requests

    def _sec(self, url: str, limit: int, accept: str = "application/json") -> bytes:
        wait = self._blocked + PAUSE - time.monotonic()
        if wait > 0:
            raise Unavailable(f"The SEC refused an earlier request. Try again in about {int(wait // 60) + 1} min.")
        try:
            contact = sec_contact.read()
        except Failure as failure:
            raise Unavailable(sec_contact.MESSAGES.get(str(failure), sec_contact.MESSAGES["none"])) from None
        time.sleep(max(0, self._sent + PACE - time.monotonic()))
        try:
            raw = filings.download(url, contact, limit=limit, accept=accept)
        except error.HTTPError as problem:
            problem.close()
            if problem.code in (403, 429):
                self._blocked = time.monotonic()
                raise Unavailable("The SEC refused the request. Check your SEC contact, then wait ten minutes.") from None
            raise Unavailable("The SEC has no such record." if problem.code == 404
                              else "The SEC could not answer. Try again later.") from None
        except Exception:
            raise Unavailable("Could not reach the SEC. Try again later.") from None
        finally:
            self._sent = time.monotonic()
        _check(0 < len(raw) <= limit, "The SEC's reply was empty or too large, so nothing from it is shown.")
        return raw

    def _submissions(self, cik: str, forms: set) -> tuple[dict, list[dict]]:
        raw = self._sec(filings.endpoint(cik), filings.MAX_BYTES)
        now = _now()
        try:
            # An evening filing carries the next business day's date, so look a few days ahead.
            # Acceptance times still cannot be later than now.
            found, _ = filings.index(raw, cik, filings.stamp(now + timedelta(days=6)), forms=forms)
            source = filings.decode(raw)
            recent = source["filings"]["recent"]
            labels = recent.get("items") or [""] * len(recent["accessionNumber"])
            _check(len(labels) == len(recent["accessionNumber"]) and type(source["name"]) is str)
            items = dict(zip(recent["accessionNumber"], labels))
            source["oldest"] = min(recent["filingDate"], default="") if source["filings"].get("files") else ""
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            raise Unavailable(BAD_DATA) from None
        rows = [row for row in reversed(found["rows"]) if filings.instant(row["acceptedUTC"]) <= now]
        for row in rows:
            row["items"] = items.get(row["accession"]) or ""
        return source, rows

    def _report(self, cik: str, row: dict, read) -> dict:
        key = cik, row["accession"]
        if key not in self._reports:
            self._reports[key] = read()
        return self._reports[key]

    def announced(self) -> list:
        """The Fed's latest announcements, for the AI analyst. The owner's press on Ask the AI is the opt-in."""
        return list(self.dispatch("newsFed", {"optIn": True})["rows"])

    # Actions

    def dispatch(self, action: str, payload: dict) -> dict:
        fields = self.ACTIONS[action] | ({"optIn"} if action in self.ONLINE else set())
        if (set(payload) != fields or payload.get("optIn", True) is not True
                or any(type(payload[name]) is not str for name in self.ACTIONS[action])):
            raise ValueError("Unexpected news request.")
        if not self._lock.acquire(timeout=5):
            raise Unavailable(BUSY)
        try:
            if action == "news":
                return self._overview()
            if action == "newsRemove":
                return self._remove(payload["list"], payload["cik"])
            if action == "newsUndo":
                return self._undo()
            if action == "newsFind":
                return self._find(payload["text"])
            if action == "newsAddCompany":
                return self._add_company(payload["ticker"])
            if action == "newsAddManager":
                return self._add_manager(payload["cik"])
            key = (action, payload.get("cik"))
            if key in self._recent and time.monotonic() - self._recent[key][0] < REPEAT:
                return {**self._recent[key][1], "repeated": True}
            result = ({"newsFed": self._fed, "newsPress": self._press}[action]() if "cik" not in payload else {
                "newsCompany": self._company, "newsManager": self._manager,
                "newsNumbers": self._numbers}[action](payload["cik"]))
            if not result.get("unread"):
                self._recent[key] = (time.monotonic(), result)
            return result
        finally:
            self._lock.release()

    def _overview(self) -> dict:
        contact = sec_contact.state()
        return {"contact": {"ready": contact["code"] == "saved", "message": contact["message"]},
                "limits": {"companies": MAX_COMPANIES, "managers": MAX_MANAGERS}, **self._load()}

    def _remove(self, kind: str, cik: str) -> dict:
        if kind not in ("companies", "managers"):
            raise ValueError("Unexpected news request.")
        saved = self._load()
        at = next((i for i, row in enumerate(saved[kind]) if row["cik"] == cik), None)
        if at is not None:
            self._removed = kind, at, saved[kind][at]
        saved[kind] = [row for row in saved[kind] if row["cik"] != cik]
        self._store(saved)
        for action in ("newsCompany", "newsNumbers") if kind == "companies" else ("newsManager",):
            self._recent.pop((action, cik), None)
        return self._overview()

    def _undo(self) -> dict:
        """Put back what was removed last, at its old place. Nothing is asked from the SEC."""
        if self._removed is None:
            raise ValueError("There is nothing to bring back.")
        kind, at, row = self._removed
        saved = self._load()
        if all(other["cik"] != row["cik"] for other in saved[kind]):
            if len(saved[kind]) >= {"companies": MAX_COMPANIES, "managers": MAX_MANAGERS}[kind]:
                raise ValueError("The list is full, so it was not brought back. Remove another one first.")
            saved[kind].insert(at, row)
            self._store(saved)
        self._removed = None
        return self._overview()

    def _table(self) -> dict:
        """The SEC's list of companies with a ticker, asked for once while Oracle runs."""
        if self._tickers is None:
            raw = self._sec(TICKERS, filings.MAX_BYTES)
            try:
                table: dict[str, set] = {}
                rows = []
                for row in filings.decode(raw).values():
                    ticker, cik, name = row["ticker"].upper(), filings.cik10(row["cik_str"]), " ".join(row["title"].split())[:100]
                    table.setdefault(ticker, set()).add((cik, name))
                    rows.append((ticker, cik, name))
            except (ValueError, KeyError, TypeError, AttributeError):
                raise Unavailable(BAD_DATA) from None
            self._tickers, self._rows = table, rows
        return self._tickers

    def _find(self, entry: str) -> dict:
        """Companies whose ticker is, or whose name holds, what the owner typed. The best match comes first."""
        words = re.findall(r"[a-z0-9]+", entry.lower().replace("'", ""))
        if not words or len(entry) > 100:
            raise ValueError("Type a company’s name or ticker.")
        table, found, seen = self._table(), [], set()
        exact = entry.strip().upper().replace(".", "-")
        for order, (ticker, cik, name) in enumerate(self._rows):
            parts = re.findall(r"[a-z0-9]+", name.lower().replace("'", ""))
            starts = [all(part.startswith(word) for word, part in zip(words, parts[i:])) for i in range(len(parts) - len(words) + 1)]
            if ticker == exact and len(table[ticker]) == 1:
                rank = 0
            elif starts and starts[0]:
                rank = 1 if parts[:len(words)] == words else 2
            elif any(starts):
                rank = 3
            else:
                continue
            found.append((rank, order, ticker, cik, name))
        matches = []
        for _, _, ticker, cik, name in sorted(found):
            # A company with two kinds of shares is listed once. A ticker that two companies share can't be added.
            if cik not in seen and TICKER.fullmatch(ticker.replace(".", "-")) and len(table[ticker]) == 1:
                seen.add(cik)
                matches.append({"ticker": ticker, "cik": cik, "name": name})
        return {"matches": matches[:MOST_FOUND], "more": len(matches) > MOST_FOUND}

    # For the reading room. Each call is one short turn, so a long refresh never holds up the page.

    def _turn(self, work):
        if not self._lock.acquire(timeout=5):
            raise Unavailable(BUSY)
        try:
            return work()
        finally:
            self._lock.release()

    def known(self) -> list:
        """The SEC's list if it was loaded, without asking for it."""
        return self._rows

    def listed(self) -> list:
        self._turn(self._table)
        return self._rows

    def releases(self, cik: str) -> list:
        """A followed company's latest events that came with documents, newest first."""
        def work():
            self._listed("companies", cik)
            since = (_now() - timedelta(days=RELEASE_DAYS)).date().isoformat()
            return [row for row in self._submissions(cik, {"8-K"})[1] if row["filingDate"] >= since and "9.01" in row["items"]][:MAX_RELEASES]
        return [self._event(row) for row in self._turn(work)]

    def year(self, cik: str) -> list:
        """The events a followed company reported in the last year, newest first. Refused if its ticker is no longer its own."""
        def work():
            return self._listed("companies", cik)["ticker"], *self._submissions(cik, {"8-K"})
        ticker, source, rows = self._turn(work)
        if not _still(ticker, source):
            raise ValueError(f"The SEC no longer lists {ticker} for this company, so the prices could be another company’s. Remove the company and add it again.")
        since = (_now() - timedelta(days=365)).date().isoformat()
        return [self._event(row) for row in rows if row["filingDate"] >= since]

    @staticmethod
    def _event(row: dict) -> dict:
        return {"indexUrl": row["indexUrl"], "folder": row["indexUrl"].rpartition("/")[0] + "/",
                "accepted": int(filings.instant(row["acceptedUTC"]).timestamp()),
                "items": [ITEMS[code] for code in re.findall(r"[0-9]\.[0-9]{2}", row["items"]) if code in ITEMS and code != "9.01"]}

    def paper(self, url: str) -> bytes:
        """One page inside a filing's own folder."""
        _check(re.fullmatch(r"https://www\.sec\.gov/Archives/edgar/data/[0-9]+/[0-9]+/[A-Za-z0-9_-][A-Za-z0-9._-]*\.html?", url))
        return self._turn(lambda: self._sec(url, PAPER_BYTES, "text/html"))

    def _add_company(self, entry: str) -> dict:
        ticker = entry.strip().upper().replace(".", "-")
        if not TICKER.fullmatch(ticker):
            raise ValueError("Enter one US stock ticker, such as AAPL.")
        saved = self._load()
        if len(saved["companies"]) >= MAX_COMPANIES:
            raise ValueError(f"The watchlist holds {MAX_COMPANIES} companies. Remove one first.")
        found = self._table().get(ticker, set())
        if not found:
            raise ValueError("The SEC's ticker list has no match. Check the ticker.")
        if len(found) > 1:
            raise ValueError("The SEC lists that ticker for more than one company, so it was not added.")
        cik, name = next(iter(found))
        if any(row["cik"] == cik for row in saved["companies"]):
            raise ValueError(f"{name} is already on the watchlist.")
        saved["companies"].append({"cik": cik, "name": name, "ticker": ticker})
        self._store(saved)
        return self._overview()

    def _add_manager(self, entry: str) -> dict:
        try:
            cik = filings.cik10(entry.strip())
        except ValueError:
            raise ValueError("Enter the manager's SEC company ID (CIK), which is a number.") from None
        saved = self._load()
        if len(saved["managers"]) >= MAX_MANAGERS:
            raise ValueError(f"You can follow {MAX_MANAGERS} managers. Remove one first.")
        if any(row["cik"] == cik for row in saved["managers"]):
            raise ValueError("You already follow that manager.")
        source, rows = self._submissions(cik, HOLDINGS)
        if not rows:
            raise ValueError("The SEC shows no recent 13F holdings report for that ID.")
        saved["managers"].append({"cik": cik, "name": " ".join(source["name"].split())[:100]})
        self._store(saved)
        return self._overview()

    def _listed(self, kind: str, cik: str) -> dict:
        for row in self._load()[kind]:
            if row["cik"] == cik:
                return row
        raise ValueError("Add it to your list first.")

    def _company(self, cik: str) -> dict:
        saved = self._listed("companies", cik)
        source, rows = self._submissions(cik, FORMS)
        today = _now().date()
        signals = expansion.events(rows, ITEMS, today)
        # A very active filer's recent list can cover less than a year.
        signals["partial"] = source.get("oldest", "") > signals["since"]
        more = len(rows) > MAX_ROWS
        rows = rows[:MAX_ROWS]
        insider = [row for row in rows if row["form"].split("/")[0] in INSIDER]
        # Try new reports before failed ones, so failures cannot use up every refresh.
        waiting = [row["accession"] for row in insider if (cik, row["accession"]) not in self._reports]
        chosen = set(sorted(waiting, key=lambda key: (cik, key) in self._failed)[:MAX_DETAILS])
        details, problems, unread = {}, {}, 0
        for row in insider:
            key = row["accession"]
            if key in waiting and key not in chosen:
                if (cik, key) in self._failed:
                    problems[key] = self._failed[cik, key]
                else:
                    unread += 1
                continue
            try:
                _check(row["primaryUrl"] and row["primaryUrl"].endswith(".xml"), "No readable details. Open the filing.")
                details[key] = self._report(cik, row, lambda row=row: ownership(
                    self._sec(row["primaryUrl"], FORM4_BYTES, "application/xml"), cik))
            except Unavailable as problem:
                problems[key] = self._failed[cik, key] = str(problem)
        listed = _still(saved["ticker"], source)
        return {
            "cik": cik, "received": filings.stamp(_now()), "more": more, "unread": unread,
            "signals": signals,
            "notice": "" if listed else "The SEC no longer lists this ticker for this company. It may have changed "
                                        "or been reassigned. These filings belong to the saved company ID.",
            "rows": [{
                "form": row["form"], "accession": row["accession"], "accepted": row["acceptedUTC"],
                "filed": row["filingDate"], "period": row["periodEnd"], "url": row["indexUrl"],
                "items": [[code, ITEMS.get(code, "Unlabeled item")] for code in re.findall(
                    r"[0-9]\.[0-9]{2}", row["items"])] if row["form"].startswith("8-K") else [],
                "amendment": row["amendment"],
                "amends": _amends(row, rows, details) if row["amendment"] else None,
                "insider": details.get(row["accession"]), "problem": problems.get(row["accession"], ""),
            } for row in rows]}

    def _numbers(self, cik: str) -> dict:
        self._listed("companies", cik)
        raw = self._sec(expansion.FACTS.format(cik), expansion.MAX_BYTES)
        try:
            found = expansion.numbers(raw, cik, _now().date())
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, ArithmeticError):
            raise Unavailable(BAD_DATA) from None
        return {"cik": cik, "received": filings.stamp(_now()), **found}

    def _manager(self, cik: str) -> dict:
        self._listed("managers", cik)
        _, rows = self._submissions(cik, HOLDINGS)
        periods = sorted({row["periodEnd"] for row in rows if row["periodEnd"]}, reverse=True)[:2]
        _check(periods, "The SEC shows no recent 13F holdings report for that ID.")
        quarters = []
        for period in periods:
            filed = [row for row in reversed(rows) if row["periodEnd"] == period]
            _check(len(filed) <= MAX_REPORTS, "This manager amended one quarter many times. Open the reports at the SEC.")
            table, notes, used = None, set(), []
            for row in filed:
                url = row["indexUrl"].replace("-index.html", ".txt")
                report = self._report(cik, row, lambda url=url, row=row: holdings(
                    self._sec(url, REPORT_BYTES, "text/plain"), row["filingDate"]))
                _check(report["period"] == period)
                if report["kind"] == "NEW HOLDINGS":
                    if table is None:
                        notes.add("Only an addition to this report was found, so holdings are incomplete.")
                    table = dict(table or {})
                    for key, extra in report["rows"].items():
                        kept = table.get(key)
                        table[key] = {**extra, **({name: kept[name] + extra[name] for name in ("value", "shares")}
                                                  if kept else {})}
                else:
                    table = report["rows"]
                    notes.clear()
                if not report["complete"]:
                    notes.add("The number of rows does not match the report's own total. Check the original.")
                if report["unitsDoubtful"]:
                    notes.add("Values look too small. The manager may have filed them in thousands.")
                used.append({"form": row["form"], "kind": report["kind"].capitalize(), "filed": row["filingDate"],
                             "url": row["indexUrl"]})
            quarters.append({"period": period, "table": table, "notes": sorted(notes), "filings": used})
        latest, previous = quarters[0], None
        end = QUARTER_ENDS.index(latest["period"][5:]) if latest["period"][5:] in QUARTER_ENDS else None
        _check(end is not None)
        year = int(latest["period"][:4]) - (end == 0)
        if len(quarters) == 2 and quarters[1]["period"] == f"{year}-{QUARTER_ENDS[end - 1]}":
            previous = quarters[1]
        changes = compare(latest["table"], previous["table"] if previous else None)
        total = sum((row["value"] for row in latest["table"].values()), Decimal(0))
        return {"cik": cik, "received": filings.stamp(_now()), "count": len(latest["table"]),
                "total": format(total, "f"), "rows": changes[:MAX_HOLDINGS], "hidden": max(0, len(changes) - MAX_HOLDINGS),
                "quarters": [{key: quarter[key] for key in ("period", "notes", "filings")}
                             for quarter in (latest, previous) if quarter]}

    def _fed(self) -> dict:
        return self._feed(FED, FED_LINK, "the Federal Reserve")

    def _press(self) -> dict:
        """Headlines to read. The AI analyst never receives them."""
        return self._feed(PRESS, PRESS_LINK, "TechCrunch")

    def _feed(self, address: str, site: str, name: str) -> dict:
        query = request.Request(address, headers={"User-Agent": "BARTA-Oracle/1.0", "Accept": "application/rss+xml, application/xml"})
        try:
            with request.build_opener(filings.RefuseRedirect()).open(query, timeout=15) as response:
                _check(response.geturl() == address and response.status == 200)
                raw = response.read(FEED_BYTES + 1)
        except Unavailable:
            raise
        except Exception:
            raise Unavailable(f"Could not reach {name}. Try again later.") from None
        return {"received": filings.stamp(_now()), "rows": announcements(raw, site)}
