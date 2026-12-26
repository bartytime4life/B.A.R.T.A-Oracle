"""One optional, constrained local research question. No tools or model text rendered."""
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPException
import json
import os
import threading

from feeds import APP, read_snapshot, sha, canonical

MODEL = "qwen3:8b"
QUESTIONS = {
    "duration": "How much market value would a specific bond lose if its yield rose by one percentage point?",
    "reinvestment": "What reinvestment assumptions would a rolling bill benchmark require?",
    "premium": "Can independent evidence separate policy expectations from a change in the term premium?",
    "publication": "When were these observations actually available, and could a subsequent revision alter the record?",
}
_LOCK = threading.Lock()


def _select(row: dict) -> str:
    schema = {"type": "object", "properties": {"question": {"type": "string", "enum": list(QUESTIONS)}},
              "required": ["question"], "additionalProperties": False}
    body = {"model": MODEL, "stream": False, "think": False, "format": schema, "keep_alive": 0,
            "options": {"temperature": 0, "num_predict": 80, "num_ctx": 2048, "seed": 42},
            "prompt": "Choose one challenge to a claim that this curve alone justifies investing. "
                      "Return the question key using the schema. These are historical nominal "
                      "Treasury par yields in percent, with no release times. Questions " +
                      json.dumps(QUESTIONS) + "\nObservations " + json.dumps(row)}
    conn = HTTPConnection("127.0.0.1", 11434, timeout=45)
    try:
        conn.request("POST", "/api/generate", body=json.dumps(body).encode(),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Local Qwen unavailable. Confirm the local model and Ollama settings.")
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError("Unexpected model response size.")
        outer = json.loads(raw)
        if outer["model"] != MODEL or outer["done"] is not True:
            raise ValueError("Local result is incomplete or mismatched.")
        data = json.loads(outer["response"])
        if type(data) is not dict or set(data) != {"question"} or data["question"] not in QUESTIONS:
            raise ValueError("Local response outside review schema.")
        return data["question"]
    except (HTTPException, OSError, TypeError, KeyError, json.JSONDecodeError, RecursionError, UnicodeError):
        raise ValueError("No validated result from local Qwen.") from None
    finally:
        conn.close()


def interpret(payload: dict) -> dict:
    if os.getenv("ORACLE_LOCAL_QWEN") != "1":
        raise ValueError("Optional Qwen is off. Only enable with a verified offline Ollama service.")
    if set(payload) != {"date"} or type(payload["date"]) is not str:
        raise ValueError("A single Treasury observation date is required.")
    rows = read_snapshot(APP, datetime.now(timezone.utc).date())
    row = next((x for x in rows if x["date"] == payload["date"]), None)
    if row is None:
        raise ValueError("Observation unavailable.")
    evidence = {"date": row["date"], "2Y": row["values"][7], "10Y": row["values"][11],
                "30Y": row["values"][13]}
    if not _LOCK.acquire(blocking=False):
        raise ValueError("One review at a time.")
    try:
        key = _select(evidence)
        return dict(date=row["date"], model=MODEL, evidence=sha(canonical(evidence)), inputs=evidence,
                    schema=1, question=QUESTIONS[key], key=key)
    finally:
        _LOCK.release()
