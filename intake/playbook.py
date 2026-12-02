"""The brokerage's placement playbook, applied in code.

Given the fields of one submission, decide which lines are ready, what to ask the producer for,
and which markets each ready line goes to. The model never picks markets; this does.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFLICT, MISSING, UNVERIFIED = "CONFLICT", "MISSING", "UNVERIFIED"
UNKNOWN = {CONFLICT, MISSING, UNVERIFIED, None, ""}


def known(v) -> bool:
    return not (isinstance(v, str) and v in UNKNOWN) and v is not None


class Playbook:
    def __init__(self, path: Path | None = None):
        self.cfg = yaml.safe_load((path or ROOT / "data" / "playbook.yml").read_text(encoding="utf-8"))
        self.markets = {m["id"]: m for m in self.cfg["markets"]}
        self.wholesale = self.cfg["wholesale"]

    def required(self, line: str) -> list[str]:
        return list(self.cfg["required"][line]) + ["current_application"]

    def fits(self, m: dict, line: str, f: dict) -> bool:
        if line not in m["lines"]:
            return False
        naics = str(f.get("naics") or "")
        if any(naics.startswith(p) for p in m.get("excluded_naics", [])):
            return False
        if m.get("only_naics") and not any(naics.startswith(p) for p in m["only_naics"]):
            return False
        if f.get("state") in m.get("excluded_states", []):
            return False
        if "max_revenue" in m:
            if not known(f.get("revenue")) or f["revenue"] > m["max_revenue"]:
                return False
        if m.get("requires_mfa") and f.get("mfa") is not True:
            return False
        for rule in m.get("rules", []):
            if "frame_max_building_value" in rule and f.get("construction") == "frame" and f.get("building_value", 0) > rule["frame_max_building_value"]:
                return False
            if "old_building_needs_sprinklers" in rule and f.get("year_built", 9999) < rule["old_building_needs_sprinklers"] and f.get("sprinklered") is not True:
                return False
        return True

    def route(self, fields: dict) -> dict:
        """Return held lines with what each is waiting for, the questions for the producer, and the markets per ready line."""
        f = dict(fields)
        f.setdefault("current_application", True)
        held, markets = {}, {}
        for line in f.get("lines", []):
            waiting = [k for k in self.required(line) if not known(f.get(k)) or f.get(k) is False and k in ("loss_runs", "current_application")]
            if waiting:
                held[line] = sorted(waiting)
                continue
            fit = [m["id"] for m in self.cfg["markets"] if self.fits(m, line, f)][: self.cfg["markets_per_line"]]
            markets[line] = fit or [self.wholesale["id"]]
        conflicts = sorted(k for k, v in f.items() if v == CONFLICT)
        missing = sorted({k for w in held.values() for k in w} - set(conflicts))
        return {"held": held, "markets": markets, "conflicts": conflicts, "missing": missing}
