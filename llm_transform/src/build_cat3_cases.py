"""Build Cat-3 ability cases from the benchmark manifest using REAL source data.

Reads dnd35_expanded monster JSON files (real extracted data). Does NOT reconstruct
from review previews.

Heuristic: non-empty entries in stat_block['Special Attacks'/'Special Qualities']
are treated as Cat-3 candidates (special abilities requiring semantic reconstruction),
excluding placeholders ('—', 'None', 'See text' only when no named ability context).
Each named ability token becomes a case; the full description is included as source.
"""
from __future__ import annotations

import csv, json, re, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'llm_transform/eval/benchmark_manifest.json'
OUT_JSONL = ROOT / 'llm_transform/data/cat3_benchmark_cases.jsonl'
OUT_CSV = ROOT / 'llm_transform/cases_cat3_benchmark.csv'


def load_json(p): return json.loads(Path(p).read_text(encoding='utf-8'))

def norm(s): return re.sub(r'[^a-z0-9]+','_',str(s or '').lower()).strip('_')

def clean(s:str)->str:
    s=s.split('The Hypertext d20 SRD')[0]
    s=re.sub(r'\s+',' ',s)
    s=re.sub(r'\(\s+','(',s); s=re.sub(r'\s+\)',')',s)
    s=re.sub(r'\s+([,.;:!?])',r'\1',s)
    return s.strip()

SKIP_VALUES = {'—','-','none','n/a','no','nil'}

def split_abilities(values):
    # values is list or str
    if values is None: return []
    if isinstance(values,str): values=[values]
    out=[]
    for v in values:
        v=str(v).strip()
        if not v: continue
        # split on commas but keep parenthesized content
        parts=[]; buf=[]; depth=0
        for ch in v:
            if ch=='(' : depth+=1
            if ch==')' : depth=max(0,depth-1)
            if ch==',' and depth==0:
                parts.append(''.join(buf).strip()); buf=[]
            else:
                buf.append(ch)
        if buf: parts.append(''.join(buf).strip())
        for p in parts:
            p=p.strip().rstrip('.')
            if not p: continue
            if p.lower() in SKIP_VALUES: continue
            if p.lower().startswith('see text'): # keep as marker? skip as unnameable
                out.append({'name': p, 'skip': True, 'reason':'see_text_only'})
                continue
            out.append({'name': p, 'skip': False, 'reason':None})
    return out


def ability_id(source_creature_id, ability_name, source_text):
    basis={'source_creature_id':source_creature_id,'ability_name':norm(ability_name),'source_text':source_text or ''}
    return 'abl:' + hashlib.sha256(json.dumps(basis,ensure_ascii=False,sort_keys=True).encode('utf-8')).hexdigest()[:16]


def main():
    manifest=load_json(MANIFEST)
    eligible=[r for r in manifest['rows'] if r.get('eligible_for_cat3_benchmark')]
    cases=[]
    for row in eligible:
        dnd_path=ROOT / row['source']['local_file']
        d=load_json(dnd_path)
        sb=d.get('stat_block',{})
        desc=clean(d.get('description',''))
        creature_name=d.get('name') or row['source']['creature_name']
        source_creature_id=norm(creature_name) or norm(row['source']['creature_name'])
        target_creature_id=row['target'].get('pf2e_id') or ''
        # context fields like extract.py
        context_keys=['Size/Type','Special Attacks','Special Qualities','Full Attack','Space/Reach']
        stat_block_fields={}
        for k in context_keys:
            vals=sb.get(k,[])
            if isinstance(vals,str): vals=[vals]
            stat_block_fields[k]=[clean(str(v)) for v in vals]

        for attr in ['Special Attacks','Special Qualities']:
            abilities=split_abilities(sb.get(attr))
            for ab in abilities:
                name=ab['name']
                # base term for matching in description
                term=re.split(r'\s+\d', name)[0].lower().strip()
                flags=[]
                if ab['skip']: flags.append(f"skipped_candidate:{ab['reason']}")
                if term and term not in desc.lower():
                    flags.append('term_not_in_description')
                # source_value_not_in_stat_block check
                attr_text=' '.join(str(v) for v in (sb.get(attr) or []))
                if name.lower() not in attr_text.lower():
                    flags.append('source_value_not_in_stat_block')
                case_id = f"{norm(creature_name)}__{norm(attr)}__{norm(name)[:60]}"
                src_ab_id = ability_id(source_creature_id, name, desc)
                cases.append({
                    'case_id': case_id,
                    'monster_id': norm(creature_name),
                    'source_creature_id': source_creature_id,
                    'target_creature_id': target_creature_id,
                    'target_pf2e_name': row['target'].get('creature_name'),
                    'target_pf2e_url': row['target'].get('url'),
                    'target_pf2e_local_file': row['target'].get('local_file'),
                    'source_ability_id': src_ab_id,
                    'mapping_category': '3',
                    'mapping_category_candidate': '3',
                    'mapping_category_heuristic': 'non-empty Special Attacks/Qualities entry; requires human confirmation as Cat-3',
                    'source_attribute': attr,
                    'source_value': name,
                    'split': 'dev', # assigned later
                    'status': 'proposed',
                    'pair_key': row['pair_key'],
                    'pair_verification_status': row['verification_status'],
                    'pair_reviewed_at': row.get('reviewed_at'),
                    'stat_block_fields': stat_block_fields,
                    'description': desc,
                    'description_chars': len(desc),
                    'flags': flags,
                    'source_local_file': row['source']['local_file'],
                    'source_url': row['source'].get('url'),
                })

    # deterministic creature-level split (not by ability)
    creatures=sorted({c['source_creature_id'] for c in cases})
    # 80/20 dev/test by hash-stable order
    def bucket(cid):
        h=int(hashlib.sha256(cid.encode()).hexdigest(),16)%100
        return 'test' if h < 20 else 'dev'
    creature_split={c:bucket(c) for c in creatures}
    for c in cases:
        c['split']=creature_split[c['source_creature_id']]

    # filter out skipped see_text_only candidates but keep record? no, skip them from benchmark cases
    kept=[c for c in cases if not any(f.startswith('skipped_candidate:') for f in c['flags'])]
    skipped=[c for c in cases if any(f.startswith('skipped_candidate:') for f in c['flags'])]

    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open('w',encoding='utf-8') as f:
        for c in kept: f.write(json.dumps(c, ensure_ascii=False)+'\n')
    # also CSV for llm_transform pipeline compatibility
    fieldnames=['case_id','monster_id','source_creature_id','target_creature_id','source_ability_id','mapping_category','source_attribute','source_value','split','status','intended_concept']
    with OUT_CSV.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fieldnames); w.writeheader()
        for c in kept:
            w.writerow({k:c.get(k,'') for k in fieldnames})
    summary={
        'eligible_creatures': len(eligible),
        'creatures_with_cases': len(creatures),
        'cases_total_including_skipped': len(cases),
        'cases_kept': len(kept),
        'cases_skipped': len(skipped),
        'dev_cases': sum(1 for c in kept if c['split']=='dev'),
        'test_cases': sum(1 for c in kept if c['split']=='test'),
        'dev_creatures': sum(1 for c,v in creature_split.items() if v=='dev'),
        'test_creatures': sum(1 for c,v in creature_split.items() if v=='test'),
    }
    print(json.dumps(summary, indent=2))
    print('wrote', OUT_JSONL)
    print('wrote', OUT_CSV)

if __name__=='__main__':
    main()
