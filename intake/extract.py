"""The model step: Claude reads the producer's email and every attachment and proposes the submission's fields.

Each value comes with the exact text it was read from. intake.guard then checks that text against the
sources, and intake.playbook decides what is ready and where it goes. Claude never picks markets.
"""

from __future__ import annotations

import base64
import os
import time

from .guard import CONSTRUCTION, FIELDS, LINES
from .sources import Submission

MODEL = os.environ.get("INTAKE_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("INTAKE_EFFORT", "medium")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6  # USD per token, list price used for the cost column

SUBMIT = {
    "name": "submit_intake",
    "description": "Submit the fields of this new-business submission. Call it exactly once.",
    "input_schema": {
        "type": "object",
        "properties": {
            "fields": {"type": "array", "items": {"type": "object", "properties": {
                "field": {"type": "string", "enum": FIELDS},
                "status": {"type": "string", "enum": ["found", "missing", "conflict"]},
                "value": {"description": "Number, true/false, ISO date (YYYY-MM-DD), two-letter state, construction class, or text. Null when missing or in conflict."},
                "evidence": {"type": "array", "items": {"type": "object", "properties": {
                    "source": {"type": "string", "description": "'email' or the attachment's file name"},
                    "quote": {"type": "string", "description": "The exact words from that source, copied as written, short"}},
                    "required": ["source", "quote"]}},
            }, "required": ["field", "status", "value", "evidence"]}},
            "lines": {"type": "array", "items": {"type": "string", "enum": LINES}},
            "naics": {"type": "object", "properties": {"code": {"type": "string"}, "title": {"type": "string"}}, "required": ["code", "title"]},
            "note_to_producer": {"type": "string", "description": "One or two sentences: what you need from the producer, if anything."},
        },
        "required": ["fields", "lines", "naics", "note_to_producer"],
    },
}

SYSTEM = f"""You are a placement analyst at a retail insurance brokerage. A producer has sent a new-business submission:
their email and the client's attachments. Read everything and call submit_intake once.

Report every one of these fields: {", ".join(FIELDS)}.
- status "found": give the value and quote the exact words you read it from, naming the source ('email' or the file name).
  Copy quotes exactly as written in the source, including the label when the value sits next to a label. Keep each quote short.
- status "missing": the field is needed but nowhere in the sources, or left blank. Value null, no evidence.
- status "conflict": the sources give different values and nothing in them says which is right. Value null, and quote each version.
  If a later message or the producer explicitly corrects a value, use the corrected value; that is not a conflict.
- Units: revenue, payroll and values in whole US dollars; employees as full-time count; payroll is the total across states.
- effective_date: ISO date of the requested new term, after the email's Date. A month and day with no year means the next one after the email's Date. construction: one of {", ".join(CONSTRUCTION)}. state: two-letter code of the insured's mailing address. street: the street line of the mailing address. postal_code: five-digit ZIP.
- loss_runs: true if three years of loss runs are attached, false if not attached. current_application: false if the only
  application attached is for a past policy term, otherwise true. mfa: whether MFA is on both email and remote access.
- dba: the 'doing business as' name, or status missing with null if there is none.
- Only use facts about this insured. Ignore other clients that appear in quoted earlier messages.
lines: the coverages requested now. gl general liability, bop businessowners, wc workers' compensation, property,
cyber, eo errors and omissions or professional liability.
naics: the 2022 NAICS six-digit code that best fits the operations described."""


def _content(sub: Submission) -> list[dict]:
    blocks = []
    for name, path in sub.attachments.items():
        blocks.append({"type": "document", "title": name,
                       "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(path.read_bytes()).decode()}})
    blocks.append({"type": "text", "text": f"Producer's email (source name 'email'):\n\n{sub.email}\n\nAttachments: {', '.join(sub.attachments) or 'none'}."})
    return blocks


def propose(sub: Submission, client=None) -> tuple[dict, dict]:
    import anthropic

    client = client or anthropic.Anthropic()
    messages = [{"role": "user", "content": _content(sub)}]
    usage = {"model": MODEL, "input_tokens": 0, "output_tokens": 0, "turns": 0}
    t0, proposal = time.time(), None
    for _ in range(3):
        msg = client.beta.messages.create(
            model=MODEL,
            max_tokens=8000,
            system=SYSTEM,
            tools=[SUBMIT],
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": EFFORT},
            messages=messages,
        )
        usage["turns"] += 1
        usage["model"] = msg.model
        usage["input_tokens"] += msg.usage.input_tokens
        usage["output_tokens"] += msg.usage.output_tokens
        if msg.stop_reason == "refusal":
            raise RuntimeError("model declined the request")
        uses = [b for b in msg.content if b.type == "tool_use" and b.name == "submit_intake"]
        if uses:
            proposal = dict(uses[0].input)
            break
        messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in msg.content]})
        messages.append({"role": "user", "content": "Call submit_intake with the fields."})
    usage["latency_s"] = round(time.time() - t0, 2)
    usage["cost_usd"] = round(usage["input_tokens"] * PRICE_IN + usage["output_tokens"] * PRICE_OUT, 5)
    if proposal is None:
        proposal = {"fields": [], "lines": [], "naics": {"code": "", "title": ""}, "note_to_producer": "agent did not submit"}
    return proposal, usage
