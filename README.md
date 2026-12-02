# submission-intake-agent

[![ci](https://github.com/pg2342-hub/submission-intake-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/submission-intake-agent/actions/workflows/ci.yml)

**Demo: https://pranavgudise.dev/submission-intake-agent/**

A producer forwards a new-business submission: an email, a signed application, a supplement, maybe loss runs. Before any market sees it, someone has to read all of it, fill the fields, notice where the email and the application disagree, and decide which lines are ready. This agent does that reading. Claude reports every field with the exact words it read it from, code checks each quote against the email or attachment it names, and a written placement playbook, applied in code, sends each ready line to the right markets. Anything that cannot be stood behind is held, with a short note back to the producer.

Ready general liability, workers' comp and cyber lines also become application bodies for Herald's API, built only from parameter ids in Herald's published OpenAPI spec and validated against its `ApplicationWrite.v1` schema. Herald classifies businesses with 2017 NAICS index entries, so the agent's 2022 code is translated with the Census concordance first. Nothing is sent; real calls need Herald sandbox keys.

## Results

Thirty submissions across three teams (small commercial, middle market, cyber and professional), three runs each, graded by [golive-gate](https://pypi.org/project/golive-gate/). The set plants what makes intake hard: an email and an application that disagree on revenue, a client's forwarded correction, blank boxes, missing loss runs, last year's application, a business outside every admitted market's appetite, and another client in a quoted thread. The gate needs 27 of 30 right on every run and no market ever sent a wrong or unconfirmed value.

| Reader | Right per run | Submissions sent a wrong value | Gate |
|---|---|---|---|
| Claude reads it (claude-opus-5-5) | 30, 30, 30 of 30 | 0 | go |
| Template reader (first value per labeled box, NAICS by keyword) | 22 of 30 each run | 7 | no-go |

Cost was a mean of $0.055 and a median of 13 seconds per submission over 90 recorded reads, at list price.

Two earlier recordings are kept. In the first (`runs/first_run`), the guard rejected every missing loss run report, since an absence has nothing to quote; it now accepts one. In the second (`runs/before_date_guard`), one read of 90 took last year's application as current, cited its 01/01/2026 effective date, and sent the line. The gate stopped go-live. Emails now carry their Date header, and the guard holds any effective date, or any application cited as current, that falls before the day the submission arrived.

## What is in here

| Path | What it does |
|---|---|
| `intake/extract.py` | The Claude call and the `submit_intake` tool: every field with a status and its quotes |
| `intake/guard.py` | Finds each quote in its named source, checks values against it, and decides what stands |
| `intake/playbook.py`, `data/playbook.yml` | Required fields per line and each market's appetite; picks markets in code |
| `intake/drafts.py` | One draft per market and the note back to the producer, for a person to approve |
| `intake/herald.py` | Herald application bodies and the 2017 NAICS classification lookup |
| `intake/baseline.py` | The template reader, for comparison |
| `golive.yml`, `gate.yml`, `checks.py` | The eval set, gate and checks |
| `scripts/make_cases.py` | Writes the 30 submissions: emails, PDFs and the answer key |
| `runs/claude/` | The recorded live runs, replayed offline in CI through the same guardrails |

## Run it

Python 3.12.

```
pip install -r requirements.txt
pytest -q
golive run golive.yml --agent agent:template_reader --out reports/template
golive run golive.yml --agent agent:claude_replay --out reports/claude      # recorded runs, no key
ANTHROPIC_API_KEY=... python scripts/record_claude.py --runs 1
python scripts/build_demo.py
```

## Data

The brokerage, its producers, the 30 insureds, their emails and PDFs, the six markets and their appetites, and the answer key are invented. The 2022 NAICS list and the 2022 to 2017 concordance are the Census Bureau's. Herald's spec is its public OpenAPI file, fetched by `.github/workflows/reference.yml`.
