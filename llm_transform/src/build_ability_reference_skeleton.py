"""Create a versioned DRAFT ability-reference skeleton for benchmark cases.

No correspondences are invented. All reference-dependent fields remain unresolved
until a human reviewer fills them in. Draft != gold.
"""
from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / 'llm_transform/data/cat3_benchmark_cases.jsonl'
OUT = ROOT / 'llm_transform/eval/ability_references_draft_v1.json'

def main():
    cases=[json.loads(l) for l in CASES.read_text().splitlines() if l.strip()]
    anns=[]
    for c in cases:
        anns.append({
            'case_id': c['case_id'],
            'source_creature_id': c['source_creature_id'],
            'source_ability_id': c['source_ability_id'],
            'mapping_category': 3,
            'source_ability_name': c['source_value'],
            'source_attribute': c['source_attribute'],
            'target_reference_id': c.get('target_creature_id'),
            'target_pf2e_name': c.get('target_pf2e_name'),
            'expected_decision': None,  # human-confirmed only
            'component_correspondences': [],
            'evidence': {
                'source_statblock_file': c.get('source_local_file'),
                'source_description_excerpt': (c.get('description') or '')[:400],
                'target_statblock_file': c.get('target_pf2e_local_file'),
                'target_ability_ids': [],
                'notes': ''
            },
            'review_status': 'draft_unreviewed',
            'reviewer': None,
            'reviewed_at': None,
        })
    doc={
        'semantic_references_version':'1.0.0-draft',
        'status':'draft',
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'notes': [
            'DRAFT ONLY. No human-confirmed correspondences. Do not use for reference-based metrics as gold.',
            'expected_decision/component_correspondences must be filled by human reviewers.',
            'Unresolved/ambiguous correspondences must remain explicit; do not infer from names alone.'
        ],
        'annotations': anns,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('cases',len(anns),'wrote',OUT)

if __name__=='__main__':
    main()
