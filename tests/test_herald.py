"""Herald payloads must match Herald's published API schema and use only ids the spec publishes."""

import json
import re
from functools import cache
from pathlib import Path

import jsonschema
import pytest
import yaml
from referencing import Registry, Resource

from agent import template_reader
from intake.herald import CROSSWALK, EFFECTIVE, PRODUCTS, RISK, SPEC, applications

ROOT = Path(__file__).resolve().parent.parent
CASES = [json.loads(x)["id"] for x in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]


@cache
def spec():
    return yaml.safe_load(SPEC.read_text(encoding="utf-8"))


def validator():
    s = spec()
    reg = Registry().with_resource("urn:herald", Resource.opaque(s))
    schema = {"$ref": "urn:herald#/components/schemas/ApplicationWrite.v1"}
    return jsonschema.Draft202012Validator(schema, registry=reg)


def test_every_id_is_published():
    text = SPEC.read_text(encoding="utf-8")
    for pid in [*PRODUCTS.values(), *EFFECTIVE.values(), *RISK.values()]:
        assert re.search(rf"\b{pid}\b", text), pid


@pytest.mark.parametrize("case_id", CASES)
def test_payloads_validate(case_id):
    out = template_reader({"id": case_id})
    v = validator()
    for line, body in applications(out)["applications"].items():
        errors = list(v.iter_errors(body))
        assert not errors, f"{case_id} {line}: {errors[0].message}"


def test_classification_uses_2017_codes():
    if not CROSSWALK:
        pytest.skip("crosswalk not fetched")
    out = template_reader({"id": "SC-05"})  # hardware store: 2022 444140 was 444130 in 2017
    look = applications(out)["classification"]
    assert look["changed"] and "444130" in look["naics_2017"]
