"""Fetch the public reference data the build checks against.

- Herald's published OpenAPI spec (bundled), from the link in Herald's API reference.
- The 2022 NAICS six-digit codes, from the US Census Bureau.
Also records whether the documented mock server answers.
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from datetime import date
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "data" / "reference"
SPEC = "https://stoplight.io/api/v1/projects/heraldapi/heraldapi/nodes/reference/HeraldAPI.v1.yaml?deref=optimizedBundle"
MOCK = "https://stoplight.io/mocks/heraldapi/heraldapi/7897565"
NAICS = "https://www.census.gov/naics/2022NAICS/6-digit_2022_Codes.xlsx"
CROSSWALK = "https://www.census.gov/naics/concordances/2022_to_2017_NAICS.xlsx"


def get(url: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "submission-intake-agent"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main() -> None:
    REF.mkdir(parents=True, exist_ok=True)
    status, body = get(SPEC)
    assert status == 200, f"spec: HTTP {status}"
    (REF / "HeraldAPI.v1.yaml").write_bytes(body)
    probes = {}
    for path in ["/products", "/classifications/naics_index_entries?naics_2017_6_digit=311811", "/risk_parameters"]:
        s, b = get(MOCK + path)
        probes[path] = {"status": s, "body": b[:300].decode("utf-8", "replace")}
    (REF / "mock_server_probe.json").write_text(json.dumps({"checked": str(date.today()), "base": MOCK, "probes": probes}, indent=2))
    status, body = get(NAICS)
    assert status == 200, f"naics: HTTP {status}"
    ws = openpyxl.load_workbook(io.BytesIO(body), read_only=True).active
    rows = [(str(r[0]).strip(), str(r[1]).strip()) for r in ws.iter_rows(values_only=True) if r[0] and str(r[0]).strip().isdigit() and len(str(r[0]).strip()) == 6]
    with (ROOT / "data" / "naics_2022.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "title"])
        w.writerows(sorted(set(rows)))
    status, body = get(CROSSWALK)
    assert status == 200, f"crosswalk: HTTP {status}"
    ws = openpyxl.load_workbook(io.BytesIO(body), read_only=True).active
    pairs = set()
    for r in ws.iter_rows(values_only=True):
        cells = [str(c).strip() for c in r if c is not None]
        codes = [c for c in cells if c.isdigit() and len(c) == 6]
        if len(codes) >= 2:
            pairs.add((codes[0], codes[1]))
    with (ROOT / "data" / "naics_2022_to_2017.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["naics_2022", "naics_2017"])
        w.writerows(sorted(pairs))
    print(f"spec {len(body)} bytes, {len(rows)} NAICS codes, mock {[p['status'] for p in probes.values()]}")


if __name__ == "__main__":
    main()
