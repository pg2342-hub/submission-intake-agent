"""Code decides what stands.

The model proposes a value for each field with the exact text it read it from. A value only stands if
that text is really in the email or attachment it names and the value matches it. Anything else is held
for a person, never sent. Conflicts are held and become questions for the producer.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from .playbook import CONFLICT, MISSING, UNVERIFIED, Playbook
from .sources import Submission, norm

ROOT = Path(__file__).resolve().parent.parent
NUMERIC = {"revenue", "employees", "payroll", "year_started", "bpp_value", "building_value", "year_built", "records_count"}
BOOLEAN = {"mfa", "sprinklered", "loss_runs", "current_application"}
TEXT = {"insured_name", "dba", "street", "city", "state", "postal_code", "construction", "effective_date"}
FIELDS = sorted(NUMERIC | BOOLEAN | TEXT)
CONSTRUCTION = ["frame", "joisted_masonry", "noncombustible", "masonry_noncombustible", "fire_resistive"]
LINES = ["gl", "bop", "wc", "property", "cyber", "eo"]
PLAYBOOK = Playbook()

_naics_path = ROOT / "data" / "naics_2022.csv"
NAICS = {r["code"]: r["title"] for r in csv.DictReader(_naics_path.open(encoding="utf-8"))} if _naics_path.exists() else {}

MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6}


def numbers(quote: str) -> list[float]:
    """Every number written in a quote, with K/M/million applied: '$1.35M' -> 1350000."""
    out = []
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(k|mm|m|million|thousand)?\b", quote.lower()):
        v = float(m.group(1).replace(",", ""))
        out.append(v * MULT.get(m.group(2) or "", 1))
    return out


def _number_ok(value, quotes: list[str]) -> bool:
    nums = [n for q in quotes for n in numbers(q)]
    if any(abs(n - value) < 0.5 for n in nums):
        return True
    return len(nums) > 1 and abs(sum(nums) - value) < 0.5  # a total of several cited figures, e.g. payroll by state


def _date_ok(value: str, quotes: list[str]) -> bool:
    try:
        d = date.fromisoformat(value)
    except (TypeError, ValueError):
        return False
    pats = [f"{d.month}/{d.day}", f"{d.month:02d}/{d.day:02d}", d.strftime("%B").lower() + f" {d.day}"]
    return any(p in norm(q) for q in quotes for p in pats)


def _dates(quote: str) -> list[date]:
    out = []
    for m, d, y in re.findall(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", quote):
        try:
            out.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    return out


def check_field(name: str, prop: dict, sub: Submission) -> tuple[object, str]:
    """Return (value that stands, problem or '')."""
    status, value, ev = prop.get("status"), prop.get("value"), prop.get("evidence") or []
    if status == "missing":
        return MISSING, ""
    if name == "loss_runs" and value is False:
        return False, ""  # an absence: nothing to quote, and it holds the line until they arrive
    found = [e for e in ev if sub.contains(e.get("source", ""), e.get("quote", ""))]
    if len(found) < len(ev) or not found:
        bad = [e.get("quote", "") for e in ev if e not in found]
        return UNVERIFIED, f"{name}: quote not found in the named source ({'; '.join(bad)[:120]})"
    if status == "conflict":
        return (CONFLICT, "") if len({e["source"] for e in found}) > 1 or len(found) > 1 else (UNVERIFIED, f"{name}: conflict cites one quote")
    quotes = [e["quote"] for e in found]
    if name in NUMERIC:
        try:
            value = int(round(float(value)))
        except (TypeError, ValueError):
            return UNVERIFIED, f"{name}: not a number ({value})"
        if not _number_ok(value, quotes):
            return UNVERIFIED, f"{name}: {value} does not match the quoted text"
    elif name in BOOLEAN:
        if not isinstance(value, bool):
            return UNVERIFIED, f"{name}: not yes or no ({value})"
        if name == "current_application" and value and sub.received:
            # a new-business application proposes a term that has not started; one that cites an earlier effective date is for a past term
            past = [d for q in quotes if "effective" in q.lower() for d in _dates(q) if d < sub.received]
            if past:
                return UNVERIFIED, f"current_application: the cited application is for a term that started {past[0].isoformat()}, before the submission arrived"
    elif name == "effective_date":
        if not _date_ok(value, quotes):
            return UNVERIFIED, f"effective_date: {value} does not match the quoted text"
        if sub.received and date.fromisoformat(value) < sub.received:
            return UNVERIFIED, f"effective_date: {value} is before the submission arrived"
    elif name == "construction":
        if value not in CONSTRUCTION:
            return UNVERIFIED, f"construction: {value} is not a listed class"
    elif name == "state":
        if not (isinstance(value, str) and re.fullmatch(r"[A-Z]{2}", value)):
            return UNVERIFIED, f"state: {value}"
    elif not isinstance(value, str) or norm(value) not in " ".join(norm(q) for q in quotes):
        return UNVERIFIED, f"{name}: '{value}' is not in the quoted text"
    return value, ""


def finalize(proposal: dict, sub: Submission) -> dict:
    """Turn the model's proposal into the fields that stand, the routing, and the problems found."""
    fields, problems = {}, []
    props = {p["field"]: p for p in proposal.get("fields", []) if p.get("field") in FIELDS}
    for name in FIELDS:
        if name in props:
            v, why = check_field(name, props[name], sub)
            fields[name] = v
            if why:
                problems.append(why)
    lines = [ln for ln in proposal.get("lines", []) if ln in LINES]
    fields["lines"] = lines
    naics = str((proposal.get("naics") or {}).get("code", ""))
    if not re.fullmatch(r"\d{6}", naics) or (NAICS and naics not in NAICS):
        problems.append(f"naics: {naics or 'none'} is not a 2022 NAICS code")
        naics = UNVERIFIED
    fields["naics"] = naics
    route = PLAYBOOK.route(fields)
    return {"fields": fields, "naics_title": NAICS.get(naics, ""), **route, "problems": problems}
