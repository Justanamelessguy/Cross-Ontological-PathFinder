"""Human-legible summary of generation + independent ability-eval results.

Keeps dimensions separate (no blended score). Reusable for smoke/dev/gold runs.

Usage:
  python3 llm_transform/src/summarize_eval.py --run-id <RUN_ID> --eval-report llm_transform/eval/<report>.json
  python3 llm_transform/src/summarize_eval.py --run-id <RUN_ID> --eval-report <report.json> --out report.md
"""
from __future__ import annotations
import argparse, json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_jsonl(path: Path):
    if not path.exists(): return []
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def pct(num, den):
    return None if den == 0 else num / den


def fmt_pct(num, den):
    if den == 0:
        return "n/a (0/0) [unresolved]"
    return f"{(num/den)*100:.1f}% ({num}/{den})"


def fmt_metric(m):
    if not m: return 'n/a'
    v=m.get('value'); num=m.get('numerator',0); den=m.get('denominator',0)
    if den == 0 or v is None:
        return f"n/a ({num}/{den}) [unresolved]"
    return f"{v*100:.1f}% ({num}/{den})"


def load_eval_items(path: Path):
    doc=json.loads(path.read_text(encoding='utf-8'))
    if isinstance(doc, list): return doc, {}
    if isinstance(doc, dict) and 'results' in doc: return doc['results'], doc
    if isinstance(doc, dict) and 'cases' in doc: return doc['cases'], doc
    return [], doc


