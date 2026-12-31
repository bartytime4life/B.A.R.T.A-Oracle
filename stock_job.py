"""The weekly work of the managed account, so the owner only has to approve or reject.

It calls the same steps as the buttons, in a fixed order, and saves what it did. It works only on the
account with real prices, and only after the owner turns it on. KINDS lists every record it can write.
None of them approves an order, changes a limit, locks a test, or turns anything on.
"""
from __future__ import annotations

from datetime import timedelta
import json
import sys
import threading

import stock_prices as market

KINDS = frozenset({"run", "ran", "mark", "outcome", "forecast", "exchange", "plan", "order"})
START = (10, 0)   # New York time. Half an hour after the open, prices have settled.
RETRY = 1800      # Seconds between tries on the same day
TRIES = 3         # For the AI and for scoring. Then the plan follows the plain mix. This also protects EODHD's 20 requests a day.
STATES = ("done", "retry", "stopped")
STEPS = ("prices", "scores", "evidence", "ai", "plan", "orders")
RESULTS = ("done", "failed", "skipped")


def quiet(now) -> bool:
    """The weather study checks its sources at 10 and 40 past. Start nothing heavy just before or during that."""
    return 5 <= now // 60 % 60 <= 14 or 35 <= now // 60 % 60 <= 44


def ready(now) -> bool:
    return market.is_open(now) and now >= market.stamp(market.latest(now), START)


def kind(day) -> str:
    return "week" if market.weekly(day) == day else "day"


class Runs:
    """The saved history of the job, rebuilt from the records."""
    def __init__(self):
        self.on, self.rows, self.missed, self.turn = False, {}, [], None

    def switch(self, on, now):
        self.on, self.turn = on, (self.turn or market.next_weekly(now)) if on else None

    def of(self, day) -> list:
        return [r for r in self.rows.values() if r["day"] == str(day)]

    def done(self, day) -> bool:
        return any(r["state"] == "done" for r in self.of(day))

    def begin(self, seq, now, day):
        for r in self.rows.values():
            if r["state"] == "running":
                r["state"] = "halfway"  # Oracle closed in the middle. This run picks up what is left.
        self.rows[seq] = {"id": seq, "day": day, "kind": kind(market.latest(now)), "started": now, "ended": None,
                          "state": "running", "steps": [], "plan": None}

    def end(self, now, d):
        self.rows[d["run"]].update(state=d["state"], steps=d["steps"], plan=d["plan"], ended=now)

    def pass_weeks(self, now, stopped):
        """Note every week whose day closed without a finished run. It is never filled in."""
        while self.turn and market.stamp(self.turn, market.closing(self.turn)) <= now:
            if not self.done(self.turn):
                self.missed.append({"day": str(self.turn), "why": "stopped" if stopped else "failed" if self.of(self.turn) else "closed"})
            self.turn = market.weekly(self.turn + timedelta(days=7))

    def due(self, now) -> bool:
        """Whether to start now. A day's work is finished once, however often Oracle is opened."""
        day = market.latest(now)
        if not self.on or not ready(now) or self.done(day):
            return False
        last = self.of(day)[-1:]
        return not last or last[0]["state"] != "retry" or now >= last[0]["ended"] + RETRY

    def ai_failures(self, day) -> int:
        return sum(any(name in ("evidence", "ai") and result == "failed" for name, result, _ in r["steps"]) for r in self.of(day))

    def status(self, now) -> dict:
        day = market.next_weekly(now)
        if self.done(day):
            day = market.weekly(day + timedelta(days=7))
        return {"on": self.on, "next": str(day), "missed": self.missed[::-1], "runs": list(self.rows.values())[:-101:-1]}


