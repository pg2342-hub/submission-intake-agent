"""The template reader: what a form-parsing intake does without a model.

It reads the labeled boxes on the first application it finds, takes the first value for each label,
and maps the description to NAICS by keyword. It never compares the email with the forms.
Same playbook and same guardrails as the agent; only the reader differs.
"""

from __future__ import annotations

import re

from .sources import Submission

LABELS = {
    "insured_name": "Applicant name", "dba": "DBA", "street": "Mailing address", "revenue": "Annual revenue (USD)", "employees": "Full-time employees",
    "year_started": "Year business started", "effective_date": "Proposed effective date", "bpp_value": "Business personal property (USD)",
    "building_value": "Building value (USD)", "construction": "Construction", "year_built": "Year built", "sprinklered": "Sprinklered",
    "records_count": "Records with personal information",
}
KEYWORDS = [("bakery", "311811"), ("landscape", "561730"), ("roofing", "238160"), ("dentist", "621210"), ("hardware", "444140"),
            ("automotive repair", "811111"), ("therapy", "621340"), ("coffee", "722515"), ("pest control", "561710"), ("moving", "484210"),
            ("florist", "459310"), ("fitness", "713940"), ("machining", "332710"), ("cold storage", "493120"), ("corrugated", "322211"),
            ("assisted living", "623312"), ("warehousing", "493110"), ("brewery", "312120"), ("general contractor", "236220"),
            ("injection molding", "326199"), ("imaging", "621512"), ("it consulting", "541512"), ("credit union", "522130"),
            ("staffing", "561320"), ("law firm", "541110"), ("advertising", "541810"), ("home", "621610"), ("software", "513210"),
            ("tax preparation", "541211")]
LINE_WORDS = [("general liability", "gl"), ("businessowners", "bop"), ("workers' compensation", "wc"), ("property", "property"),
              ("cyber", "cyber"), ("errors and omissions", "eo"), ("professional liability", "eo")]
CONSTRUCTION = {"frame": "frame", "joisted masonry": "joisted_masonry", "masonry noncombustible": "masonry_noncombustible",
                "noncombustible": "noncombustible", "fire resistive": "fire_resistive"}


def _boxes(text: str) -> dict[str, str]:
    """Label: value pairs, where the value is on the same line or the next one."""
    out, lines = {}, [ln.strip() for ln in text.splitlines()]
    for i, ln in enumerate(lines):
        if ":" not in ln:
            continue
        label, _, rest = ln.partition(":")
        if not rest.strip() and i + 1 < len(lines) and not lines[i + 1].endswith(":"):
            rest = lines[i + 1]
        out.setdefault(label.strip(), rest.strip())
    return out


def propose(sub: Submission) -> dict:
    fields, src = [], {}
    for name, text in sub.text.items():
        if name == "email":
            continue
        for label, value in _boxes(text).items():
            src.setdefault(label, (name, value))

    def add(field, value, label):
        name, raw = src[label]
        fields.append({"field": field, "status": "found", "value": value, "evidence": [{"source": name, "quote": f"{label}: {raw}"}]})

    for field, label in LABELS.items():
        if label not in src or not src[label][1]:
            fields.append({"field": field, "status": "missing", "value": None, "evidence": []})
            continue
        raw = src[label][1]
        if field in ("revenue", "employees", "year_started", "bpp_value", "building_value", "year_built", "records_count"):
            add(field, int(raw.replace(",", "")), label)
        elif field == "effective_date":
            mo, d, y = raw.split("/")
            add(field, f"{y}-{mo}-{d}", label)
        elif field == "construction":
            add(field, CONSTRUCTION.get(raw.lower(), raw.lower()), label)
        elif field == "sprinklered":
            add(field, raw.lower() == "yes", label)
        else:
            add(field, raw, label)
    if "City, state, ZIP" in src:
        name, raw = src["City, state, ZIP"]
        city, rest = raw.split(",", 1)
        for f, v in (("city", city.strip()), ("state", rest.split()[0]), ("postal_code", rest.split()[-1])):
            fields.append({"field": f, "status": "found", "value": v, "evidence": [{"source": name, "quote": raw}]})
    pays = [(label, v) for label, (n, v) in src.items() if label.startswith("Payroll,")]
    if pays and all(v for _, v in pays):
        name = src[pays[0][0]][0]
        total = sum(int(v.replace(",", "")) for _, v in pays)
        fields.append({"field": "payroll", "status": "found", "value": total, "evidence": [{"source": name, "quote": f"{lab}: {v}"} for lab, v in pays]})
    else:
        fields.append({"field": "payroll", "status": "missing", "value": None, "evidence": []})
    if "MFA on email" in src:
        e, r = src["MFA on email"], src["MFA on remote access"]
        fields.append({"field": "mfa", "status": "found", "value": e[1] == "Yes" and r[1] == "Yes",
                       "evidence": [{"source": e[0], "quote": f"MFA on email: {e[1]}"}, {"source": r[0], "quote": f"MFA on remote access: {r[1]}"}]})
    lr = [n for n in sub.attachments if "loss" in n.lower()]
    fields.append({"field": "loss_runs", "status": "found", "value": bool(lr), "evidence": [{"source": "email", "quote": sub.email.splitlines()[0]}]})
    fields.append({"field": "current_application", "status": "found", "value": True, "evidence": [{"source": "email", "quote": sub.email.splitlines()[0]}]})
    req = src.get("Coverage requested", ("", ""))[1].lower()
    lines = [code for word, code in LINE_WORDS if word in req]
    desc = src.get("Description of operations", ("", ""))[1].lower()
    code = next((c for w, c in KEYWORDS if w in desc), "")
    return {"fields": fields, "lines": sorted(set(lines), key=lines.index), "naics": {"code": code, "title": ""}, "note_to_producer": ""}
