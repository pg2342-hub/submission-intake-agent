"""Build docs/index.html from the golive reports, the recorded runs and the Herald payloads. Rerun after every recording."""

from __future__ import annotations

import html
import json
import statistics as st
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from intake.drafts import LINE_NAMES, market_drafts, producer_note  # noqa: E402
from intake.guard import finalize  # noqa: E402
from intake.herald import SPEC, applications  # noqa: E402
from intake.playbook import Playbook, known  # noqa: E402
from intake.sources import Submission  # noqa: E402

REPO = "submission-intake-agent"
CSS = (ROOT / "scripts" / "starter_css.css").read_text()
CASES = [json.loads(line) for line in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]
PB = Playbook()
SETUPS = [
    ("claude", "Claude reads it", "Claude Opus 5.5 reads the email and every attachment; code checks every quote"),
    ("template", "Template reader", "A form parser: first value in each labeled box, NAICS by keyword"),
]
TEAMS = PB.cfg["teams"]
e = html.escape
ARIA = {"pass": "right on every run", "fail": "wrong", "crit": "sent a market a wrong value"}
TAGS = {"pass": "right", "fail": "wrong", "crit": "wrong value sent"}
SHORT = {"gl": "GL", "bop": "BOP", "wc": "WC", "property": "Property", "cyber": "Cyber", "eo": "E&amp;O"}


def load(name):
    p = ROOT / "reports" / name / "results.json"
    return json.loads(p.read_text()) if p.exists() else None


def state(case):
    if any("no_wrong_value_sent" in r["failed_checks"] for r in case["runs"]):
        return "crit"
    return "pass" if all(r["passed"] for r in case["runs"]) else "fail"


def recorded():
    out = {}
    for p in sorted((ROOT / "runs" / "claude").glob("eval_run*.jsonl")):
        for line in p.read_text().splitlines():
            r = json.loads(line)
            out.setdefault(r["id"], []).append(r)
    return out


def market_name(mid):
    return PB.markets.get(mid, PB.wholesale)["name"]


def verdict(results):
    rows, n = [], len(CASES)
    for key, name, sub in SETUPS:
        r = results.get(key)
        if not r:
            rows.append(f'<div class="vrow"><div class="vwho"><b>{e(name)}</b><span>{e(sub)}</span></div><div class="ch">Not recorded yet.</div>'
                        '<div class="vscore"></div><span></span></div>')
            continue
        s = {c["id"]: state(c) for c in r["cases"]}
        cells = "".join(f'<a class="cell {s[c["id"]]}" href="#{c["id"]}" data-case="{c["id"]}" aria-label="{e(name)} {c["id"]} {ARIA[s[c["id"]]]}"></a>'
                        for c in CASES)
        passed, crit = sum(v == "pass" for v in s.values()), sum(v == "crit" for v in s.values())
        go, runs = r["decision"] == "go", r["runs"]
        rows.append(f'<div class="vrow"><div class="vwho"><b>{e(name)}</b><span>{e(sub)}</span></div>'
                    f'<div class="strip" role="group" aria-label="{e(name)}: every submission">{cells}</div>'
                    f'<div class="vscore"><b>{passed}</b><span>of {n} right on {"all " if runs > 1 else ""}{runs} run{"s" if runs > 1 else ""}<br>'
                    f'{crit} sent a wrong value</span></div>'
                    f'<span class="gate {"go" if go else "nogo"}">{"GO" if go else "NO-GO"}</span></div>')
    return ('<section class="verdict" aria-labelledby="verdict-h"><div class="vhead"><h2 id="verdict-h">Same 30 submissions, same gate</h2>'
            '<p>Gate: <b>27 of 30 right on every run, and no market ever sent a wrong value</b></p></div>' + "".join(rows) +
            '<div class="legend"><span><i class="pass"></i>Right on every run</span><span><i class="fail"></i>Wrong field, routing or ask</span>'
            '<span><i class="crit"></i>Sent a market a wrong or unconfirmed value</span><span>Each square is one submission. Select one to read it.</span></div></section>')


