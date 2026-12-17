# Preliminary Unmappable-Decision Assessment (run 20261215Tfull1)

**PRELIMINARY ONLY.** No expert-confirmed references. Model agreement is not ground truth. Deterministic PF2e evidence is term/name matching only, not semantic equivalence proof. No accuracy/precision claimed.

## Scope
- Source run: `20261215Tfull1` (generation-valid `ok` cases where original result was `unmappable`)
- Cases assessed: 3
- Original model: qwen3.5:9b (digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90)
- Independent model: qwen3.5:9b (digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90) host=http://172.17.0.1:11434 think=False
- Config hash: b21bc71cfca278865748e773fff29cb59481ab989614dfa7aee0e72b5817791b

## Aggregate preliminary labels
- insufficient_source_information: 2
- requires_fundamental_redesign: 1

## Independent model decision (separate from original)
{'unmappable': 2, 'mappable': 1}

## Original vs independent (agreement is NOT ground truth)
- original=unmappable / independent=unmappable: 2
- original=unmappable / independent=mappable: 1

## Evidence layers (kept separate)
- Original model decision/explanation: from run log (unchanged).
- Independent model decision: second model, no original decision/explanation given.
- Deterministic PF2e evidence: term/name matches in target statblock + ontology/rules/spec; NOT semantic equivalence.
- Candidate reconstruction: independent model proposal when mappable/uncertain; NOT validated.
- Preliminary assessment: conservative label only.

## Shortlist for expert review (15-20)
- angel_astral_deva__special_qualities__resistance_to_electricity_10_and_fire_10 | resistance to electricity 10 and fire 10 | label=requires_fundamental_redesign | indep=mappable | target-term-matches=4
- angel_planetar__special_qualities__cold | cold | label=insufficient_source_information | indep=unmappable | target-term-matches=2
- angel_solar__special_qualities__cold | cold | label=insufficient_source_information | indep=unmappable | target-term-matches=3

## Provenance
- Generated at: 2026-12-16T05:19:22.586970+00:00
- Source runs log: `/home/sven-gahlinger/git-repos/Cross-Ontological-PathFinder/llm_transform/logs/runs.jsonl`
- Source cases: `/home/sven-gahlinger/git-repos/Cross-Ontological-PathFinder/llm_transform/data/cat3_full_identical_cases.jsonl`
- PF2e index: {'creatures_indexed': 4128, 'rules_docs': ['cross-ontology-eval/config/pf2e_rules_v1.json', 'cross-ontology-eval/config/ontology_v1.json', 'cross-ontology-eval/config/attribute_mapping_spec_v1.json'], 'rules_docs_sha256': {'cross-ontology-eval/config/pf2e_rules_v1.json': '8ca70348aacdba4b0167687055eb243851c67232bf6507a5b451ec04932650b5', 'cross-ontology-eval/config/ontology_v1.json': '03c3c8310fb7d8a19f2a06a2974a6d6d6665d75a6d95ab31179b8b295a32ac5e', 'cross-ontology-eval/config/attribute_mapping_spec_v1.json': '9564bf831a0f448c2529ffa0a2b350bad37a5ea1c3ca8710dc199e566f1673ac'}}

## Caveats
- Original generation outputs and eval results were not modified.
- Independent model did not receive first model decision or explanation.
- PF2e evidence is deterministic term/name matching only; not semantic equivalence proof.
- Model agreement is not ground truth. No accuracy/precision claimed without expert-confirmed references.
