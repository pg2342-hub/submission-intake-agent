"""Fill Herald applications from the fields that stand, using only parameter ids Herald publishes.

Every risk_parameter_id, coverage_parameter_id and product id here appears in Herald's published OpenAPI
spec (data/reference/HeraldAPI.v1.yaml). Payloads are validated against the spec's ApplicationWrite.v1
schema in tests/test_herald.py. Nothing is sent: real calls need Herald sandbox keys.

Herald classifies a business with an index entry tied to a 2017 NAICS code, looked up through
GET /classifications/naics_index_entries?naics_2017=<code>. The agent classifies in 2022 NAICS, so the
2022 code is translated with the Census concordance first, and the lookup is listed as the step that
needs a key.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from .playbook import known

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "data" / "reference" / "HeraldAPI.v1.yaml"

# Products from the published spec's examples. Lines without one (BOP, property, E&O) go by the market's email or portal.
PRODUCTS = {"gl": "prd_mc4r_herald_general_liability", "wc": "prd_u5x8_employers_workers_compensation", "cyber": "prd_0050_herald_cyber"}
EFFECTIVE = {"gl": "cvg_48oo_gl_effective_date", "wc": "cvg_48od_wc_effective_date", "cyber": "cvg_o3mw_cyb_effective_date"}
RISK = {
    "insured_name": "rsk_m4p9_insured_name",
    "state": "rsk_1rdc_home_state",
    "address": "rsk_tvm3_mailing_address",
    "employees": "rsk_k39d_number_of_employees",
    "revenue": "rsk_z1ja_total_gross_sales",
    "payroll": "rsk_a7he_total_payroll",
    "years": "rsk_4b4x_years_of_operation",
    "classification": "rsk_b3jm_2017_naics_index",
}
_xw = ROOT / "data" / "naics_2022_to_2017.csv"
CROSSWALK: dict[str, list[str]] = {}
if _xw.exists():
    for r in csv.DictReader(_xw.open(encoding="utf-8")):
        CROSSWALK.setdefault(r["naics_2022"], []).append(r["naics_2017"])


def naics_2017(code: str) -> list[str]:
    return sorted(set(CROSSWALK.get(code, [])))


def application(line: str, f: dict) -> dict:
    """One ApplicationWrite.v1 body for a ready line."""
    risk = [
        {"risk_parameter_id": RISK["insured_name"], "value": f["insured_name"]},
        {"risk_parameter_id": RISK["state"], "value": f["state"]},
        {"risk_parameter_id": RISK["address"], "value": {"line1": f["street"], "city": f["city"], "state": f["state"],
                                                          "postal_code": f["postal_code"], "country_code": "USA"}},
    ]
    if known(f.get("employees")):
        risk.append({"risk_parameter_id": RISK["employees"], "value": f["employees"]})
    if known(f.get("revenue")):
        risk.append({"risk_parameter_id": RISK["revenue"], "value": f["revenue"]})
    if line == "wc" and known(f.get("payroll")):
        risk.append({"risk_parameter_id": RISK["payroll"], "value": f["payroll"]})
    if known(f.get("year_started")) and known(f.get("effective_date")):
        risk.append({"risk_parameter_id": RISK["years"], "value": date.fromisoformat(f["effective_date"]).year - f["year_started"]})
    return {"products": [PRODUCTS[line]], "risk_values": risk,
            "coverage_values": [{"coverage_parameter_id": EFFECTIVE[line], "value": f["effective_date"]}]}


def applications(out: dict) -> dict:
    """Herald bodies for every ready line Herald has a published product for, plus the classification lookup to run."""
    f = out["fields"]
    apps = {line: application(line, f) for line in out["markets"] if line in PRODUCTS}
    codes = naics_2017(f.get("naics", "")) if known(f.get("naics")) else []
    lookup = {"naics_2022": f.get("naics"), "naics_2017": codes, "changed": bool(codes) and codes != [f.get("naics")],
              "request": f"GET /classifications/naics_index_entries?naics_2017={','.join(codes)}" if codes else "",
              "fills": RISK["classification"]}
    return {"applications": apps, "classification": lookup,
            "not_on_herald": sorted(line for line in out["markets"] if line not in PRODUCTS)}
