"""Annual figures and filing events that can hint at expansion or retreat.

For reading, never evidence. Pure functions with no network or storage.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import json
import math
import re

import filings

FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{}.json"
MAX_BYTES = 40 * 1024 * 1024
ANNUAL = {"10-K", "10-K/A", "10-KT", "10-KT/A"}
YEAR = range(350, 381)     # Days in a full fiscal year, including 52 and 53 week years
MAX_EVENTS = 12            # Shown per group
WINDOW = 365               # Days of filings to group
# Expansion is only a hint, so the line between the two hints is a plain, stated choice.
ABOVE = Decimal("1.2")

# Each measure lists the accepted tags in order. A tuple of several tags is added up and
# needs all of them. The label says what the figure covers when tags differ in scope.
SPAN, POINT = "span", "point"
MEASURES = (
    ("revenue", SPAN, (
        (("Revenues",), ""),
        (("RevenueFromContractWithCustomerExcludingAssessedTax",), "From customer contracts"),
        (("RevenueFromContractWithCustomerIncludingAssessedTax",), "From customer contracts, with sales taxes"),
        (("SalesRevenueNet",), ""),
        (("RevenuesNetOfInterestExpense",), "After interest expense"))),
    ("capital", SPAN, (
        (("PaymentsToAcquirePropertyPlantAndEquipment",), "Property and equipment"),
        (("PaymentsToAcquireProductiveAssets",), "Property, equipment and other productive assets"))),
    ("depreciation", SPAN, (
        (("Depreciation",), "Property and equipment only"),
        (("DepreciationDepletionAndAmortization",), "Includes amortization"),
        (("DepreciationAndAmortization",), "Includes amortization"),
        (("DepreciationAmortizationAndAccretionNet",), "Includes amortization and accretion"))),
    ("operatingLeases", SPAN, (
        (("RightOfUseAssetObtainedInExchangeForOperatingLeaseLiability",), ""),)),
    ("financeLeases", SPAN, (
        (("RightOfUseAssetObtainedInExchangeForFinanceLeaseLiability",), ""),
        (("CapitalLeaseObligationsIncurred",), "Older capital lease rules"))),
    ("commitments", POINT, (
        (("PurchaseObligation",), ""),
        (("UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount",), "Unconditional commitments only"))),
    ("debt", POINT, (
        (("DebtLongtermAndShorttermCombinedAmount",), "Long and short term"),
        (("DebtAndCapitalLeaseObligations",), "Debt and finance leases"),
        (("LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",),
         "Long-term debt and finance leases. Leaves out other short-term borrowing"),
        (("LongTermDebt",), "Long-term debt. Leaves out other short-term borrowing"),
        (("LongTermDebtNoncurrent", "LongTermDebtCurrent"), "Long-term debt. Leaves out other short-term borrowing"),
        (("LongTermDebtNoncurrent",), "Leaves out debt due within a year"))),
    ("cash", POINT, (
        (("CashAndCashEquivalentsAtCarryingValue",), ""),
        (("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",), "Includes restricted cash"))),
)

GROUPS = (
    ("leadership", "Leadership", {"5.02"}, set()),
    ("deals", "Deals", {"1.01", "2.01"}, {"S-4", "425"}),
    ("money", "Money raised", {"2.03", "3.02"}, {"S-1", "S-3", "S-3ASR", "424B5"}),
    ("retreat", "Pulling back", {"1.02", "2.05", "2.06"}, set()),
)


def _decode(raw: bytes) -> dict:
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Empty or oversized company facts")

    def invalid(_: str):
        raise ValueError("Invalid JSON constant")

    found = json.loads(raw.decode("utf-8-sig"), parse_constant=invalid)
    if type(found) is not dict:
        raise ValueError("Expected company facts")
    return found


def _first_filed(concepts: dict, tag: str) -> dict:
    """The figure each annual report gave first for a period, keyed by (start, end)."""
    rows = concepts.get(tag, {}).get("units", {}).get("USD", [])
    kept: dict[tuple, dict] = {}
    for row in rows:
        if row["form"] not in ANNUAL:
            continue
        value = row["val"]
        end, start = filings.calendar_day(row["end"]), row.get("start")
        start = filings.calendar_day(start) if start is not None else None
        filed, accession = filings.calendar_day(row["filed"]), row["accn"]
        if (type(value) not in (int, float) or not math.isfinite(value) or abs(value) >= 2**53
                or type(accession) is not str or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", accession)):
            raise ValueError("Invalid company fact")
        # Filers sometimes tag an impossible date. Skip that figure, not the whole company.
        if filed < end or (start is not None and start >= end):
            continue
        entry = {"value": value, "accession": accession, "order": (filed, accession), "values": {value}}
        found = kept.get((start, end))
        if found is None or entry["order"] < found["order"]:
            entry["values"] |= found["values"] if found else set()
            kept[start, end] = entry
        else:
            if entry["order"] == found["order"] and value != found["value"]:
                found["conflict"] = True
            found["values"].add(value)
    return kept


def _figure(found: list[dict], cik: str) -> dict:
    latest = max(found, key=lambda entry: entry["order"])
    folder = f"{filings.ARCHIVE}{int(cik)}/{latest['accession'].replace('-', '')}/"
    return {"value": sum(entry["value"] for entry in found),
            "url": f"{folder}{latest['accession']}-index.html", "filed": latest["order"][0].isoformat(),
            "restated": any(len(entry["values"]) > 1 for entry in found)}


def _ratio(capital, depreciation):
    if not capital or not depreciation or depreciation["value"] <= 0:
        return None
    return Decimal(str(capital["value"])) / Decimal(str(depreciation["value"]))


def numbers(raw: bytes, cik: str, today: date) -> dict:
    """Two fiscal years, each as first filed. A figure no accepted tag covers stays missing."""
    source = _decode(raw)
    if filings.cik10(source["cik"]) != cik:
        raise ValueError("Company facts belong to another company")
    concepts = source["facts"].get("us-gaap", {})
    tags = {tag for _, _, options in MEASURES for group, _ in options for tag in group}
    facts = {tag: _first_filed(concepts, tag) for tag in tags}

    # The latest full year, chosen from the figures themselves. Fiscal labels in the feed describe
    # the filing, not the period, so they are not used.
    support: dict[tuple, int] = {}
    for _, kind, options in MEASURES:
        if kind == SPAN:
            for tag in {tag for group, _ in options for tag in group}:
                for start, end in facts[tag]:
                    if start and (end - start).days + 1 in YEAR and end <= today:
                        support[start, end] = support.get((start, end), 0) + 1
    if not support:
        return {"periods": [], "rows": [], "old": False}
    now = max(support, key=lambda span: (span[1], support[span], span[0]))
    before = max((span for span in support if span[1] == now[0] - timedelta(days=1)),
                 key=lambda span: (support[span], span[0]), default=None)
    periods = [now] + ([before] if before else [])

    def look(option: tuple, kind: str, span: tuple):
        found = [facts[tag].get(span if kind == SPAN else (None, span[1])) for tag in option]
        if any(entry is None or entry.get("conflict") for entry in found):
            return None
        return _figure(found, cik)

    rows, chosen = [], {}
    for key, kind, options in MEASURES:
        tried = [(label, group, [look(group, kind, span) for span in periods]) for group, label in options]
        # Prefer one definition for both years, then the first that covers the latest year.
        pick = (next((item for item in tried if len(periods) == 2 and all(item[2])), None)
                or next((item for item in tried if item[2][0]), None)
                or next((item for item in tried if any(item[2])), None))
        years = list(pick[2]) if pick else [None] * len(periods)
        note = pick[0] if pick else ""
        if key not in ("cash",) and any(year and year["value"] < 0 for year in years):
            years = [None if year and year["value"] < 0 else year for year in years]
            note = "A negative figure was reported, so it is not shown"
        chosen[key] = years
        rows.append({"key": key, "note": note, "tags": list(pick[1]) if pick else [],
                     "years": years + [None] * (2 - len(years))})
    ratios = [_ratio(*pair) for pair in zip(chosen["capital"], chosen["depreciation"])]
    hint = "" if ratios[0] is None else "above" if ratios[0] >= ABOVE else "near"
    return {"periods": [{"start": span[0].isoformat(), "end": span[1].isoformat()} for span in periods],
            "rows": rows, "hint": hint, "old": (today - now[1]).days > 550,
            "ratios": [None if ratio is None else str(ratio.quantize(Decimal("0.01"), ROUND_HALF_UP))
                       for ratio in ratios] + [None] * (2 - len(ratios))}


def events(rows: list[dict], labels: dict, today: date) -> dict:
    """Group a year of filings, newest first. A filing can belong to several groups."""
    since = today - timedelta(days=WINDOW)
    groups = []
    for key, name, items, forms in GROUPS:
        found = []
        for row in rows:
            form = row["form"].removesuffix("/A")
            codes = [code for code in re.findall(r"[0-9]\.[0-9]{2}", row["items"]) if code in items] if form == "8-K" else []
            if filings.instant(row["acceptedUTC"]).date() >= since and (codes or form in forms):
                found.append({"form": row["form"], "accepted": row["acceptedUTC"], "url": row["indexUrl"],
                              "items": [[code, labels[code]] for code in dict.fromkeys(codes)]})
        groups.append({"key": key, "name": name, "rows": found[:MAX_EVENTS], "hidden": max(0, len(found) - MAX_EVENTS)})
    return {"since": since.isoformat(), "groups": groups}