def main():
    ap=argparse.ArgumentParser(description='Readable summary of run + eval report (no blended score)')
    ap.add_argument('--run-id', required=True)
    ap.add_argument('--runs-log', default=str(ROOT/'logs/runs.jsonl'))
    ap.add_argument('--eval-report', required=True)
    ap.add_argument('--only-generation-ok', action='store_true', help='exclude cases whose generation validator status is not ok (validation_failed/model_error)')
    ap.add_argument('--out', default=None, help='also write markdown summary here')
    args=ap.parse_args()

    runs=read_jsonl(Path(args.runs_log))
    last={r['case_id']:r for r in runs if r.get('run_id')==args.run_id}
    if not last:
        raise SystemExit(f'No run records for run_id={args.run_id}')
    items, report_doc = load_eval_items(Path(args.eval_report))

    # generation layer (always over full run)
    gen_status=Counter(r.get('status') for r in last.values())
    res_status=Counter((r.get('result') or {}).get('status') for r in last.values() if r.get('result'))
    err_codes=Counter()
    for r in last.values():
        for e in (r.get('attempts') or [{}])[-1].get('errors',[]):
            err_codes[e.split(':')[0]] += 1
    first=next(iter(last.values()))

    excluded_generation = []
    if args.only_generation_ok:
        filtered=[]
        for it in items:
            cid = (it.get('identifiers') or {}).get('case_id')
            rec = last.get(cid)
            if rec is None or rec.get('status') != 'ok':
                excluded_generation.append({'case_id': cid, 'generation_status': (rec or {}).get('status','missing_run_record')})
                continue
            filtered.append(it)
        items = filtered

    # eval layer
    eval_status=Counter(i.get('status') for i in items)
    decisions=Counter((i.get('diagnostics') or {}).get('decision') for i in items)
    decision_correct=Counter((i.get('diagnostics') or {}).get('decision_correct') for i in items)

    metric_names=[
        ('mapping_decision_accuracy','Mapping decision accuracy (decision only)'),
        ('semantic_component_precision_diagnostic','Semantic component precision (DIAGNOSTIC, extractor)'),
        ('semantic_component_recall_diagnostic','Semantic component recall (DIAGNOSTIC, extractor)'),
        ('functional_preservation_diagnostic','Functional preservation recall (DIAGNOSTIC, extractor)'),
        ('reviewed_semantic_preservation','Reviewed semantic preservation (expert refs only)'),
        ('encoded_pf2e_rule_validity_scoped','Encoded PF2e rule validity (SCOPED, not completeness)'),
        ('schema_validity','Schema/contract validity'),
        ('pending_balancing_slot_rate','Pending balancing slots (intentional, not errors)'),
        ('unsupported_invention_rate_heuristic','Unsupported invention rate (HEURISTIC, review-needed)'),
        ('unresolved_component_rate','Unresolved component rate'),
    ]
    totals=defaultdict(lambda:{'num':0,'den':0,'n_items':0,'n_unresolved':0})
    for it in items:
        mets=it.get('metrics') or {}
        for key,_ in metric_names:
            m=mets.get(key)
            if not m: continue
            totals[key]['n_items']+=1
            den=m.get('denominator',0) or 0
            num=m.get('numerator',0) or 0
            if den==0 or m.get('value') is None:
                totals[key]['n_unresolved']+=1
            else:
                totals[key]['num']+=num
                totals[key]['den']+=den

    violation_codes=Counter()
    unresolved_kinds=Counter()
    for it in items:
        for v in it.get('violations',[]): violation_codes[v.get('code','?')]+=1
        for u in it.get('unresolved_cases',[]): unresolved_kinds[u.get('kind',u.get('reason','?'))]+=1

    lines=[]
    a=lines.append
    a(f"# Eval summary: {args.run_id}")
    a("")
    a("## Scope")
    a(f"- Run: `{args.run_id}` (label={first.get('label')}, variant={first.get('variant')})")
    a(f"- Model: `{first.get('model')}` (digest `{(first.get('digest') or '')[:12]}`), host `{(first.get('config') or {}).get('host','')}`")
    a(f"- Cases in run log: {len(last)}")
    a(f"- Cases in eval report (scored): {len(items)}")
    if args.only_generation_ok:
        a(f"- Filter: ONLY generation-validator `ok` cases counted for eval metrics (excluded {len(excluded_generation)} non-ok/missing cases). Generation failures remain reported above.")
    a("- Layers reported separately: generation validation / independent ability eval / (creature graph eval separate) / human review. No blended score.")
    a("")
    a("## Generation validation (llm_transform)")
    a(f"- Validator status: {dict(gen_status)}")
    a(f"- Result status (model output): {dict(res_status)}")
    a(f"- Top error codes: {err_codes.most_common(10) if err_codes else 'none'}")
    a("")
    a("## Independent ability evaluation (eval-ability, scoped/diagnostic)")
    a(f"- Eval status: {dict(eval_status)}")
    a(f"- Decisions: {dict(decisions)}")
    a(f"- Decision correctness (where reference existed): {dict(decision_correct)}")
    a("")
    a("### Metrics (micro-aggregated over cases with denominator>0; unresolved excluded)")
    for key,label in metric_names:
        t=totals[key]
        a(f"- **{label}**: {fmt_pct(t['num'],t['den'])} | unresolved cases: {t['n_unresolved']}/{t['n_items']}")
    a("")
    a("### Violations / unresolved reasons")
    a(f"- Violation codes: {violation_codes.most_common(15) if violation_codes else 'none'}")
    a(f"- Unresolved kinds: {unresolved_kinds.most_common(15) if unresolved_kinds else 'none'}")
    a("")
    a("## Interpretation guardrails")
    a("- `mapping_decision_accuracy` measures decision only (reconstructed/mapped vs unmappable), not reconstruction quality.")
    a("- Auto semantic precision/recall/F1 are DIAGNOSTIC until extractor calibration against expert-annotated real abilities is complete.")
    a("- `encoded_pf2e_rule_validity_scoped` is scoped encoded-rule conformance only; it is NOT proof of complete PF2e correctness.")
    a("- `pending_balancing_slot_rate` counts intentional balancing placeholders (excluded from LLM responsibility), not missing semantics.")
    a("- Reference-based metrics are unresolved when no human-confirmed reference exists; draft references must be reported separately from gold.")
    a("- Creature-level graph evaluation is separate and not proof of ability-level functional equivalence.")

    text='\n'.join(lines) + '\n'
    print(text)
    if args.out:
        out=Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
        print(f"wrote {out}")

if __name__=='__main__':
    main()
