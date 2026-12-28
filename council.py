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


def _select(row: dict, choices=None) -> str:
    event = choices is not None
    choices = choices or QUESTIONS
    schema = {"type": "object", "properties": {"question": {"type": "string", "enum": list(choices)}},
              "required": ["question"], "additionalProperties": False}
    body = {"model": MODEL, "stream": False, "think": False, "format": schema, "keep_alive": 0,
            "options": {"temperature": 0, "num_predict": 80, "num_ctx": 2048, "seed": 42},
            "prompt": ("Choose the most important limitation of this public event estimate. "
                       "Return only one question key from the schema. " if event else
                      "Choose one challenge to a claim that this curve alone justifies investing. "
                      "Return the question key using the schema. These are historical nominal "
                      "Treasury par yields in percent, with no release times. Questions ") +
                      json.dumps(choices) + "\nObservations " + json.dumps(row)}
    conn = HTTPConnection("127.0.0.1", 11434, timeout=45)
    try:
        if event:
            conn.request("POST", "/api/show", body=json.dumps({"model":MODEL}).encode(),
                         headers={"Content-Type": "application/json"})
            status = conn.getresponse()
            info = json.loads(status.read(2097152))
            if (status.status != 200 or not isinstance(info,dict) or info.get("remote_host")
                    or info.get("remote_model") or not isinstance(info.get("details"),dict)
                    or info["details"].get("format")!="gguf" or info["details"].get("family")!="qwen3"):
                raise ValueError("A local Qwen model is required.")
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
        if type(data) is not dict or set(data) != {"question"} or data["question"] not in choices:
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

EVENT_LENSES = {
    "window": "How sensitive is the estimate to the choice of history?",
    "resolution": "Could a clock, correction or measurement definition change this result?",
    "validation": "What independent evidence is still missing?",
}


def event_review(payload):
    """Only a public family name crosses the local UI boundary. No free-form prompt."""
    if os.getenv("ORACLE_LOCAL_QWEN") != "1":
        raise ValueError("Optional local Qwen is off. The evidence review works offline.")
    if type(payload) is not dict or set(payload)!={"family"} or payload["family"] not in ("cpi","fed","nyc"):
        raise ValueError("Select a public event family.")
    if not _LOCK.acquire(blocking=False):
        raise ValueError("One review at a time.")
    try:
        from event_lab import release
        family = payload["family"]
        panel = release()[family]
        if panel is None:
            raise ValueError("Public evidence unavailable.")
        public = dict(family=family, counts=panel["odds"], verdict="ABSTAIN",
                      limitation={"fed":"Few decisions", "cpi":"First print versus revised rate",
                                  "nyc":"Daytime forecast versus daily maximum"}[family])
        key = _select(public, EVENT_LENSES)
        return dict(key=key, question=EVENT_LENSES[key], model=MODEL)
    finally:
        _LOCK.release()


FORWARD_QUESTIONS = {
    "threshold": "Which changed calls were near the threshold?",
    "bias": "Did a weather bias correction help every day?",
    "economics": "Did core inflation add reproducible information?",
    "next": "What evidence is needed before another review?",
}


def forward_review(payload):
    """Rank deterministic public explanations. Never send a journal event to a model."""
    if payload != {} or os.getenv("ORACLE_LOCAL_QWEN") != "1":
        raise ValueError("Optional local review is disabled or unavailable.")
    if not _LOCK.acquire(blocking=False):
        raise ValueError("One review at a time.")
    try:
        from forecast55 import release
        bundle = release()
        evidence = dict(changedCalls=len(bundle["disagreements"]),
                        fixes=sum(row["fixed"] for row in bundle["disagreements"]),
                        coreDeltas=[r["scores"]["core"]["delta"]["mean"] for r in bundle["cpi"]],
                        classification="Historical only",verdict="ABSTAIN")
        key = _select(evidence,FORWARD_QUESTIONS)
        return dict(key=key,question=FORWARD_QUESTIONS[key],model=MODEL,
                    fingerprint=sha(canonical(evidence)),design=bundle["design"])
    finally:
        _LOCK.release()
