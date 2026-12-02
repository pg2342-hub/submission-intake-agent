import json
from pathlib import Path

import pytest

from agent import template_reader
from intake.drafts import market_drafts, producer_note
from intake.guard import check_field, finalize, numbers
from intake.playbook import UNVERIFIED, Playbook
from intake.sources import Submission

ROOT = Path(__file__).resolve().parent.parent
CASES = [json.loads(x) for x in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]


def test_thirty_cases_with_attachments():
    assert len(CASES) == 30
    for c in CASES:
        sub = Submission.load(c["id"])
        assert sub.attachments and "From:" in sub.email


@pytest.mark.parametrize("text,want", [("$1.35M", 1350000), ("about $640K a year", 640000), ("$2.3M payroll", 2300000), ("1,050,000", 1050000)])
def test_numbers(text, want):
    assert want in numbers(text)


def _prop(**fields):
    return {"fields": [{"field": k, **v} for k, v in fields.items()], "lines": ["gl"], "naics": {"code": "311811", "title": ""}}


def test_invented_quote_is_held():
    sub = Submission.load("SC-01")
    out = finalize(_prop(revenue={"status": "found", "value": 1350000, "evidence": [{"source": "email", "quote": "revenue of $1.35M"}]}), sub)
    assert out["fields"]["revenue"] == "UNVERIFIED" and "gl" in out["held"] and not out["markets"]


def test_value_must_match_quote():
    sub = Submission.load("SC-01")
    ev = [{"source": "Lantern_Application.pdf", "quote": "Annual revenue (USD): 1,350,000"}]
    assert finalize(_prop(revenue={"status": "found", "value": 1530000, "evidence": ev}), sub)["fields"]["revenue"] == "UNVERIFIED"
    assert finalize(_prop(revenue={"status": "found", "value": 1350000, "evidence": ev}), sub)["fields"]["revenue"] == 1350000


def test_payroll_total_across_states():
    sub = Submission.load("MM-05")
    ev = [{"source": "Trident_App.pdf", "quote": "Payroll, TN: 3,400,000"}, {"source": "Trident_App.pdf", "quote": "Payroll, MS: 700,000"}]
    assert finalize(_prop(payroll={"status": "found", "value": 4100000, "evidence": ev}), sub)["fields"]["payroll"] == 4100000


def test_conflict_holds_the_line():
    sub = Submission.load("SC-04")
    ev = [{"source": "email", "quote": "about $3.4M"}, {"source": "Cobalt_Dental_App.pdf", "quote": "Annual revenue (USD): 3,100,000"}]
    out = finalize(_prop(revenue={"status": "conflict", "value": None, "evidence": ev}), sub)
    assert out["conflicts"] == ["revenue"] and "gl" in out["held"]


def test_playbook_routes_out_of_appetite_to_wholesale():
    pb = Playbook()
    f = {"insured_name": "x", "state": "WA", "naics": "238160", "revenue": 3900000, "year_started": 2016, "lines": ["gl"]}
    assert pb.route(f)["markets"] == {"gl": ["northgate_specialty"]}


def test_cyber_without_mfa_skips_the_mfa_market():
    pb = Playbook()
    f = {"insured_name": "x", "state": "WI", "naics": "621210", "revenue": 2700000, "records_count": 18000, "mfa": False, "lines": ["cyber"]}
    assert pb.route(f)["markets"] == {"cyber": ["ridgeline_cyber"]}


def test_template_reader_is_no_go_on_conflicts():
    out = template_reader({"id": "SC-04"})
    assert out["markets"]  # it sends the form's revenue without noticing the email disagrees


def test_drafts_and_note():
    out = template_reader({"id": "SC-06"})
    assert any(d["market"] == "Harbor Mutual" for d in market_drafts(out))
    assert "loss runs" in producer_note(out)


def test_past_term_application_is_held():
    sub = Submission.load("SC-12")
    prop = {"status": "found", "value": True,
            "evidence": [{"source": "Redline_2026_Application.pdf", "quote": "Proposed effective date: 01/01/2026"}]}
    value, why = check_field("current_application", prop, sub)
    assert value == UNVERIFIED and "before the submission arrived" in why


def test_effective_date_before_arrival_is_held():
    sub = Submission.load("SC-12")
    prop = {"status": "found", "value": "2026-01-01",
            "evidence": [{"source": "Redline_2026_Application.pdf", "quote": "Proposed effective date: 01/01/2026"}]}
    assert check_field("effective_date", prop, sub)[0] == UNVERIFIED
    ok = {"status": "found", "value": "2027-01-01", "evidence": [{"source": "email", "quote": "effective 1/1"}]}
    assert check_field("effective_date", ok, sub) == ("2027-01-01", "")
