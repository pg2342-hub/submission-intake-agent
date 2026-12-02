"""What the account manager approves: one draft per market, and one note back to the producer.

Nothing here sends anything. In the pilot, a person reviews each draft and sends it.
"""

from __future__ import annotations

from .playbook import Playbook, known

PB = Playbook()
LINE_NAMES = {"gl": "general liability", "bop": "businessowners", "wc": "workers' compensation", "property": "property",
              "cyber": "cyber", "eo": "errors and omissions"}
ASK = {"revenue": "annual revenue", "employees": "full-time employee count", "payroll": "payroll by state", "loss_runs": "three years of loss runs",
       "current_application": "a signed application for the coming term", "bpp_value": "business personal property value",
       "building_value": "a statement of values with the building value", "construction": "construction class", "year_built": "year built",
       "sprinklered": "whether the building is sprinklered", "records_count": "the number of records with personal information",
       "mfa": "whether MFA is on both email and remote access", "naics": "a clearer description of operations",
       "year_started": "the year the business started", "state": "the mailing address", "insured_name": "the insured's legal name"}


def _money(v) -> str:
    return f"${v:,.0f}" if known(v) else "not given"


def market_drafts(out: dict) -> list[dict]:
    f = out["fields"]
    drafts = []
    for line, ids in out["markets"].items():
        for mid in ids:
            m = PB.markets.get(mid, PB.wholesale)
            body = (f"New {LINE_NAMES[line]} submission: {f.get('insured_name')}, {f.get('city')}, {f.get('state')}. "
                    f"NAICS {f.get('naics')} {out.get('naics_title', '')}. Revenue {_money(f.get('revenue'))}. "
                    f"Requested effective date {f.get('effective_date')}. Application attached.")
            drafts.append({"line": line, "market": m["name"], "channel": m["channel"], "body": body})
    return drafts


def producer_note(out: dict) -> str:
    asks = [ASK.get(k, k) for k in out["conflicts"]] + [ASK.get(k, k) for k in out["missing"]]
    if not asks:
        return "Everything is in. Drafts are ready for review."
    held = ", ".join(LINE_NAMES[x] for x in out["held"])
    conf = f" The sources disagree on {', '.join(ASK.get(k, k) for k in out['conflicts'])}; please confirm." if out["conflicts"] else ""
    miss = f" Still needed: {', '.join(ASK.get(k, k) for k in out['missing'])}." if out["missing"] else ""
    return f"Holding {held} until we hear back.{conf}{miss}"
