"""Preliminary unmappable-decision assessment for generation-valid unmappable cases.

Does NOT modify original generation outputs or eval results.
Produces separate evidence: original decision, independent decision, deterministic
PF2e evidence, candidate reconstruction, preliminary assessment.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, re, sys, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(ROOT/'src'))
from context import load_config

EVAL_DIR = ROOT / 'eval'

LABELS = [
    'likely_unmappable',
    'likely_reconstructable',
    'requires_fundamental_redesign',
    'insufficient_source_information',
    'uncertain',
]


def read_jsonl(path):
    if not Path(path).exists(): return []
    return [json.loads(l) for l in Path(path).read_text(encoding='utf-8').splitlines() if l.strip()]


def sha256_obj(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def load_json(p): return json.loads(Path(p).read_text(encoding='utf-8'))


def call_ollama(host, model, messages, schema=None, options=None, think=False, timeout=300):
    import requests
    payload = {'model': model, 'messages': messages, 'stream': False, 'options': options or {}}
    if schema is not None:
        payload['format'] = schema
    payload['think'] = think
    r = requests.post(f'{host.rstrip("/")}/api/chat', json=payload, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    msg = data.get('message', {})
    content = msg.get('content', '')
    parsed = None
    err = None
    try:
        parsed = json.loads(content)
    except Exception as e:
        err = str(e)
    return {
        'ok': err is None,
        'parsed': parsed,
        'raw': content,
        'thinking': msg.get('thinking'),
        'model': data.get('model'),
        'created_at': data.get('created_at'),
        'done_reason': data.get('done_reason'),
        'total_duration': data.get('total_duration'),
        'eval_count': data.get('eval_count'),
        'prompt_eval_count': data.get('prompt_eval_count'),
        'error': err,
    }


def norm(s): return re.sub(r'[^a-z0-9]+',' ',str(s or '').lower()).strip()


def tokenize(s):
    return set(re.findall(r'[a-z0-9]+', norm(s)))


def build_pf2e_evidence_index():
    # Deterministic index from local PF2e data + ontology/rules. No model.
    index = {
        'creatures_by_id': {},
        'ability_name_hits': {}, # token -> [examples]
        'trait_hits': {},
        'ontology_terms': [],
        'rules_terms': [],
    }
    # ontology/rules/mapping spec
    for p, key in [
        (REPO/'cross-ontology-eval/config/ontology_v1.json','ontology_terms'),
        (REPO/'cross-ontology-eval/config/pf2e_rules_v1.json','rules_terms'),
        (REPO/'cross-ontology-eval/config/attribute_mapping_spec_v1.json','ontology_terms'),
    ]:
        if p.exists():
            try:
                d=load_json(p)
                text=json.dumps(d, ensure_ascii=False).lower()
                index[key].append({'path': str(p.relative_to(REPO)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'text': text})
            except Exception:
                pass

    # scan PF2e creature files for ability/trait names (lightweight: load each json, collect stat_block keys/text)
    pf2e_dir = REPO/'cross-ontology-eval/monster_data/pf2e'
    if pf2e_dir.exists():
        for f in pf2e_dir.glob('*.json'):
            if f.name=='manifest.json': continue
            try:
                d=load_json(f)
            except Exception:
                continue
            name=d.get('name')
            sb=d.get('stat_block') or {}
            # collect textual fields
            blob=json.dumps(sb, ensure_ascii=False).lower()
            # extract some common names/sections
            # look for resistance/immunity/weakness/speed/senses/spell-like style keys
            index['creatures_by_id'][d.get('metadata',{}).get('aon_id') or f.stem] = {
                'name': name, 'file': str(f.relative_to(REPO)), 'text': blob[:20000]
            }
    return index


def search_pf2e_evidence(index, case, max_hits=8):
    """Deterministic text/term search for potentially corresponding PF2e mechanics. NOT semantic equivalence proof."""
    ability = str(case.get('source_value') or '')
    attr = str(case.get('source_attribute') or '')
    desc = str(case.get('description') or '')
    q = norm(ability)
    tokens = [t for t in tokenize(ability) if len(t) > 2]
    # also add key phrases
    phrases = []
    for p in [q, norm(attr)]:
        if p and len(p) > 2: phrases.append(p)
    # add known mechanic keywords from ability
    keywords = []
    for kw in ['resistance','immunity','immune','vulnerab','weakness','low light','darkvision','scent','tremorsense','blindsight','blindsense',
               'fast healing','regeneration','damage reduction','spell resistance','spell like','telepathy','frightful presence','pounce','rake','rend','grab','constrict','swallow','trample','breath','poison','disease','gaze','aura','energy drain','negative level','incorporeal','ethereal','turn resistance','stability','rock catching','rock throwing','powerful charge','ferocity','savage']:
        if kw in q or kw in desc.lower():
            keywords.append(kw)
    search_terms = list(dict.fromkeys(phrases + keywords + tokens[:6]))

    hits = []
    # search ontology/rules/mapping specs
    for group in ['ontology_terms','rules_terms']:
        for doc in index.get(group,[]):
            text=doc['text']
            matched=[t for t in search_terms if t and t in text]
            if matched:
                hits.append({'kind':'rules_ontology', 'source':doc['path'], 'matched_terms':matched[:10], 'note':'term match in rules/ontology/spec (not semantic equivalence)'})
    # search target creature PF2e file first
    target_file = case.get('target_pf2e_local_file')
    target_hit = None
    if target_file:
        p = REPO / target_file
        if p.exists():
            text = p.read_text(encoding='utf-8', errors='ignore').lower()
            matched=[t for t in search_terms if t and t in text]
            # extract small snippets around first matches
            snippets=[]
            for t in matched[:5]:
                idx=text.find(t)
                if idx!=-1:
                    start=max(0,idx-80); end=min(len(text), idx+180)
                    snippets.append(re.sub(r'\s+',' ',text[start:end])[:260])
            target_hit={'kind':'target_pf2e_statblock','source':target_file,'matched_terms':matched[:12],'snippets':snippets,'note':'term match in paired PF2e target statblock (not semantic equivalence)'}
            hits.append(target_hit)
    # search a few other PF2e creatures for examples (limited)
    example_hits=[]
    for cid, info in index.get('creatures_by_id',{}).items():
        if target_file and info['file']==target_file: continue
        text=info['text']
        matched=[t for t in search_terms if t and t in text]
        if len(matched) >= max(1, min(2,len(search_terms))):
            example_hits.append({'creature':info['name'],'file':info['file'],'matched_terms':matched[:8]})
        if len(example_hits)>=max_hits: break
    if example_hits:
        hits.append({'kind':'pf2e_corpus_examples','matches':example_hits,'note':'name/term matches in other PF2e statblocks; examples only, not equivalence proof'})
    return {'search_terms': search_terms, 'hits': hits, 'target_statblock_match': target_hit}


DECISION_SCHEMA = {
    "type":"object",
    "additionalProperties": False,
    "required":["decision","confidence","rationale","pf2e_mechanics_considered","needs_redesign","insufficient_source"],
    "properties":{
        "decision":{"type":"string","enum":["mappable","unmappable","uncertain"]},
        "confidence":{"type":"string","enum":["low","medium","high"]},
        "rationale":{"type":"string"},
        "pf2e_mechanics_considered":{"type":"array","items":{"type":"string"}},
        "needs_redesign":{"type":"boolean"},
        "insufficient_source":{"type":"boolean"}
    }
}

RECON_SCHEMA = {
    "type":"object",
    "additionalProperties": False,
    "required":["can_reconstruct","candidate_name","candidate_action","candidate_effect","candidate_traits","pf2e_notes","unsupported_or_missing"],
    "properties":{
        "can_reconstruct":{"type":"boolean"},
        "candidate_name":{"type":"string"},
        "candidate_action":{"type":"string"},
        "candidate_effect":{"type":"string"},
        "candidate_traits":{"type":"array","items":{"type":"string"}},
        "pf2e_notes":{"type":"string"},
        "unsupported_or_missing":{"type":"array","items":{"type":"string"}}
    }
}


def independent_decision(host, model, case, think=False):
    # Must NOT receive first model decision/explanation.
    desc = case.get('description','')
    sb = case.get('stat_block_fields',{})
    system = (
        "You are assessing whether a D&D 3.5e monster ability can be represented as a Pathfinder 2e monster ability. "
        "Answer conservatively. Do NOT guess missing rules. Do NOT use PF2e target statblocks. "
        "Return only JSON matching the schema."
    )
    user = (
        f"Source creature (anonymized): [MONSTER]\n"
        f"Source ability attribute: {case.get('source_attribute')}\n"
        f"Source ability value/name: {case.get('source_value')}\n"
        f"Stat block context: {json.dumps(sb, ensure_ascii=False)}\n"
        f"Source description/context: {desc[:4000]}\n\n"
        "Question: Is this ability mappable into PF2e mechanics as a monster ability/spell-like effect, "
        "or unmappable/requires fundamental redesign/insufficient source? Consider PF2e mechanics broadly."
    )
    return call_ollama(host, model, [{"role":"system","content":system},{"role":"user","content":user}], schema=DECISION_SCHEMA, options={"temperature":0,"seed":42,"num_predict":500}, think=think)


def candidate_reconstruction(host, model, case, evidence_summary, think=False):
    desc = case.get('description','')
    sb = case.get('stat_block_fields',{})
    system = (
        "You propose a conservative PF2e candidate reconstruction for a D&D 3.5e source ability. "
        "Use only source info; do not invent numbers. If not reconstructable, set can_reconstruct=false and explain in pf2e_notes. "
        "Return only JSON."
    )
    user = (
        f"Source ability name: {case.get('source_value')}\n"
        f"Attribute: {case.get('source_attribute')}\n"
        f"Stat block: {json.dumps(sb, ensure_ascii=False)}\n"
        f"Source description: {desc[:3000]}\n"
        f"Deterministic PF2e evidence (term matches only, not proof): {json.dumps(evidence_summary)[:2000]}\n"
    )
    return call_ollama(host, model, [{"role":"system","content":system},{"role":"user","content":user}], schema=RECON_SCHEMA, options={"temperature":0,"seed":42,"num_predict":700}, think=think)


def preliminary_label(original, independent, evidence, recon):
    """Conservative preliminary label. Model agreement is NOT ground truth."""
    orig = (original or {}).get('status')  # unmappable
    indep = (independent.get('parsed') or {}) if independent else {}
    indep_dec = indep.get('decision')
    needs_redesign = bool(indep.get('needs_redesign'))
    insufficient = bool(indep.get('insufficient_source'))
    can_recon = bool((recon.get('parsed') or {}).get('can_reconstruct')) if recon else False
    has_target_match = bool((evidence or {}).get('target_statblock_match',{}).get('matched_terms'))
    has_any_hit = bool((evidence or {}).get('hits'))

    # Conservative rules
    if insufficient:
        return 'insufficient_source_information', 'independent model flagged insufficient source information'
    if indep_dec == 'mappable' and can_recon:
        return 'likely_reconstructable', 'independent model judged mappable and produced candidate reconstruction (preliminary; no expert confirmation)'
    if indep_dec == 'mappable' and not can_recon:
        return 'requires_fundamental_redesign', 'independent model judged mappable but no safe candidate reconstruction produced'
    if indep_dec == 'unmappable' and orig == 'unmappable' and not has_target_match:
        return 'likely_unmappable', 'both models judged unmappable and no target-statblock term match found (still preliminary)'
    if indep_dec == 'unmappable' and has_target_match:
        return 'uncertain', 'original unmappable but deterministic target-statblock term match exists; needs expert review'
    if needs_redesign:
        return 'requires_fundamental_redesign', 'independent model indicated redesign needed'
    if indep_dec == 'uncertain':
        return 'uncertain', 'independent model uncertain'
    return 'uncertain', 'insufficient agreement/evidence for a stronger preliminary label'


def assess_reconstruction_quality(recon_parsed, case):
    if not recon_parsed or not recon_parsed.get('can_reconstruct'):
        return {
            'functional_preservation': 'n/a',
            'required_redesign': 'n/a',
            'unsupported_invention_risk': 'n/a',
            'apparent_pf2e_compatibility': 'n/a',
            'notes': 'No candidate reconstruction produced.'
        }
    unsupported = recon_parsed.get('unsupported_or_missing') or []
    effect = (recon_parsed.get('candidate_effect') or '').lower()
    has_numbers = bool(re.search(r'\b\d+\b', effect))
    return {
        'functional_preservation': 'unknown_preliminary (no expert reference)',
        'required_redesign': 'possible' if unsupported else 'unknown',
        'unsupported_invention_risk': 'high' if has_numbers else ('medium' if unsupported else 'low_preliminary'),
        'apparent_pf2e_compatibility': 'unknown_preliminary (no rule-by-rule expert confirmation)',
        'notes': f"Candidate produced; unsupported/missing listed by model: {unsupported[:5]}"
    }


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--run-id', default='20261215Tfull1')
    ap.add_argument('--runs-log', default=str(ROOT/'logs/runs.jsonl'))
    ap.add_argument('--cases', default=str(ROOT/'data/cat3_full_identical_cases.jsonl'))
    ap.add_argument('--host', default=os.environ.get('OLLAMA_HOST','http://172.17.0.1:11434'))
    ap.add_argument('--model', default=os.environ.get('OLLAMA_MODEL','qwen3.5:9b'))
    ap.add_argument('--think', default='false', choices=['true','false'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out-dir', default=str(EVAL_DIR/'unmappable_assessment'))
    ap.add_argument('--resume', action='store_true')
    args=ap.parse_args()

    out_dir=Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir/'unmappable_assessment.json'
    out_csv = out_dir/'unmappable_assessment.csv'
    out_md = out_dir/'unmappable_assessment_report.md'
    out_short = out_dir/'unmappable_review_shortlist.md'

    runs=read_jsonl(args.runs_log)
    case_rows={c['case_id']:c for c in read_jsonl(args.cases)}
    targets=[]
    for r in runs:
        if r.get('run_id')!=args.run_id: continue
        if r.get('status')!='ok': continue
        res=r.get('result') or {}
        if res.get('status')!='unmappable': continue
        c=case_rows.get(r['case_id'])
        if not c: continue
        targets.append((r,c))
    if args.limit>0: targets=targets[:args.limit]
    print(f'cases to assess: {len(targets)}')

    # provenance
    cfg=load_config()
    prov={
        'analysis': 'preliminary_unmappable_decision_assessment',
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'source_run_id': args.run_id,
        'source_runs_log': str(Path(args.runs_log).resolve()),
        'source_cases': str(Path(args.cases).resolve()),
        'independent_model': args.model,
        'independent_model_host': args.host,
        'independent_model_think': args.think=='true',
        'independent_model_options': {'temperature':0,'seed':42,'num_predict_decision':500,'num_predict_reconstruction':700},
        'original_model_from_run': None,
        'config_hash': sha256_obj(cfg),
        'script': 'llm_transform/src/assess_unmappable.py',
        'notes': [
            'Original generation outputs and eval results were not modified.',
            'Independent model did not receive first model decision or explanation.',
            'PF2e evidence is deterministic term/name matching only; not semantic equivalence proof.',
            'Model agreement is not ground truth. No accuracy/precision claimed without expert-confirmed references.'
        ]
    }

    # model digests from /api/tags
    try:
        import requests
        tags=requests.get(f"{args.host.rstrip('/')}/api/tags",timeout=30).json().get('models',[])
        for m in tags:
            if m.get('name')==args.model or m.get('model')==args.model:
                prov['independent_model_digest']=m.get('digest')
                prov['independent_model_details']=m.get('details')
                break
    except Exception as e:
        prov['independent_model_digest_error']=str(e)

    if targets:
        prov['original_model_from_run']=targets[0][0].get('model')
        prov['original_model_digest_from_run']=targets[0][0].get('digest')

    # build evidence index once
    print('building PF2e evidence index...')
    index = build_pf2e_evidence_index()
    prov['pf2e_index']={'creatures_indexed': len(index.get('creatures_by_id',{})), 'rules_docs': [d['path'] for d in index.get('rules_terms',[])+index.get('ontology_terms',[])], 'rules_docs_sha256': {d['path']:d['sha256'] for d in index.get('rules_terms',[])+index.get('ontology_terms',[])}}

    existing={}
    if args.resume and out_json.exists():
        try:
            old=load_json(out_json)
            for rec in old.get('records',[]):
                existing[rec['case_id']]=rec
            print('resuming, existing',len(existing))
        except Exception:
            pass

    records=list(existing.values())
    done_ids=set(existing.keys())
    for i,(run_rec, case) in enumerate(targets,1):
        cid=case['case_id']
        if cid in done_ids:
            continue
        original={
            'decision': (run_rec.get('result') or {}).get('status'),
            'explanation': (run_rec.get('result') or {}).get('unmappable_reason'),
            'preserved_function': (run_rec.get('result') or {}).get('preserved_function'),
            'validator_status': run_rec.get('status'),
            'model': run_rec.get('model'),
            'digest': run_rec.get('digest'),
            'run_id': run_rec.get('run_id'),
        }
        evidence = search_pf2e_evidence(index, case)
        indep = independent_decision(args.host, args.model, case, think=(args.think=='true'))
        recon = None
        if (indep.get('parsed') or {}).get('decision') in ('mappable','uncertain'):
            recon = candidate_reconstruction(args.host, args.model, case, {'search_terms':evidence['search_terms'],'target_match_terms':(evidence.get('target_statblock_match') or {}).get('matched_terms',[])[:8]}, think=(args.think=='true'))
        label, label_reason = preliminary_label(original, indep, evidence, recon)
        quality = assess_reconstruction_quality((recon or {}).get('parsed'), case)
        rec={
            'case_id': cid,
            'source_creature_id': case.get('source_creature_id'),
            'source_ability_id': case.get('source_ability_id'),
            'source_attribute': case.get('source_attribute'),
            'source_ability_name': case.get('source_value'),
            'pair_verification_status': case.get('pair_verification_status'),
            'target_pf2e_name': case.get('target_pf2e_name'),
            'original_source_text_excerpt': (case.get('description') or '')[:500],
            'evidence': {
                'original_model_decision': original,
                'independent_model_decision': {
                    'parsed': indep.get('parsed'),
                    'raw': indep.get('raw'),
                    'ok': indep.get('ok'),
                    'error': indep.get('error'),
                    'model': indep.get('model'),
                    'done_reason': indep.get('done_reason'),
                    'prompt_eval_count': indep.get('prompt_eval_count'),
                    'eval_count': indep.get('eval_count'),
                },
                'deterministic_pf2e_evidence': evidence,
                'candidate_reconstruction': {
                    'parsed': (recon or {}).get('parsed'),
                    'raw': (recon or {}).get('raw'),
                    'ok': (recon or {}).get('ok') if recon else None,
                    'error': (recon or {}).get('error') if recon else None,
                    'model': (recon or {}).get('model') if recon else None,
                } if recon else None,
            },
            'preliminary_assessment': {
                'label': label,
                'label_reason': label_reason,
                'reconstruction_quality': quality,
                'warning': 'PRELIMINARY ONLY. No expert-confirmed reference. Model agreement is not ground truth.'
            }
        }
        records.append(rec)
        done_ids.add(cid)
        # incremental save
        out_json.write_text(json.dumps({'provenance':prov,'records':records}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(f'[{i}/{len(targets)}] {cid} -> {label}', flush=True)

    # final outputs
    prov['n_records']=len(records)
    prov['label_counts']=dict(Counter(r['preliminary_assessment']['label'] for r in records))
    out_json.write_text(json.dumps({'provenance':prov,'records':records}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    # CSV
    fields=['case_id','source_creature_id','source_ability_id','source_ability_name','source_attribute','pair_verification_status','target_pf2e_name','original_decision','original_explanation','independent_decision','independent_confidence','independent_needs_redesign','independent_insufficient_source','target_statblock_term_match_count','candidate_can_reconstruct','preliminary_label','label_reason']
    with out_csv.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for r in records:
            ev=r['evidence']; indep=(ev['independent_model_decision'].get('parsed') or {})
            recon=((ev.get('candidate_reconstruction') or {}).get('parsed') or {})
            tm=(ev['deterministic_pf2e_evidence'].get('target_statblock_match') or {})
            w.writerow({
                'case_id':r['case_id'],'source_creature_id':r['source_creature_id'],'source_ability_id':r['source_ability_id'],
                'source_ability_name':r['source_ability_name'],'source_attribute':r['source_attribute'],'pair_verification_status':r['pair_verification_status'],
                'target_pf2e_name':r['target_pf2e_name'],
                'original_decision':ev['original_model_decision'].get('decision'),
                'original_explanation':(ev['original_model_decision'].get('explanation') or '')[:300],
                'independent_decision':indep.get('decision'),'independent_confidence':indep.get('confidence'),
                'independent_needs_redesign':indep.get('needs_redesign'),'independent_insufficient_source':indep.get('insufficient_source'),
                'target_statblock_term_match_count':len(tm.get('matched_terms') or []),
                'candidate_can_reconstruct':recon.get('can_reconstruct') if ev.get('candidate_reconstruction') else '',
                'preliminary_label':r['preliminary_assessment']['label'],'label_reason':r['preliminary_assessment']['label_reason'],
            })

    # shortlist: prioritize disagreements / uncertain / has target match / likely reconstructable
    def score(r):
        lab=r['preliminary_assessment']['label']
        ev=r['evidence']; indep=(ev['independent_model_decision'].get('parsed') or {})
        tm=len(((ev['deterministic_pf2e_evidence'].get('target_statblock_match') or {}).get('matched_terms') or []))
        s=0
        if lab=='likely_reconstructable': s+=5
        if lab=='uncertain': s+=4
        if lab=='requires_fundamental_redesign': s+=3
        if indep.get('decision')=='mappable': s+=3
        if tm>0: s+=2
        if lab=='insufficient_source_information': s+=1
        return -s
    shortlist=sorted(records, key=score)[:20]

    # markdown report
    lines=[]
    a=lines.append
    a('# Preliminary Unmappable-Decision Assessment (run 20261215Tfull1)')
    a('')
    a('**PRELIMINARY ONLY.** No expert-confirmed references. Model agreement is not ground truth. Deterministic PF2e evidence is term/name matching only, not semantic equivalence proof. No accuracy/precision claimed.')
    a('')
    a('## Scope')
    a(f"- Source run: `{args.run_id}` (generation-valid `ok` cases where original result was `unmappable`)")
    a(f"- Cases assessed: {len(records)}")
    a(f"- Original model: {prov.get('original_model_from_run')} (digest {prov.get('original_model_digest_from_run')})")
    a(f"- Independent model: {prov.get('independent_model')} (digest {prov.get('independent_model_digest')}) host={prov.get('independent_model_host')} think={prov.get('independent_model_think')}")
    a(f"- Config hash: {prov.get('config_hash')}")
    a('')
    a('## Aggregate preliminary labels')
    for k,v in Counter(r['preliminary_assessment']['label'] for r in records).most_common():
        a(f'- {k}: {v}')
    a('')
    a('## Independent model decision (separate from original)')
    a(str(dict(Counter(((r["evidence"]["independent_model_decision"].get("parsed") or {}).get("decision")) for r in records).most_common())))
    a('')
    a('## Original vs independent (agreement is NOT ground truth)')
    ct=Counter()
    for r in records:
        o=r['evidence']['original_model_decision'].get('decision')
        i=(r['evidence']['independent_model_decision'].get('parsed') or {}).get('decision')
        ct[(o,i)]+=1
    for k,v in ct.most_common(): a(f'- original={k[0]} / independent={k[1]}: {v}')
    a('')
    a('## Evidence layers (kept separate)')
    a('- Original model decision/explanation: from run log (unchanged).')
    a('- Independent model decision: second model, no original decision/explanation given.')
    a('- Deterministic PF2e evidence: term/name matches in target statblock + ontology/rules/spec; NOT semantic equivalence.')
    a('- Candidate reconstruction: independent model proposal when mappable/uncertain; NOT validated.')
    a('- Preliminary assessment: conservative label only.')
    a('')
    a('## Shortlist for expert review (15-20)')
    for r in shortlist:
        indep=(r['evidence']['independent_model_decision'].get('parsed') or {})
        tm=len(((r['evidence']['deterministic_pf2e_evidence'].get('target_statblock_match') or {}).get('matched_terms') or []))
        a(f"- {r['case_id']} | {r['source_ability_name']} | label={r['preliminary_assessment']['label']} | indep={indep.get('decision')} | target-term-matches={tm}")
    a('')
    a('## Provenance')
    a(f"- Generated at: {prov.get('generated_at')}")
    a(f"- Source runs log: `{prov.get('source_runs_log')}`")
    a(f"- Source cases: `{prov.get('source_cases')}`")
    a(f"- PF2e index: {prov.get('pf2e_index')}")
    a('')
    a('## Caveats')
    for n in prov['notes']: a(f'- {n}')
    out_md.write_text('\n'.join(lines)+'\n', encoding='utf-8')

    # shortlist md
    sl=[]
    sl.append('# Unmappable-review shortlist (preliminary)')
    sl.append('')
    sl.append('Select for expert review. Preliminary labels only.')
    sl.append('')
    for r in shortlist:
        ev=r['evidence']; indep=(ev['independent_model_decision'].get('parsed') or {})
        recon=((ev.get('candidate_reconstruction') or {}).get('parsed') or {})
        tm=(ev['deterministic_pf2e_evidence'].get('target_statblock_match') or {})
        sl.append(f"## {r['case_id']}")
        sl.append(f"- Source: {r['source_creature_id']} / {r['source_ability_name']} ({r['source_attribute']})")
        sl.append(f"- Original decision: {ev['original_model_decision'].get('decision')} — {(ev['original_model_decision'].get('explanation') or '')[:250]}")
        sl.append(f"- Independent decision: {indep.get('decision')} ({indep.get('confidence')}) — {(indep.get('rationale') or '')[:250]}")
        sl.append(f"- Deterministic PF2e evidence: target-term-matches={len(tm.get('matched_terms') or [])} terms={tm.get('matched_terms')[:8]}")
        sl.append(f"- Candidate reconstruction: {recon.get('can_reconstruct') if ev.get('candidate_reconstruction') else None} | {(recon.get('candidate_effect') or recon.get('pf2e_notes') or '')[:250]}")
        sl.append(f"- Preliminary label: {r['preliminary_assessment']['label']} ({r['preliminary_assessment']['label_reason']})")
        sl.append('')
    out_short.write_text('\n'.join(sl)+'\n', encoding='utf-8')

    print('WROTE', out_json)
    print('WROTE', out_csv)
    print('WROTE', out_md)
    print('WROTE', out_short)
    print('labels', prov['label_counts'])

if __name__=='__main__':
    main()
