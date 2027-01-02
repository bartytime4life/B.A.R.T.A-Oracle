"""The reading room: articles from official sites as clean text, kept in one private file on this computer.

Nothing is loaded until the owner presses Refresh or turns on the morning switch. Every article is untrusted text:
it is turned into plain blocks of words, and nothing in it is ever run, followed or sent on. Articles, summaries and
topics are for reading only. No study, forecast, arena question, plan or order reads this file.

Articles can be deleted, which the other records do not allow. So the chain of entries holds only fingerprints, and
the check compares them with the articles that are still there.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit

from kalshi_paper import SCHEMA as CHAIN, ZERO, _encode, _receipt
import reading_facts
import reading_sources as sources
from stock_job import quiet
import stock_prices as market

NAME = "reading.sqlite3"
SETTING = "reading.json"
PRESS = "press"                  # TechCrunch allows its headlines in a reader. They stay in memory and are never saved.
NAMES = {**sources.NAMES, PRESS: "TechCrunch headlines"}
HIDES = (*sources.SOURCES, sources.FILED, PRESS)
PACE = 1.0                       # Seconds between requests
NEW, FIRST = 10, 5               # Articles loaded from one source at once, and the first time
AGAIN = (2 * 86400, 14 * 86400)  # When an article is read a second time, to notice changes
MORNING = (7, 0)                 # New York time
TRIES, RETRY = 3, 1800           # A morning that did not work is tried again twice, half an hour apart.
WEEK = 7 * 86400
LOOKED = 500                     # Filings remembered as read, as fingerprints
SHOWN = 40                       # Articles in one list
WORTH = 3
YEAR = 750                       # About how many articles the official feeds bring in a year, counted on January 2, 2027
TYPICAL = 60_000                 # Bytes an article takes, until there are enough to measure
DECISION = re.compile(r"FOMC statement|Minutes of the Federal Open Market Committee|discount rate meetings|target range", re.I)
UNREAD = "The text could not be read, because the page’s layout has changed. Open the original."
STOPPED = "Stopped before the end."
OWN_TERMS = "Your own copy, for you only"
FILED_TERMS = "SEC filing"
SCHEMA = (
    *CHAIN,
    "CREATE TABLE articles(id INTEGER PRIMARY KEY, source TEXT NOT NULL, link TEXT, published INTEGER, saved INTEGER NOT NULL, "
    "opened INTEGER, checked INTEGER NOT NULL, allowed INTEGER NOT NULL)",
    "CREATE TABLE versions(article INTEGER NOT NULL, number INTEGER NOT NULL, received INTEGER NOT NULL, title TEXT NOT NULL, "
    "author TEXT NOT NULL, terms TEXT NOT NULL, changed TEXT, blocks TEXT NOT NULL, words TEXT NOT NULL, facts TEXT NOT NULL, "
    "ai TEXT, PRIMARY KEY(article, number))",
    "CREATE INDEX links ON articles(link)",
)
BAD = "The article store did not pass its checks. Use a verified copy, or rename reading.sqlite3 in your Oracle data folder."


def _now() -> int:
    return int(time.time())


def _need(ok, message=BAD):
    if not ok:
        raise ValueError(message)


def _print(source, link, published, received, title, author, terms, changed, blocks) -> str:
    """The fingerprint of one version: its words, where they came from and when."""
    return hashlib.sha256(_encode([source, link, published, received, title, author, terms, changed, blocks]).encode()).hexdigest()


def _mark(link) -> str:
    return hashlib.sha256(link.encode()).hexdigest()


def _replay(db) -> tuple:
    """Follow the chain, then compare it with every article that is still here. Returns (number, head, dropped links, last article)."""
    try:
        _need({row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE substr(name,1,7) <> 'sqlite_'")} == set(SCHEMA))
        seq, head, kept, gone, last = 0, ZERO, {}, set(), 0  # kept: {article: [fingerprint of each version]}
        for number, stamp, kind, body, prev, receipt in db.execute("SELECT seq,time,kind,body,prev,hash FROM events ORDER BY seq"):
            d = json.loads(body)
            _need(number == seq + 1 and prev == head and _encode(d) == body and _receipt(number, stamp, kind, body, prev) == receipt
                  and (kind == "init") == (seq == 0))
            if kind == "init":
                _need(d == {"version": 1})
            elif kind == "keep":
                _need(set(d) == {"article", "number", "print"})
                if d["article"] not in kept:  # A number is never used twice, also not after a deletion.
                    _need(d["article"] == last + 1)
                    last += 1
                    kept[last] = []
                kept[d["article"]].append(d["print"])
                _need(d["number"] == len(kept[d["article"]]))
            else:
                _need(kind == "drop" and set(d) == {"articles", "links"})
                for article in d["articles"]:
                    del kept[article]
                gone.update(d["links"])
            seq, head = number, receipt
        _need(seq > 0)
        found = {row[0]: [] for row in db.execute("SELECT id FROM articles")}
        rows = db.execute("SELECT v.article,v.number,a.source,a.link,a.published,v.received,v.title,v.author,v.terms,v.changed,v.blocks "
                          "FROM versions v LEFT JOIN articles a ON a.id=v.article ORDER BY v.article,v.number")
        for article, number, *rest, blocks in rows:
            found[article].append(_print(*rest, json.loads(blocks)))
            _need(number == len(found[article]))
        _need(found == kept)
        return seq, head, gone, last
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, sqlite3.Error):
        raise ValueError(BAD) from None


class Store:
    """The file. It is created with the first article, so an owner who reads nothing has no file."""

    def __init__(self, home):
        self.path = Path(home) / NAME
        self.lock, self._db, self._kept, self._closed = threading.RLock(), None, None, False

    def close(self):
        with self.lock:
            self._closed = True
            if self._db is not None:
                self._db.close()
            self._db = None

    def db(self, make=False):
        _need(not self._closed, "Oracle is closing.")
        if self._db is not None or not make and not self.path.exists():
            return self._db
        fresh = not self.path.exists()
        if fresh:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))
        db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        try:
            for sql in ("PRAGMA trusted_schema=OFF", "PRAGMA synchronous=FULL", "PRAGMA secure_delete=ON"):
                db.execute(sql)
            if fresh:
                db.execute("BEGIN IMMEDIATE")
                for sql in SCHEMA:
                    db.execute(sql)
                body = _encode({"version": 1})
                now = _now()
                db.execute("INSERT INTO events VALUES(1,?,?,?,?,?)", (now, "init", body, ZERO, _receipt(1, now, "init", body, ZERO)))
                db.execute("COMMIT")
            self._kept = _replay(db)
        except BaseException:
            db.close()
            if fresh:
                self.path.unlink(missing_ok=True)
            raise
        self._db = db
        return db

    def _write(self, kind, data, change):
        """One change and its entry, saved together or not at all."""
        db = self.db(make=True)
        db.execute("BEGIN IMMEDIATE")
        try:
            seq, head, gone, last = self._kept
            change(db)
            body, now = _encode(data), _now()
            receipt = _receipt(seq + 1, now, kind, body, head)
            db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", (seq + 1, now, kind, body, head, receipt))
            db.execute("COMMIT")
            self._kept = seq + 1, receipt, gone | set(data.get("links", ())), max(last, data.get("article", 0))
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")

    def rows(self, sql, args=()) -> list:
        with self.lock:
            db = self.db()
            return db.execute(sql, args).fetchall() if db else []

    def dropped(self, link) -> bool:
        with self.lock:
            return self.db() is not None and _mark(link) in self._kept[2]

    def find(self, link):
        """(id, when it was last read, its newest text) of an article with this address."""
        rows = self.rows("SELECT a.id,a.checked,v.title,v.author,v.blocks FROM articles a JOIN versions v ON v.article=a.id WHERE a.link=? ORDER BY v.number DESC LIMIT 1", (link,))
        return rows[0] if rows else None

    def keep(self, source, link, published, title, author, terms, changed, blocks, facts) -> int:
        """Save an article, or a new version of one whose words changed. Returns its number, or 0 if nothing is new."""
        now = _now()
        with self.lock:
            old = link and self.find(link)
            if old and (old[2], old[3], json.loads(old[4])) == (title, author, blocks):
                self.touch(old[0], now)
                return 0
            if old:
                article = old[0]  # Where it first came from stays, because every fingerprint holds it.
                (source, published), = self.rows("SELECT source,published FROM articles WHERE id=?", (article,))
                number = self.rows("SELECT MAX(number) FROM versions WHERE article=?", (article,))[0][0] + 1
            else:
                self.db(make=True)
                article, number = self._kept[3] + 1, 1

            def change(db):
                if old:
                    db.execute("UPDATE articles SET checked=? WHERE id=?", (now, article))
                else:
                    db.execute("INSERT INTO articles VALUES(?,?,?,?,0,NULL,?,?)", (article, source, link, published, now, int(source != sources.OWN)))
                db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?,?,?,NULL)", (article, number, now, title, author, terms, changed, _encode(blocks),
                           f"{title}\n{author}\n{sources.plain(blocks)}", json.dumps(facts, ensure_ascii=False)))
            self._write("keep", {"article": article, "number": number,
                                 "print": _print(source, link, published, now, title, author, terms, changed, blocks)}, change)
            return article

    def touch(self, article, now):
        with self.lock:
            self.db().execute("UPDATE articles SET checked=? WHERE id=?", (now, article))

    def drop(self, where, args) -> int:
        """Delete articles for good. Their addresses stay as fingerprints only, so a refresh does not bring them back."""
        with self.lock:
            rows = self.rows(f"SELECT id,link FROM articles WHERE {where}", args)
            if rows:
                ids = [(r[0],) for r in rows]

                def change(db):
                    db.executemany("DELETE FROM versions WHERE article=?", ids)
                    db.executemany("DELETE FROM articles WHERE id=?", ids)
                self._write("drop", {"articles": [r[0] for r in rows], "links": sorted(_mark(r[1]) for r in rows if r[1])}, change)
                self.db().execute("VACUUM")  # So the file gets smaller and holds no leftovers.
            return len(rows)

    def size(self) -> int:
        try:
            return self.path.stat().st_size
        except OSError:
            return 0


NEWEST = "JOIN versions v ON v.article=a.id AND v.number=(SELECT MAX(number) FROM versions WHERE article=a.id)"
FIELDS = "a.id,a.source,a.link,a.published,a.saved,a.opened,v.title,v.facts,v.blocks='[]',v.received,(SELECT MIN(received) FROM versions WHERE article=a.id)"


def _row(r) -> dict:
    facts = json.loads(r[7])
    return {"id": r[0], "source": NAMES[r[1]], "link": r[2], "published": r[3], "received": r[10], "saved": bool(r[4]), "opened": bool(r[5]), "title": r[6],
            "companies": [c["name"] for c in facts["companies"]], "topics": facts["topics"], "unread": bool(r[8])}


def _like(text) -> str:
    return "%" + re.sub(r"([%_\\])", r"\\\1", text) + "%"


class Reading:
    ACTIONS = frozenset({"reading", "readingOpen", "readingRefresh", "readingHalt", "readingSwitch", "readingHide", "readingSave", "readingAdd",
                         "readingDelete", "readingAI", "readingAllow", "readingLetters", "readingWorth"})
    WAKE = 60

    def __init__(self, home, desk, busy=lambda: False, get=sources.get, ai=None):
        """`desk` is the news desk, which talks to the SEC and TechCrunch. `busy` says whether more important work runs."""
        self.store, self.setting, self.desk, self.busy, self.get, self.ai = Store(home), Path(home) / SETTING, desk, busy, get, ai
        self._stop, self._halt, self._working = threading.Event(), threading.Event(), threading.Lock()
        self._file, self._sent, self.progress, self.headlines = threading.Lock(), float("-inf"), None, None

    def start(self):
        threading.Thread(target=self._loop, name="oracle-reading", daemon=True).start()

    def close(self):
        self._stop.set()
        self.store.close()

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            try:
                self.tick()
            except Exception as problem:  # Say what kind, never the details, and go on.
                print(f"Loading articles was interrupted ({type(problem).__name__}).", file=sys.stderr)

    # What the owner chose, and how the last mornings went

    EMPTY = {"on": False, "ai": False, "hidden": [], "size": 1, "morning": 0, "tries": 0, "tried": 0, "sources": {}, "looked": []}

    def saved(self) -> dict:
        try:
            d = json.loads(self.setting.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return dict(self.EMPTY)
        good = (isinstance(d, dict) and set(d) == set(self.EMPTY) and all(type(d[k]) is type(v) for k, v in self.EMPTY.items())
                and set(d["hidden"]) <= set(HIDES) and all(k in HIDES and set(v) == {"at", "problem"} for k, v in d["sources"].items()))
        return d if good else dict(self.EMPTY)

    def _save(self, **changes):
        with self._file:
            part = self.setting.with_suffix(".part")
            self.setting.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with os.fdopen(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                json.dump({**self.saved(), **changes}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(part, self.setting)

    # The morning

    @staticmethod
    def morning(now) -> int:
        """The latest weekday morning that has begun. Waking up later catches up once."""
        day = market.new_york_day(now)
        while day.weekday() > 4 or market.stamp(day, MORNING) > now:
            day -= timedelta(days=1)
        return market.stamp(day, MORNING)

    @classmethod
    def following(cls, now) -> int:
        day = market.new_york_day(cls.morning(now)) + timedelta(days=1)
        while day.weekday() > 4:
            day += timedelta(days=1)
        return market.stamp(day, MORNING)

    def tick(self) -> bool:
        now, d = _now(), self.saved()
        if quiet(now) or self.busy() or self._working.locked():
            return False
        if not d["on"]:
            return self._summaries()
        morning = self.morning(now)
        fresh = d["morning"] != morning
        if not fresh and (d["tries"] >= TRIES or now - d["tried"] < RETRY or not self._left(morning)):
            return self._summaries()
        self._save(morning=morning, tries=1 if fresh else d["tries"] + 1, tried=now)  # First, so a restart never asks without end.
        self._halt.clear()
        return self.load(None if fresh else self._left(morning), alone=True)

    def _left(self, morning) -> list:
        """The sources that gave nothing this morning."""
        d = self.saved()
        return [k for k in self._asked() if k not in d["sources"] or d["sources"][k]["at"] < morning or d["sources"][k]["problem"]]

    def _asked(self) -> list:
        """The sources a refresh asks now. Company news needs a contact for the SEC and a followed company."""
        hidden = self.saved()["hidden"]
        return [k for k in HIDES if k not in hidden and (k != sources.FILED or self._filers())]

    def _filers(self) -> list:
        try:
            desk = self.desk.dispatch("news", {})
        except (self.desk.Unavailable, ValueError):
            return []
        return desk["companies"] if desk["contact"]["ready"] else []

    # Loading

    def _may(self, alone) -> bool:
        """Asked before every request, so turning the switch off or pressing Stop ends it at once."""
        return not (self._stop.is_set() or self._halt.is_set() or alone and (not self.saved()["on"] or quiet(_now()) or self.busy()))

    def _wait(self):
        self._stop.wait(max(0, self._sent + PACE - time.monotonic()))
        self._sent = time.monotonic()

    def load(self, keys=None, alone=False) -> bool:
        """Ask each source once. A source that fails is named and never stops the others. What came in is saved as it comes."""
        if not self._working.acquire(blocking=False):
            return False
        try:
            keys = keys or self._asked()
            self.progress = {"source": "", "done": 0, "of": len(keys), "articles": 0}
            companies = self._companies(alone) if any(k != PRESS for k in keys) else None
            for i, key in enumerate(keys):
                if not self._may(alone):
                    break
                self.progress.update(source=NAMES[key], done=i)
                try:
                    done = self._press() if key == PRESS else self._filed(companies, alone) if key == sources.FILED else self._official(key, companies, alone)
                    problem = "" if done else STOPPED
                except (self.desk.Unavailable, sources.Changed) as found:
                    problem = str(found)
                except (ValueError, sqlite3.Error):  # The store, not the source
                    raise
                except Exception:
                    problem = "This site could not be reached, or refused the request."
                self._save(sources={**self.saved()["sources"], key: {"at": _now(), "problem": problem}})
            return True
        finally:
            self.progress = None
            self._working.release()

    def _companies(self, alone):
        """The SEC's list of names, asked for once while Oracle runs. Without it, no company is matched.

        The SEC is asked only if it is one of the sources. Otherwise a list that is already here will do."""
        if self._may(alone):
            try:
                rows = self.desk.listed() if sources.FILED in self._asked() else self.desk.known()
            except (self.desk.Unavailable, ValueError):
                return None
            if rows:
                found = reading_facts.Companies(rows)
                for article, number, title, blocks, facts in self.store.rows("SELECT article,number,title,blocks,facts FROM versions WHERE facts LIKE '%\"listed\": false%'"):
                    was, now = json.loads(facts), reading_facts.facts(title, json.loads(blocks), found)
                    now["companies"] = (was["companies"] + [c for c in now["companies"] if c["cik"] not in {w["cik"] for w in was["companies"]}])[:reading_facts.MOST]
                    with self.store.lock:
                        self.store.db().execute("UPDATE versions SET facts=? WHERE article=? AND number=?", (json.dumps(now, ensure_ascii=False), article, number))
                return found
        return None

    def _due(self, link) -> bool:
        """Whether an article's page should be read now: it is new, its text is missing, or its second look has come."""
        if self.store.dropped(link):
            return False
        old = self.store.find(link)
        if old is None:
            return True
        if self.store.rows("SELECT 1 FROM articles WHERE id=? AND source=?", (old[0], sources.OWN)):
            return False  # The owner's own copy stays as they made it.
        first = self.store.rows("SELECT MIN(received) FROM versions WHERE article=?", (old[0],))[0][0]
        now = _now()
        return now - first < AGAIN[1] and (old[4] == "[]" and now - old[1] > RETRY or now - first >= AGAIN[0] and old[1] - first < AGAIN[0])

    def _official(self, key, companies, alone) -> bool:
        name, address, _, kind, terms = sources.SOURCES[key]
        self._wait()
        listed = sources.feed(self.get(address, sources.FEED_BYTES), key)
        first = not self.store.rows("SELECT 1 FROM articles WHERE source=? LIMIT 1", (key,))
        due = [row for row in listed if self._due(row["link"])][:FIRST if first else NEW]
        for row in reversed(due):  # Oldest first, so a stop in between leaves no gap behind a newer one.
            if not self._may(alone):
                return False
            self._wait()
            try:
                found = sources.page(self.get(row["link"], sources.PAGE_BYTES), row["link"], kind, row["titles"])
            except HTTPError as problem:
                problem.close()
                if problem.code in (404, 410):
                    continue  # The feed still lists a page that is gone.
                raise
            except sources.Changed:
                old = self.store.find(row["link"])
                if old:  # The text that was read before stays as it is.
                    self.store.touch(old[0], _now())
                    continue
                found = {"title": row["titles"][0], "author": sources.CREDIT[kind], "blocks": [], "changed": None}
            self._keep(key, row["link"], row["published"], found, terms, companies)
        return True

    def _filed(self, companies, alone) -> bool:
        for company in self._filers():
            if not self._may(alone):
                return False
            try:
                filings = self.desk.releases(company["cik"])
            except ValueError:
                continue  # The owner removed the company just now.
            for filing in filings:
                if not self._may(alone):
                    return False
                mark, looked = _mark(filing["folder"]), self.saved()["looked"]
                if mark in looked:
                    continue
                papers = sources.attachments(self.desk.paper(filing["indexUrl"]), filing["folder"])
                for paper in papers[:3]:
                    if not self._may(alone):
                        return False
                    if self.store.dropped(paper["url"]) or self.store.find(paper["url"]):
                        continue
                    try:
                        blocks = sources.exhibit(self.desk.paper(paper["url"]), paper["url"])
                    except sources.Changed:
                        blocks = []
                    what = ", ".join(filing["items"]) or "News"
                    extra = f" ({paper['kind'].replace('EX-', 'exhibit ')})" if len(papers) > 1 else ""
                    self._keep(sources.FILED, paper["url"], filing["accepted"], {"title": f"{company['name']}: {what}{extra}", "author": company["name"], "blocks": blocks, "changed": None},
                               FILED_TERMS, companies, [{"cik": company["cik"], "name": company["name"], "words": "It filed this"}])
                self._save(looked=(looked + [mark])[-LOOKED:])  # Only when every part is in, so a stop in between is made up for.
        return True

    def _press(self) -> bool:
        found = self.desk.dispatch("newsPress", {"optIn": True})
        self.headlines = {"received": _now(), "rows": found["rows"]}
        return True

    def _keep(self, source, link, published, d, terms, companies, known=()) -> int:
        facts = reading_facts.facts(d["title"], d["blocks"], companies)
        facts["companies"] = (list(known) + [c for c in facts["companies"] if c["cik"] not in {k["cik"] for k in known}])[:reading_facts.MOST]
        article = self.store.keep(source, link, published, d["title"], d["author"], terms, d["changed"], d["blocks"], facts)
        if article and self.progress:
            self.progress["articles"] += 1
        return article

    # The AI's summaries

    def _summaries(self) -> bool:
        """One article at a time, newest first, and only while nothing else needs the computer."""
        if self.ai is None or not self.saved()["ai"]:
            return False
        rows = self.store.rows(f"SELECT a.id,v.number,v.title,v.blocks FROM articles a {NEWEST} WHERE a.allowed=1 AND v.ai IS NULL AND v.blocks<>'[]' AND v.received>? ORDER BY v.received DESC LIMIT 1", (_now() - WEEK,))
        if not rows or not self._working.acquire(blocking=False):
            return False
        try:
            (article, number, title, blocks), = rows
            try:
                answer = self.ai(title, sources.plain(json.loads(blocks)))
            except ValueError as problem:
                answer = {"problem": str(problem)}
                if "did not answer" in str(problem) or "Install" in str(problem):
                    return False  # The model is not there. Try again later.
            with self.store.lock:
                self.store.db().execute("UPDATE versions SET ai=? WHERE article=? AND number=?", (json.dumps(answer, ensure_ascii=False), article, number))
            return True
        finally:
            self._working.release()

    # The page

    def dispatch(self, action, p) -> dict:
        try:
            return self._dispatch(action, p)
        except (sqlite3.Error, OSError):
            raise ValueError("The article store could not be used. Check storage and try again.") from None

    def _dispatch(self, action, p) -> dict:
        kinds = {"reading": {"query": str, "source": str, "saved": bool, "company": str, "more": int}, "readingOpen": {"id": int, "until": str},
                 "readingRefresh": {"optIn": bool}, "readingHalt": {}, "readingSwitch": {"on": bool}, "readingHide": {"source": str, "hidden": bool},
                 "readingSave": {"id": int, "saved": bool}, "readingAdd": {"text": str, "title": str, "link": str}, "readingWorth": {},
                 "readingDelete": {"id": int, "source": str, "everything": bool}, "readingAI": {"on": bool}, "readingAllow": {"id": int, "on": bool},
                 "readingLetters": {"size": int}}[action]
        free = action in ("reading", "readingOpen", "readingDelete")
        _need(set(p) <= set(kinds) and (free or set(p) == set(kinds)) and all(type(v) is kinds[k] for k, v in p.items()), "Unexpected request.")
        if action == "readingOpen":
            _need("id" in p, "Unexpected request.")
            return self.open(p["id"], p.get("until"))
        if action == "readingWorth":
            return {"rows": self.worth()}
        if action == "readingRefresh":
            _need(p["optIn"], "Unexpected request.")
            self._halt.clear()
            if not self._working.locked():
                self.progress = {"source": "", "done": 0, "of": len(self._asked()), "articles": 0}
                threading.Thread(target=self._refresh, name="oracle-reading-refresh", daemon=True).start()
        elif action == "readingHalt":
            self._halt.set()
        elif action == "readingSwitch":
            if p["on"]:
                self._halt.clear()
            self._save(on=p["on"])
            if not p["on"]:
                self._halt.set()
        elif action == "readingHide":
            _need(p["source"] in HIDES, "Unknown source.")
            hidden = [k for k in self.saved()["hidden"] if k != p["source"]]
            self._save(hidden=hidden + [p["source"]] * p["hidden"])
        elif action == "readingLetters":
            _need(0 <= p["size"] <= 3, "Unknown size.")
            self._save(size=p["size"])
        elif action == "readingAI":
            self._save(ai=p["on"])
        elif action in ("readingSave", "readingAllow"):
            self._need_article(p["id"])
            column, value = ("saved", p["saved"]) if action == "readingSave" else ("allowed", p["on"])
            with self.store.lock:
                self.store.db().execute(f"UPDATE articles SET {column}=? WHERE id=?", (int(value), p["id"]))
            return self.open(p["id"])
        elif action == "readingAdd":
            return self.open(self.add(**p))
        elif action == "readingDelete":
            _need(len(p) == 1 and p.get("everything", True), "Unexpected request.")
            if "id" in p:
                self.store.drop("id=?", (p["id"],))
            elif "source" in p:
                _need(p["source"] in NAMES, "Unknown source.")
                self.store.drop("source=?", (p["source"],))
            else:
                self.store.drop("1=1", ())
        return self.state(**p if action == "reading" else {})

    def _refresh(self):
        try:
            self.load()
        except Exception as problem:
            print(f"Loading articles was interrupted ({type(problem).__name__}).", file=sys.stderr)
            self.progress = None

    def _need_article(self, article):
        _need(self.store.rows("SELECT 1 FROM articles WHERE id=?", (article,)), "This article is not here any more.")

    def add(self, text, title, link) -> int:
        """An article the owner copied from a page they have open. Oracle asks that site for nothing."""
        title, link = sources.clean(title), link.strip()
        blocks = sources.pasted(text)
        if link:
            parts = urlsplit(link)
            _need(parts.scheme == "https" and parts.netloc and re.fullmatch(r"[!-~]{1,1000}", link), "The link has to start with https://. You can also leave it out.")
            _need(not self.store.find(link), "An article with this link is already here.")
        if not title:  # Most sites put the headline on the first line.
            title = sources.plain(blocks[:1])[:200]
        _need(len(title) <= 300, "The title is too long.")
        rows = self.desk.known()
        found = {"title": title, "author": "", "blocks": blocks, "changed": None}
        return self._keep(sources.OWN, link or None, None, found, OWN_TERMS, reading_facts.Companies(rows) if rows else None)

    def articles(self, where="1=1", args=(), most=SHOWN, skip=0) -> list:
        return [_row(r) for r in self.store.rows(
            f"SELECT {FIELDS} FROM articles a {NEWEST} WHERE {where} ORDER BY COALESCE(a.published,v.received) DESC,a.id DESC LIMIT ? OFFSET ?", (*args, most, skip))]

    def _visible(self) -> tuple:
        hidden = self.saved()["hidden"]
        return f"a.source NOT IN ({','.join('?' * len(hidden))})", tuple(hidden)

    def state(self, query="", source="", saved=False, company="", more=0) -> dict:
        d, now = self.saved(), _now()
        where, args = self._visible()
        where, args = [where], [*args]
        _need(len(query) <= 200 and len(company) <= 20 and 0 <= more <= 1_000_000, "Unexpected request.")
        for word in query.split():
            where.append("v.words LIKE ? ESCAPE '\\'")
            args.append(_like(word))
        if source:
            _need(source in NAMES, "Unknown source.")
            where.append("a.source=?")
            args.append(source)
        if saved:
            where.append("a.saved=1")
        if company:
            _need(re.fullmatch(r"\d{1,10}", company), "Unknown company.")
            where.append("v.facts LIKE ?")
            args.append(f'%"cik": "{company}"%')
        rows = self.articles(" AND ".join(where), args, SHOWN + 1, more)
        counts, filers = dict(self.store.rows("SELECT source,COUNT(*) FROM articles GROUP BY source")), self._filers()
        total = sum(counts.values())
        each = self.store.size() / total if total >= 20 else TYPICAL
        asked = [k for k in HIDES if k not in d["hidden"]]
        sites = [site for site, keys in (("federalreserve.gov", tuple(k for k in sources.SOURCES if k.startswith("fed"))), ("eia.gov", ("eia",)), ("techcrunch.com", (PRESS,))) if set(keys) & set(asked)]
        return {
            "on": d["on"], "ai": d["ai"], "size": d["size"], "rows": rows[:SHOWN], "further": len(rows) > SHOWN, "total": total, "progress": self.progress,
            "headlines": self.headlines if PRESS not in d["hidden"] else None, "now": now, "next": self.following(now),
            "sources": [{"key": k, "name": NAMES[k], "hidden": k in d["hidden"], "count": counts.get(k, 0), **d["sources"].get(k, {"at": None, "problem": ""})} for k in NAMES],
            "contacts": {"sites": sites, "sec": sources.FILED in asked, "companies": [c["name"] for c in filers]},
            "room": {"now": self.store.size(), "year": round(each * YEAR)}}

    def open(self, article, until=None) -> dict:
        """One article, and how it read at the end of a past day if `until` names one."""
        self._need_article(article)
        end = None
        if until is not None:
            try:
                end = market.stamp(datetime.strptime(until, "%Y-%m-%d").date() + timedelta(days=1), (0, 0))
            except ValueError:
                raise ValueError("Unknown day.") from None
        rows = self.store.rows("SELECT number,received,title,author,terms,changed,blocks,facts,ai FROM versions WHERE article=? AND received<? ORDER BY number",
                               (article, end or 2 ** 62))
        _need(rows, "Oracle did not have this article yet on that day.")
        number, received, title, author, terms, changed, blocks, facts, ai = rows[-1]
        (source, link, published, saved, allowed), = self.store.rows("SELECT source,link,published,saved,allowed FROM articles WHERE id=?", (article,))
        with self.store.lock:
            self.store.db().execute("UPDATE articles SET opened=? WHERE id=? AND opened IS NULL", (_now(), article))
        read = [r for r in rows if r[6] != "[]"]
        return {"article": {
            "id": article, "source": NAMES[source], "key": source, "link": link, "published": published, "received": rows[0][1], "changed": changed, "title": title, "author": author, "terms": terms,
            "blocks": json.loads(blocks), "unread": UNREAD if blocks == "[]" else "", "facts": json.loads(facts), "saved": bool(saved), "allowed": bool(allowed),
            "ai": json.loads(ai) if ai else None, "earlier": [{"received": r[1], "blocks": json.loads(r[6])} for r in read[:-1]], "noticed": received if len(read) > 1 else None}}

    def worth(self) -> list:
        """At most three articles of the last seven days that were not opened: Fed decisions first, then followed companies."""
        where, args = self._visible()
        try:
            followed = {c["cik"] for c in self.desk.dispatch("news", {})["companies"]}
        except (self.desk.Unavailable, ValueError):
            followed = set()
        rows, found = self.store.rows(f"SELECT {FIELDS} FROM articles a {NEWEST} WHERE {where} AND a.opened IS NULL AND a.source<>? AND a.published>? "
                                      "ORDER BY a.published DESC", (*args, sources.OWN, _now() - WEEK)), []
        for r in rows:
            mine = next((c for c in json.loads(r[7])["companies"] if c["cik"] in followed), None)
            if r[1] == "fed-news" and DECISION.search(r[6]):
                found.append((0, {**_row(r), "why": "A Federal Reserve decision"}))
            elif mine:
                found.append((1, {**_row(r), "why": f"About {mine['name']}, which you follow"}))
        return [row for _, row in sorted(found, key=lambda f: f[0])[:WORTH]]  # Newest first within each group

    def on_day(self, until) -> list:
        """What had arrived before this moment, for Look back."""
        rows = self.store.rows("SELECT a.id,a.source,v.title,MIN(v.received) FROM articles a JOIN versions v ON v.article=a.id WHERE v.received<? AND v.received>=? "
                               "GROUP BY a.id ORDER BY COALESCE(a.published,v.received) DESC LIMIT 20", (until, until - WEEK))
        return [{"id": r[0], "source": NAMES[r[1]], "title": r[2], "received": r[3]} for r in rows]


def verify(db) -> str:
    """For the copies of the records: check everything and return the last entry's fingerprint."""
    return _replay(db)[1]
