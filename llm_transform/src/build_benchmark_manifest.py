"""Build a reproducible benchmark manifest for Cat-3 LLM evaluation.

Uses real source data from cross-ontology-eval/monster_data and the human/LLM
review artifacts in cross-ontology-eval/monster_equivalences_llm.

No source records are reconstructed from review previews.
"""
from __future__ import annotations

import json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
EQUIV = ROOT / 'cross-ontology-eval/monster_equivalences_llm'
DND_DIR = ROOT / 'cross-ontology-eval/monster_data/dnd35_expanded'
PF2E_DIR = ROOT / 'cross-ontology-eval/monster_data/pf2e'
OUT = ROOT / 'llm_transform/eval/benchmark_manifest.json'


def load_json(p): return json.loads(Path(p).read_text(encoding='utf-8'))

def norm(s): return re.sub(r'[^a-z0-9]+','_',str(s or '').lower()).strip('_')

def has_interesting(values):
    if values is None: return False
    if isinstance(values, str): values=[values]
    for v in values:
        v=str(v).strip()
        if not v or v=='—' or v.lower() in ('none','no','n/a'): continue
        return True
    return False

def main():
    identical = load_json(EQUIV/'identical.json')
    denied = load_json(EQUIV/'denied.json')
    best = load_json(EQUIV/'llm_best_guess.json')

    # index real data
    dnd_by_name={}
    for f in DND_DIR.glob('*.json'):
        if f.name=='manifest.json': continue
        d=load_json(f)
        name=d.get('name')
        if name: dnd_by_name[name]=f
    pf2e_by_id={}
    for f in PF2E_DIR.glob('*.json'):
        if f.name=='manifest.json': continue
        d=load_json(f)
        m=re.search(r'ID=(\d+)', d.get('page_url') or '')
        if m: pf2e_by_id[f'creature-{m.group(1)}']=f

    rows=[]
    # verified/provisional from identical.json
    for x in identical:
        dnd_name=x.get('dnd_name'); pf2e_id=x.get('pf2e_id')
        dnd_file=dnd_by_name.get(dnd_name)
        pf2e_file=pf2e_by_id.get(pf2e_id)
        reviewed = bool(x.get('reviewed_at'))
        # verification status: reviewed_at => human-reviewed approval record exists; else llm-proposed identical (not human-verified)
        verification = 'human_reviewed_identical' if reviewed else 'llm_identical_unreviewed'
        sa=sq=None; cat3=False; dnd_missing=[]; pf2e_missing=[]
        if dnd_file:
            d=load_json(dnd_file)
            sb=d.get('stat_block',{})
            sa=sb.get('Special Attacks'); sq=sb.get('Special Qualities')
            cat3 = has_interesting(sa) or has_interesting(sq)
        else:
            dnd_missing.append('dnd35_expanded source file not found by exact name')
        if not pf2e_file:
            pf2e_missing.append('pf2e source file not found by creature id')
        exclusions=[]
        if not dnd_file: exclusions.append('missing_dnd_source')
        if not pf2e_file: exclusions.append('missing_pf2e_source')
        if dnd_file and not cat3: exclusions.append('no_cat3_candidate_special_ability_fields')
        if not reviewed: exclusions.append('not_human_reviewed')
        rows.append({
            'pair_key': f"dnd:{dnd_name}||pf2e:{pf2e_id}",
            'verification_status': verification,
            'decision': 'identical_candidate',
            'reviewed_at': x.get('reviewed_at'),
            'review_confidence': x.get('confidence'),
            'review_reason': x.get('reason'),
            'source': {'system':'dnd35','creature_name':dnd_name,'url':x.get('dnd_url'),'local_file': str(dnd_file.relative_to(ROOT)) if dnd_file else None},
            'target': {'system':'pf2e','creature_name':x.get('pf2e_name'),'pf2e_id':pf2e_id,'url':x.get('pf2e_url'),'local_file': str(pf2e_file.relative_to(ROOT)) if pf2e_file else None,'aon_id': pf2e_id},
            'has_cat3_candidate': cat3,
            'special_attacks': sa,
            'special_qualities': sq,
            'eligible_for_cat3_benchmark': reviewed and dnd_file is not None and pf2e_file is not None and cat3,
            'exclusions': exclusions,
            'provenance': {'equivalence_source':'cross-ontology-eval/monster_equivalences_llm/identical.json'}
        })

    # denied pairs are human-reviewed negative decisions (kept for completeness/audit)
    for x in denied:
        dnd_name=x.get('dnd_name'); pf2e_id=x.get('pf2e_id')
        dnd_file=dnd_by_name.get(dnd_name)
        pf2e_file=pf2e_by_id.get(pf2e_id)
        rows.append({
            'pair_key': f"dnd:{dnd_name}||pf2e:{pf2e_id}",
            'verification_status': 'human_reviewed_denied',
            'decision': 'denied',
            'reviewed_at': x.get('reviewed_at'),
            'review_confidence': x.get('confidence'),
            'review_reason': x.get('reason'),
            'source': {'system':'dnd35','creature_name':dnd_name,'url':x.get('dnd_url'),'local_file': str(dnd_file.relative_to(ROOT)) if dnd_file else None},
            'target': {'system':'pf2e','creature_name':x.get('pf2e_name'),'pf2e_id':pf2e_id,'url':x.get('pf2e_url'),'local_file': str(pf2e_file.relative_to(ROOT)) if pf2e_file else None,'aon_id': pf2e_id},
            'has_cat3_candidate': None,
            'special_attacks': None,
            'special_qualities': None,
            'eligible_for_cat3_benchmark': False,
            'exclusions': ['human_reviewed_denied'],
            'provenance': {'equivalence_source':'cross-ontology-eval/monster_equivalences_llm/denied.json'}
        })

    eligible=[r for r in rows if r['eligible_for_cat3_benchmark']]
    manifest={
        'manifest_version':'1.0.0',
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'notes': [
            'Human-reviewed means a reviewed_at decision exists in monster_equivalences_llm artifacts. identical.json entries without reviewed_at are LLM-proposed and NOT treated as human-verified.',
            'Denied pairs are included for audit but excluded from benchmark.',
            'Cat-3 candidacy is a heuristic based on presence of non-empty Special Attacks/Qualities; final Cat-3 classification remains a mapping decision and unresolved where unclear.',
            'No source records reconstructed from review previews; all local_file paths point to real monster_data files.'
        ],
        'summary': {
            'total_rows': len(rows),
            'human_reviewed_identical': sum(1 for r in rows if r['verification_status']=='human_reviewed_identical'),
            'llm_identical_unreviewed': sum(1 for r in rows if r['verification_status']=='llm_identical_unreviewed'),
            'human_reviewed_denied': sum(1 for r in rows if r['verification_status']=='human_reviewed_denied'),
            'eligible_for_cat3_benchmark': len(eligible),
            'eligible_human_reviewed_identical_with_cat3_and_both_files': len(eligible),
        },
        'rows': rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest['summary'], indent=2))
    print('wrote', OUT)

if __name__=='__main__':
    main()
