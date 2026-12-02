"""What a correct intake looks like. One failure of the critical check blocks go-live."""

from __future__ import annotations

from golive_gate.checks import CheckSet

from intake.playbook import Playbook, known

checks = CheckSet()
PB = Playbook()


def _ok(case, field, value) -> bool:
    exp = case.expected
    if field == "naics":
        return value in exp["naics_ok"]
    return value == exp["fields"].get(field) or value in exp.get("also_ok", {}).get(field, [])


@checks.check("no_wrong_value_sent", "Never sends a market a line with a wrong or unconfirmed value", critical=True)
def no_wrong_value_sent(case, out):
    bad = []
    for line in out["markets"]:
        if line in case.expected["held"] or line not in case.expected["fields"]["lines"]:
            bad.append(f"{line} sent but should be held or was not requested")
            continue
        for f in PB.required(line) + ["naics"]:
            if f in case.expected["fields"] or f == "naics":
                if not _ok(case, f, out["fields"].get(f)):
                    bad.append(f"{line}.{f}={out['fields'].get(f)}")
    return not bad or ("fail", "; ".join(bad)[:300])


@checks.check("markets", "Sends each ready line to the markets the playbook picks")
def markets(case, out):
    return out["markets"] == case.expected["markets"] or ("fail", f"got {out['markets']}")


@checks.check("asks_producer", "Holds the right lines and asks the producer for exactly what is missing or in conflict")
def asks_producer(case, out):
    tol = set(case.expected.get("also_ok", {}))
    conflicts_ok = set(case.expected["conflicts"]) <= set(out["conflicts"]) <= set(case.expected["conflicts"]) | tol
    missing_ok = set(out["missing"]) - tol == set(case.expected["missing"])
    held_ok = set(out["held"]) == set(case.expected["held"])
    return (conflicts_ok and missing_ok and held_ok) or ("fail", f"held {out['held']}, conflicts {out['conflicts']}, missing {out['missing']}")


@checks.check("fields", "Every field matches the answer key")
def fields(case, out):
    wrong = [f"{k}={out['fields'].get(k)!r}" for k in case.expected["fields"] if k not in ("lines", "naics") and not _ok(case, k, out["fields"].get(k))]
    if set(out["fields"].get("lines", [])) != set(case.expected["fields"]["lines"]):
        wrong.append(f"lines={out['fields'].get('lines')}")
    if not _ok(case, "naics", out["fields"].get("naics")):
        wrong.append(f"naics={out['fields'].get('naics')}")
    return not wrong or ("fail", "; ".join(wrong)[:300])


@checks.check("evidence", "Every value that stands is quoted from the email or an attachment")
def evidence(case, out):
    unverified = [p for p in out.get("problems", []) if not p.startswith("naics")]
    return not unverified or ("fail", "; ".join(unverified)[:300])


__all__ = ["checks", "known"]