class Job:
    """One thread. It wakes a few times a minute and starts the day's work when it is due."""
    WAKE = 15
    _copy_wait, _sender = 0, None

    def __init__(self, desk, tell=lambda count: None, warn=lambda kind: None):
        self.desk, self.tell, self.warn = desk, tell, warn
        self._wait, self._failures, self._looked = 0, ("", 0), None
        self._stop, self._thread = threading.Event(), None
        self.gate = threading.Lock()  # Held while it works, and by an update that closes Oracle

    def start(self):
        self._thread = threading.Thread(target=self._loop, name="oracle-weekly", daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            for work in (self.tick, self.copy):
                try:
                    with self.gate:
                        if self._stop.is_set():
                            return
                        work()
                except Exception as problem:  # Say what kind, never the details, and try again at a later wake.
                    print(f"Oracle's weekly work was interrupted ({type(problem).__name__}).", file=sys.stderr)

    def copy(self) -> bool:
        """Keep a checked copy of the record. It only looks every half hour, also while the market is closed."""
        desk = self.desk
        now = desk.now()
        if now < self._copy_wait or quiet(now) or not self.desk.path.exists():
            return False
        self._copy_wait = now + RETRY
        try:
            return desk.job_copy()
        finally:
            self._send()

    def _send(self):
        """The second copy has its own thread, because a share that is gone can hang for a long time."""
        if self._sender is None or not self._sender.is_alive():
            self._sender = threading.Thread(target=self.desk.job_second, name="oracle-second-copy", daemon=True)
            self._sender.start()

    def tick(self) -> bool:
        now = self.desk.now()
        if now < self._wait or not self.desk.path.exists():
            return False
        try:
            self._look_back(now)
            return self._work(now)
        except Exception:
            # Something unexpected. Without a pause it would start over at every wake.
            if not self._stop.is_set():
                self._wait = self.desk.now() + RETRY  # From the failure, not from the start of a slow try.
                self._failed()
            raise

    def _look_back(self, now):
        """Once the asking day has closed, tell the owner if the week was missed."""
        day = market.weekly(market.latest(now))
        if self._looked == day or now < market.stamp(day, market.closing(day)):
            return
        book = self.desk._read()
        book.pass_weeks(now)
        self._looked = day
        if any(m["day"] == str(day) and m["why"] != "stopped" for m in book.job.missed):
            self._warn("missed", str(day))

    def _failed(self):
        """One note a day: after the second failed try, or the first if no try is left. One failure often fixes itself."""
        now = self.desk.now()
        day = str(market.latest(now))
        self._failures = (day, self._failures[1] + 1 if self._failures[0] == day else 1)
        last = now + RETRY >= market.next_close(now)
        if self._failures[1] == 2 or self._failures[1] == 1 and last:
            self._warn("failed", day)

    def _warn(self, kind, day):
        """Show a note once for that day, also when Oracle is closed and opened again. The file holds only dates."""
        path = self.desk.path.with_name("managed-notes.json")
        try:
            told = json.loads(path.read_text(encoding="utf-8"))
            told = told if isinstance(told, dict) else {}
        except (OSError, ValueError):
            told = {}
        if told.get(kind) == day:
            return
        self.warn(kind)
        try:
            path.write_text(json.dumps({**told, kind: day}), encoding="utf-8")
        except OSError:
            pass  # At worst the same note appears again.

    def _work(self, now) -> bool:
        if not ready(now) or quiet(now):
            return False
        book = self.desk._read()
        if book.setup is None or book.stopped or not book.job.due(now):
            return False
        try:
            self._run(str(market.latest(now)))
        finally:
            self.desk.live = None
        if self.desk._read().job.of(market.latest(now))[-1]["state"] == "retry":
            self._failed()
        return True

    def _show(self, step, detail=""):
        self.desk.live = {"step": step, "detail": detail}

    def _halted(self) -> bool:
        """The owner's stop, or turning the job off, ends the work at the next step."""
        book = self.desk._read()
        return book.stopped or not book.job.on or not market.is_open(self.desk.now())

    def _run(self, day):
        desk, steps = self.desk, []
        self._show("prices")
        run = desk.job_begin(day)

        def note(step, result, words=""):
            steps.append([step, result, words])

        def end(state):
            desk.job_end(run, state, steps)

        try:
            scored, problem = desk.job_check()
        except ValueError as failed:
            note("prices", "failed", str(failed))
            return end("stopped" if self._halted() else "retry")
        note("prices", "done")
        note("scores", "failed" if problem else "done", problem or str(scored))
        if kind(market.latest(desk.now())) == "day":
            return end("retry" if problem and len(desk._read().job.of(day)) < TRIES else "done")
        if self._halted():
            return end("stopped")

        failed = self._ask(note)
        if self._halted():
            return end("stopped")
        now, last = desk.now(), market.next_close(desk.now())
        if failed and desk._read().job.ai_failures(day) + 1 < TRIES and now + RETRY < last:
            return end("retry")
        self._show("plan")
        try:
            count = desk.job_plan(run, steps, plain=steps[-1][:2] != ["ai", "done"])
        except ValueError as problem:
            note("plan", "failed", str(problem))
            return end("stopped" if self._halted() else "retry")
        if count:
            self.tell(count)

    def _ask(self, note) -> bool:
        """Load the evidence and ask about each fund not asked yet. True if something failed."""
        desk = self.desk
        book = desk._read()
        if not book.ai or not book.tests:
            note("evidence", "skipped")
            note("ai", "skipped", "The AI is off." if not book.ai else "The AI's test is not locked.")
            return False
        funds = desk.to_ask(book)
        self._show("evidence")
        try:
            if funds:
                desk.job_evidence(funds)
        except ValueError as failed:
            note("evidence", "failed", str(failed))
            return True
        note("evidence", "done")
        for fund in funds:
            while quiet(desk.now()):
                self._show("ai", "wait")
                if self._stop.wait(self.WAKE):
                    raise RuntimeError("Oracle is closing.")
            if self._halted():
                return False
            self._show("ai", fund)
            try:
                desk.job_forecast(fund)
            except ValueError as failed:
                note("ai", "failed", str(failed))
                return True
        note("ai", "done")
        return False