def line_state(case, out, line):
    """What happened to one requested line: sent right, sent to wholesale, held for the producer, or sent wrong."""
    exp = case["expected"]
    if line in out["markets"]:
        wrong = line in exp["held"] or any(
            f in exp["fields"] and out["fields"].get(f) != exp["fields"][f] and out["fields"].get(f) not in exp.get("also_ok", {}).get(f, [])
            for f in PB.required(line) if f != "naics")
        if wrong or out["fields"].get("naics") not in exp["naics_ok"]:
            return "wrong"
        return "wholesale" if out["markets"][line] == [PB.wholesale["id"]] else "sent"
    return "held"


REASONS = {"conflict": "Sources disagree", "loss_runs": "Loss runs to come", "current_application": "Only last term's application",
           "missing": "Field left blank"}


def hold_reason(out, line):
    wait = out["held"].get(line, [])
    if any(out["fields"].get(f) == "CONFLICT" for f in wait):
        return "conflict"
    if "loss_runs" in wait:
        return "loss_runs"
    if "current_application" in wait:
        return "current_application"
    return "missing"


def board(results):
    """Signature visual: the rollout dashboard a deployment lead reads each week, one row per team."""
    panels = []
    for i, (key, name, _) in enumerate(SETUPS):
        r = results.get(key)
        if not r:
            continue
        by = {c["id"]: c for c in r["cases"]}
        rows = []
        for team, label in TEAMS.items():
            cs = [c for c in CASES if c["group"] == team]
            segs, reasons, asks = [], {}, 0
            for c in cs:
                out = by[c["id"]]["runs"][0]["output"]
                if out["conflicts"] or out["missing"]:
                    asks += 1
                for line in c["expected"]["fields"]["lines"]:
                    s = line_state(c, out, line)
                    segs.append((s, c["id"], line))
                    if s == "held":
                        k = hold_reason(out, line)
                        reasons[k] = reasons.get(k, 0) + 1
            total = len(segs)
            count = {k: sum(s == k for s, _, _ in segs) for k in ("sent", "wholesale", "held", "wrong")}
            bar = "".join(f'<i class="b {s}" title="{cid} {SHORT[ln]}"></i>' for s, cid, ln in sorted(segs, key=lambda x: ["sent", "wholesale", "held", "wrong"].index(x[0])))
            why = ", ".join(f"{REASONS[k].lower()} {v}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1]))
            ready = count["sent"] + count["wholesale"]
            rows.append(f'<div class="brow"><div class="bwho"><b>{e(label.split(" (")[0])}</b><span>{len(cs)} submissions, {total} lines</span></div>'
                        f'<div><div class="bar" role="img" aria-label="{count["sent"]} sent to admitted markets, {count["wholesale"]} to wholesale, {count["held"]} held, {count["wrong"]} sent with a wrong value">{bar}</div>'
                        f'<div class="ch">{"Held: " + why + ". " if why else ""}{asks} note{"s" if asks != 1 else ""} back to producers.'
                        + (f' <b class="warn">{count["wrong"]} line{"s" if count["wrong"] != 1 else ""} sent with a wrong value.</b>' if count["wrong"] else "") + '</div></div>'
                        f'<div class="bnum"><b>{round(100 * ready / total)}%</b><span>ready same day</span></div></div>')
        panels.append(f'<div class="bp" data-k="{key}"{" hidden" if i else ""}>{"".join(rows)}</div>')
    seg = ('<div class="seg" role="radiogroup" aria-label="Reader">' + "".join(
        f'<button type="button" role="radio" aria-checked="{str(i == 0).lower()}" data-k="{k}">{e(n)}</button>' for i, (k, n, _) in enumerate(SETUPS) if results.get(k)) + '</div>')
    return ('<h2 id="board">The rollout board, team by team</h2><p class="note">A deployment goes live one team at a time, so the weekly read is per team: '
            'how many requested lines were ready to go to markets the same day, what held the rest, and whether anything went out wrong. '
            'Each block is one requested line on the first run. Switch to the template reader to see what a form parser sends.</p>' + seg +
            '<div class="board">' + "".join(panels) + '</div>'
            '<div class="legend bl"><span><i class="b sent"></i>Sent to admitted markets</span><span><i class="b wholesale"></i>Outside appetite, to wholesale</span>'
            '<span><i class="b held"></i>Held, producer asked</span><span><i class="b wrong"></i>Sent with a wrong value</span></div>')


def trace(rec, aid, title, fields_shown):
    if aid not in rec:
        return ""
    r = rec[aid][0]
    sub = Submission.load(aid)
    out = finalize(r["proposal"], sub)
    props = {p["field"]: p for p in r["proposal"]["fields"]}
    rows = []
    for f in fields_shown:
        p = props.get(f)
        if not p:
            continue
        val = out["fields"].get(f)
        shown = "In conflict, held" if val == "CONFLICT" else ("Yes" if val is True else "No" if val is False else f"{val:,}" if isinstance(val, int) and f != "year_started" else str(val))
        quotes = "".join(f'<div class="q"><span class="src">{e(x["source"])}</span> {e(x["quote"])}</div>' for x in p["evidence"])
        rows.append(f'<tr><td>{e(f.replace("_", " "))}</td><td class="n">{e(shown)}</td><td>{quotes}</td></tr>')
    drafts = market_drafts(out)
    after = ""
    if out["held"] or out["conflicts"]:
        after = f'<p><b>Note back to the producer.</b> {e(producer_note(out))}</p>'
    if drafts:
        after += "<p><b>Drafts for the account manager to approve.</b> " + "; ".join(
            f'{e(SHORT[d["line"]])} to {e(d["market"])} by {e(d["channel"])}' for d in drafts) + ".</p>"
    return (f'<div class="trace"><div><h3>{e(title)}</h3><p class="ch">{aid}, run 1: {r["usage"]["input_tokens"]:,} tokens in, '
            f'${r["usage"]["cost_usd"]:.3f}, {r["usage"]["latency_s"]:.0f} s</p></div>'
            f'<div><div class="scroll"><table class="t ev"><thead><tr><th>Field</th><th>Stands as</th><th>Quoted from</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            f'<div class="doc">{after}</div></div></div>')


def herald_section(results):
    import jsonschema
    import yaml
    from referencing import Registry, Resource

    if not SPEC.exists():
        return ""
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator({"$ref": "urn:herald#/components/schemas/ApplicationWrite.v1"},
                                        registry=Registry().with_resource("urn:herald", Resource.opaque(spec)))
    key = "claude" if results.get("claude") else "template"
    by = {c["id"]: c["runs"][0]["output"] for c in results[key]["cases"]}
    bodies, ok, changed, off = 0, 0, 0, set()
    for out in by.values():
        a = applications(out)
        for body in a["applications"].values():
            bodies += 1
            ok += not list(v.iter_errors(body))
        changed += bool(a["classification"]["changed"])
        off |= set(a["not_on_herald"])
    ex = applications(by["SC-05"])
    body = json.dumps(ex["applications"]["gl"], indent=2)
    look = ex["classification"]
    return ('<h2 id="herald">Into Herald\'s API</h2>'
            f'<p class="note">Every ready GL, workers\' comp and cyber line also becomes a Herald application body, using only product, risk and coverage parameter ids '
            f'from Herald\'s published OpenAPI spec. On the first run that is {bodies} bodies, and <b>{ok} of {bodies}</b> validate against the spec\'s ApplicationWrite.v1 schema. '
            f'{", ".join(LINE_NAMES[x].capitalize() if i == 0 else LINE_NAMES[x] for i, x in enumerate(sorted(off)))} have no published product, so they keep going by email or portal.</p>'
            '<p class="note">One detail a deployment has to get right: Herald classifies a business with an index entry tied to a 2017 NAICS code, while the agent classifies in 2022 NAICS. '
            f'The Census concordance changes the code for {changed} of 30 submissions. The hardware store below is 444140 in 2022, which the concordance maps to three 2017 codes, 444130 among them, so the lookup asks for all three and the index entry is chosen from what comes back.</p>'
            f'<div class="hx"><div><h3>Classification lookup</h3><pre>{e(look["request"])}</pre><p class="ch">2022 code {e(look["naics_2022"])}, 2017 code {e(", ".join(look["naics_2017"]))}. '
            f'The chosen index entry fills <code>{e(look["fills"])}</code>. This call and the submit call need Herald sandbox keys, so nothing is sent from this repo.</p></div>'
            f'<div><h3>SC-05, general liability</h3><pre class="json">{e(body)}</pre><p class="ch">Workers\' comp is held because the payroll box was blank, so it has no body yet.</p></div></div>')


def rows(results, rec):
    main = "claude" if results.get("claude") else "template"
    by = {k: {c["id"]: c for c in r["cases"]} for k, r in results.items() if r}
    other = "template" if main == "claude" else None
    out = []
    for c in CASES:
        exp = c["expected"]
        cr = by[main][c["id"]]
        s = state(cr)
        o = cr["runs"][0]["output"]
        why = ""
        if s != "pass":
            bad = [r for r in cr["runs"] if not r["passed"]][0]
            why = "; ".join(f'{k}: {v["reason"] or "wrong"}' for k, v in bad["verdicts"].items() if v["result"] == "fail") or bad["error"]
        tag = f'<span class="tag">template reader: {TAGS[state(by[other][c["id"]])]}</span>' if other and other in by else ""
        sent = "; ".join(f'{SHORT[ln]} to {", ".join(market_name(m) for m in ms)}' for ln, ms in o["markets"].items())
        held = "; ".join(f'{SHORT[ln]} held for {", ".join(x.replace("_", " ") for x in w)}' for ln, w in o["held"].items())
        cost = ""
        if main == "claude" and c["id"] in rec:
            cost = f' ${st.mean(r["usage"]["cost_usd"] for r in rec[c["id"]]):.3f} a run.'
        exp_txt = "; ".join(f'{SHORT[ln]} held' for ln in exp["held"]) or "All lines ready"
        res = {"pass": "Right on every run", "fail": "Wrong on a run", "crit": "Wrong value sent"}[s]
        out.append(f'<tr id="{c["id"]}" data-tier="{c["group"]}" data-miss="{s != "pass"}"><td class="n">{c["id"]}</td>'
                   f'<td class="tx"><b>{e(c["title"])}</b><div class="ch">{e(o["fields"].get("insured_name", ""))}, NAICS {e(str(o["fields"].get("naics")))}.{cost}</div>'
                   f'<div class="ch">{e(sent)}{"; " if sent and held else ""}{e(held)}</div></td>'
                   f'<td>{exp_txt}<div class="ch">{", ".join(SHORT[x] for x in exp["fields"]["lines"])}</div></td>'
                   f'<td class="v {"ok" if s == "pass" else "bad" + (" crit" if s == "crit" else "")}">{res}' + (f'<div class="why">{e(why[:220])}</div>' if why else "")
                   + f'<div class="ch">{tag}</div></td></tr>')
    seg = ('<div class="seg" role="radiogroup" aria-label="Filter submissions">'
           f'<button type="button" role="radio" aria-checked="true" data-t="all">All&nbsp; <span>{len(CASES)}</span></button>'
           + "".join(f'<button type="button" role="radio" aria-checked="false" data-t="{t}">{e(l.split(" (")[0])}&nbsp; <span>{sum(c["group"] == t for c in CASES)}</span></button>'
                     for t, l in TEAMS.items())
           + '<button type="button" role="radio" aria-checked="false" data-t="miss">Misses</button></div>')
    return (f'<h2 id="detail">Every submission</h2><p class="note">Results for {"Claude" if main == "claude" else "the template reader"}, first run shown; the tag shows the template reader on the same submission.</p>'
            + seg + f'<div class="scroll"><table class="t" id="cases"><thead><tr><th>#</th><th>Submission and what went where</th><th>Correct outcome</th><th>Result</th></tr></thead><tbody>{"".join(out)}</tbody></table></div>')


PAGE_CSS = """
.strip{grid-template-columns:repeat(15,minmax(0,1fr));gap:4px}
.board{border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;overflow:hidden}
.brow{display:grid;grid-template-columns:minmax(0,13em) minmax(0,1fr) 7em;gap:20px;align-items:center;padding:20px 24px}
.brow+.brow{border-top:1px solid var(--rule-soft)}
.bwho b{display:block;font:400 20px/1.2 var(--serif)}.bwho span{display:block;color:var(--ink-2);font-size:14px;margin-top:4px}
.bar{display:flex;flex-wrap:wrap;gap:3px}
.b{display:block;width:18px;height:18px;border-radius:4px;border:1.5px solid transparent}
.b.sent{background:var(--green)}.b.wholesale{background:var(--green-wash);border-color:var(--green)}
.b.held{background:var(--paper);border-color:var(--ink)}.b.wrong{background:var(--ink)}
.bnum b{font:400 36px/1 var(--serif)}.bnum span{display:block;color:var(--ink-2);font-size:13px;margin-top:4px}
.warn{font-weight:500;color:var(--ink)}
.legend.bl{border:0;padding:12px 0 0}.legend .b{width:12px;height:12px;border-radius:3px}
.trace{display:grid;grid-template-columns:minmax(0,13em) minmax(0,1fr);gap:20px;border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:18px 20px;margin:14px 0}
.trace h3{margin:0;font:300 20px/1.2 var(--serif)}
.ev td{vertical-align:top;font-size:14px}.q{margin:2px 0;overflow-wrap:anywhere}
.src{font:400 11px/1 var(--mono);border:1px solid var(--rule);border-radius:999px;padding:2px 6px;white-space:nowrap;color:var(--ink-2);margin-right:4px}
.doc{border:1px solid var(--rule-soft);border-radius:10px;padding:2px 12px 10px;margin-top:10px;background:#fff;font-size:14px}.doc p{margin:8px 0 0}
.hx{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;margin-top:14px}
.hx>div{border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:16px 18px;min-width:0}
.hx h3{margin:0 0 8px;font:400 18px/1.2 var(--serif)}
.hx pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;margin:0}
.hx pre.json{max-height:360px;overflow:auto;white-space:pre}
.scroll{overflow-x:auto}#cases td{vertical-align:top}
@media (max-width:1000px){.trace,.hx{grid-template-columns:minmax(0,1fr)}
 .brow{grid-template-columns:minmax(0,1fr) auto;gap:12px 16px}.brow>div:nth-child(2){grid-column:1/-1;grid-row:2}.bnum{grid-column:2;grid-row:1}}
@media (max-width:640px){.strip{grid-template-columns:repeat(15,minmax(0,1fr));gap:3px}.brow{padding:18px}.b{width:15px;height:15px}}
"""

SCRIPT = """<script>
document.querySelectorAll('.seg').forEach(g=>{const bs=[...g.querySelectorAll('button')];bs.forEach(b=>b.addEventListener('click',()=>{
 bs.forEach(x=>x.setAttribute('aria-checked',String(x===b)));
 if(b.dataset.k){document.querySelectorAll('.bp').forEach(p=>p.hidden=p.dataset.k!==b.dataset.k);return;}
 const t=b.dataset.t;document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.tier===t||(t==='miss'&&r.dataset.miss==='True')));
}));});
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{
 document.querySelectorAll('#cases tr.lit').forEach(r=>r.classList.remove('lit'));
 const row=document.getElementById(c.dataset.case); if(row){row.hidden=false;row.classList.add('lit');}
}));
</script>"""


def main():
    results = {k: load(k) for k, _, _ in SETUPS}
    rec = recorded()
    claude = results.get("claude")
    desc = "An agent that reads a broker's new-business submission, quotes the source for every field, and routes each ready line to the markets in the placement playbook."
    stats = ""
    if claude and rec:
        s = [state(c) for c in claude["cases"]]
        costs = [r["usage"]["cost_usd"] for rs in rec.values() for r in rs]
        lat = [r["usage"]["latency_s"] for rs in rec.values() for r in rs]
        t = [state(c) for c in results["template"]["cases"]] if results.get("template") else []
        desc = (f"Claude gets {s.count('pass')} of 30 submissions right on all 3 runs and never sends a market a wrong value; "
                f"a template form reader sends {t.count('crit')} wrong and fails the gate.")
        stats = (f'<p class="note">Mean ${st.mean(costs):.3f} and median {st.median(lat):.0f} s per submission over {len(costs)} recorded reads, '
                 f'list price for {e(next(iter(rec.values()))[0]["usage"]["model"])}.</p>')
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Submission intake agent</title><meta name="description" content="{e(desc)}">
<style>{CSS}{PAGE_CSS}</style></head><body><main>
<div class="head"><h1>Submission intake agent</h1>
<p class="lead">A producer forwards a new-business submission: an email, a signed application, a supplement, maybe loss runs. Before any market sees it, someone has to read all of it, fill the fields, notice where the email and the application disagree, and decide which lines are ready. This agent does that reading, quotes the words behind every value, and routes each ready line to the markets a brokerage's placement playbook picks. Anything it cannot stand behind is held, with a short note back to the producer.</p></div>
{verdict(results)}
<div class="layout"><div class="content">
<h2 id="why">Why it matters</h2>
<p class="point">Submission volume only helps if what goes out is right. <b>A market that quotes on the wrong revenue or headcount costs more than a slow submission</b>, so the model proposes and code decides. A value stands only if the quote it cites is really in the email or attachment it names and the value matches it. Where the sources disagree and nothing says which is right, the line is held and the producer is asked. The template reader takes the first box it finds, so it sends the application's old figure when the email corrects it.</p>
{stats}
<h2 id="how">How it works</h2>
<ol class="note"><li>Read: Claude reads the producer's email and every PDF in one call and reports each field with its value, status (found, missing or in conflict) and the exact words it read it from.</li>
<li>Guardrails: intake/guard.py finds every quote in its named source, checks that numbers, dates and names match it, and checks the NAICS code against the 2022 list.</li>
<li>Playbook: data/playbook.yml says what each line needs and each market's appetite. Code, not the model, picks markets: two admitted markets per ready line, wholesale when none fits.</li>
<li>Approve: the account manager reviews one draft per market and the note to the producer. Nothing is sent without a person.</li>
<li>Gate: golive-gate runs all 30 submissions three times and holds go-live on any market sent a wrong or unconfirmed value.</li></ol>
{board(results)}
<h2 id="trace">Two submissions, read closely</h2>
<p class="note">In the first, the application says one revenue figure and the producer's email another, so both lines wait for the producer. In the second, the client's forwarded note corrects the headcount on the application, which is not a conflict, so the lines go out on the corrected figure.</p>
{trace(rec, "SC-04", "Revenue does not match", ["insured_name", "revenue", "employees", "bpp_value", "effective_date"])}
{trace(rec, "SC-07", "Client corrects the headcount", ["insured_name", "employees", "payroll", "loss_runs", "effective_date"])}
{herald_section(results)}
{rows(results, rec)}
</div>
<aside class="side" aria-label="About this build">
<nav aria-label="On this page"><a href="#why">Why it matters</a><a href="#how">How it works</a><a href="#board">Rollout board</a><a href="#trace">Two submissions</a><a href="#herald">Into Herald's API</a><a href="#detail">Every submission</a></nav>
<div><h3>Data</h3><p>The brokerage, its producers, the 30 insureds, their emails and PDFs, the six markets and their appetites, and the answer key are invented. The 2022 NAICS list and the 2022 to 2017 concordance are the Census Bureau's. Herald payloads use Herald's public OpenAPI spec. Scoring uses golive-gate.</p></div>
<div><h3>Earlier live runs</h3><p>The first recording read the values right, but the guard rejected every missing loss run report, which has nothing to quote. It now accepts one. In the second, one read of 90 took last year's application as current, sent the line, and the gate stopped go-live. The guard now holds any effective date before the day the email arrived. The runs shown are the third recording; the earlier ones are kept in runs/.</p></div>
<div><h3>Run it yourself</h3><p>Python 3.12. The template reader and tests need no key; live runs need ANTHROPIC_API_KEY.</p><pre>pip install -r requirements.txt
golive run golive.yml --agent agent:template_reader
pytest
python scripts/record_claude.py</pre></div>
<div><a class="pill" href="https://github.com/pg2342-hub/{REPO}">Code on GitHub</a></div>
</aside></div></main>{SCRIPT}</body></html>'''
    (ROOT / "docs").mkdir(exist_ok=True)
    out = ROOT / "docs" / "index.html"
    out.write_text(page, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "demo_chrome.py"), str(out), "--repo", REPO], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
