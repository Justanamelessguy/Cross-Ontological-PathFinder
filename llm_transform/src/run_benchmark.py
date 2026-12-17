"""Run Cat-3 benchmark generation over real extracted benchmark cases.

Reproducible, resumable. Does NOT pass PF2e reference/annotations to the model.
"""
from __future__ import annotations
import argparse, json, os, sys, time
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT/'src'))
from context import load_config, build_context
from evalcfg import eval_hash
from library import excluded_monsters, library_usage, schema_with_candidates, load_candidates, apply_candidate
from prompts import build_messages, prompt_hash
from repair import generate_validated
from run import attempt_record, schema_hash


def read_jsonl(path: Path):
    if not path.exists(): return []
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--cases', default=str(ROOT/'data/cat3_benchmark_cases.jsonl'))
    ap.add_argument('--host', default=os.environ.get('OLLAMA_HOST','http://172.17.0.1:11434'))
    ap.add_argument('--model', default=os.environ.get('OLLAMA_MODEL','qwen3.5:9b'))
    ap.add_argument('--label', default='silver_benchmark_qwen35_9b')
    ap.add_argument('--variant', default='baseline')
    ap.add_argument('--split', choices=['all','dev','test'], default='all')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--run-id', default=None, help='resume into existing run id')
    ap.add_argument('--max-tries', type=int, default=2)
    ap.add_argument('--think', default='false', choices=['true','false','none'])
    ap.add_argument('--num-predict', type=int, default=1400)
    args=ap.parse_args()

    cfg = load_config()
    cfg['model']['host']=args.host
    cfg['model']['name']=args.model
    cfg['model']['options'] = {**cfg['model'].get('options',{}), 'temperature':0,'seed':42,'num_ctx':8192,'num_predict':args.num_predict}
    if args.think!='none':
        cfg['model']['think'] = (args.think=='true')
    cfg['pipeline'].update({'strategy':'zero_shot','max_tries':args.max_tries,'anonymize':True,'use_candidates':False})

    schema = json.loads((ROOT / cfg['paths']['schema']).read_text(encoding='utf-8'))
    cases = read_jsonl(Path(args.cases))
    if args.split!='all':
        cases=[c for c in cases if c.get('split')==args.split]
    # only cat3
    cases=[c for c in cases if str(c.get('mapping_category','')).strip()=='3']
    if args.limit>0:
        cases=cases[:args.limit]

    log_path = ROOT / cfg['paths']['runs_log']
    log_path.parent.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')

    done=set()
    if args.run_id and log_path.exists():
        for r in read_jsonl(log_path):
            if r.get('run_id')==run_id:
                done.add(r.get('case_id'))

    pending=[c for c in cases if c['case_id'] not in done]
    print(f'run_id={run_id} label={args.label} model={args.model} host={args.host} total={len(cases)} pending={len(pending)} done={len(done)}')
    statuses=Counter()
    for i, case in enumerate(pending, 1):
        pipeline=cfg['pipeline']
        ctx, ctx_meta = build_context(case, anonymize=pipeline['anonymize'])
        exclude = excluded_monsters(case['monster_id'])
        messages = build_messages(ctx, schema, pipeline['strategy'], exclude_monsters=exclude, anonymize=pipeline['anonymize'], candidates=None)
        out = generate_validated(messages, schema, cfg, max_tries=pipeline['max_tries'], model=cfg['model']['name'], post=None)
        first = out['attempts'][0]['result']
        rec = {
            'run_id': run_id, 'label': args.label, 'variant': args.variant, 'eval_hash': eval_hash(),
            'timestamp': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'case_id': case['case_id'], 'source_creature_id': case.get('source_creature_id',''),
            'target_creature_id': case.get('target_creature_id',''), 'source_ability_id': case.get('source_ability_id',''),
            'mapping_category': case.get('mapping_category',''), 'split': case.get('split',''),
            'status': out['status'], 'result': out['parsed'],
            'model': first['model'], 'digest': first['digest'], 'ollama_version': first['ollama_version'],
            'config': {'strategy': pipeline['strategy'], 'max_tries': pipeline['max_tries'], 'anonymize': pipeline['anonymize'], 'use_candidates': pipeline['use_candidates'], 'options': first['options'], 'think': cfg['model'].get('think'), 'host': cfg['model']['host']},
            'prompt_hash': prompt_hash(messages), 'schema_hash': schema_hash(schema),
            'library': library_usage(pipeline['strategy'], pipeline['use_candidates'], exclude),
            'context_meta': ctx_meta, 'extract_flags': case.get('flags',[]),
            'attempts': [attempt_record(a) for a in out['attempts']],
        }
        with log_path.open('a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        statuses[rec['status']] += 1
        n_err=len(rec['attempts'][-1]['errors'])
        secs=sum(a['seconds'] or 0 for a in rec['attempts'])
        print(f"[{i}/{len(pending)}] {case['case_id']} {rec['status']} tries={len(rec['attempts'])} errs={n_err} {secs:.1f}s", flush=True)
    print('RUN_ID=', run_id)
    print('statuses=', dict(statuses))

if __name__=='__main__':
    main()
