# Preliminary Unmappable-Decision Assessment (run 20261215Tfull1)

**PRELIMINARY ONLY.** No expert-confirmed references. Model agreement is not ground truth. Deterministic PF2e evidence is term/name matching only, not semantic equivalence proof. No accuracy/precision claimed.

## Scope
- Source run: `20261215Tfull1` (generation-valid `ok` cases where original result was `unmappable`)
- Cases assessed: 86
- Original model: qwen3.5:9b (digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90)
- Independent model: qwen3.5:9b (digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90) host=http://172.17.0.1:11434 think=False
- Config hash: b21bc71cfca278865748e773fff29cb59481ab989614dfa7aee0e72b5817791b

## Aggregate preliminary labels
- insufficient_source_information: 32
- likely_reconstructable: 30
- requires_fundamental_redesign: 17
- uncertain: 7

## Independent model decision (separate from original)
{'mappable': 44, 'unmappable': 42}

## Original vs independent (agreement is NOT ground truth)
- original=unmappable / independent=mappable: 44
- original=unmappable / independent=unmappable: 42

## Evidence layers (kept separate)
- Original model decision/explanation: from run log (unchanged).
- Independent model decision: second model, no original decision/explanation given.
- Deterministic PF2e evidence: term/name matches in target statblock + ontology/rules/spec; NOT semantic equivalence.
- Candidate reconstruction: independent model proposal when mappable/uncertain; NOT validated.
- Preliminary assessment: conservative label only.

## Shortlist for expert review (15-20)
- bebilith__special_qualities__damage_reduction_10_good | Damage reduction 10/good | label=likely_reconstructable | indep=mappable | target-term-matches=3
- bison__special_qualities__scent | scent | label=likely_reconstructable | indep=mappable | target-term-matches=1
- blink_dog__special_qualities__darkvision_60_ft | darkvision 60 ft | label=likely_reconstructable | indep=mappable | target-term-matches=1
- blink_dog__special_qualities__low_light_vision | low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=1
- bralani__special_qualities__resistance_to_cold_10_and_fire_10 | resistance to cold 10 and fire 10 | label=likely_reconstructable | indep=mappable | target-term-matches=3
- fire_giant__special_qualities__immunity_to_fire | Immunity to fire | label=likely_reconstructable | indep=mappable | target-term-matches=1
- fire_giant__special_qualities__low_light_vision | low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=3
- gargoyle__special_qualities__damage_reduction_10_magic | Damage reduction 10/magic | label=likely_reconstructable | indep=mappable | target-term-matches=1
- gorgon__special_qualities__darkvision_60_ft | Darkvision 60 ft | label=likely_reconstructable | indep=mappable | target-term-matches=3
- hill_giant__special_qualities__low_light_vision | Low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=3
- manta_ray__special_qualities__low_light_vision | Low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=3
- stone_giant__special_qualities__low_light_vision | low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=2
- thoqqua__special_qualities__tremorsense_60_ft | tremorsense 60 ft | label=likely_reconstructable | indep=mappable | target-term-matches=1
- tyrannosaurus__special_qualities__low_light_vision | Low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=5
- violet_fungus__special_qualities__low_light_vision | Low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=3
- weasel__special_qualities__low_light_vision | Low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=3
- wereboar_boar_form__special_qualities__damage_reduction_10_silver | damage reduction 10/ silver | label=likely_reconstructable | indep=mappable | target-term-matches=3
- wereboar_hybrid_form__special_qualities__damage_reduction_10_silver | damage reduction 10/ silver | label=likely_reconstructable | indep=mappable | target-term-matches=3
- wolverine__special_qualities__low_light_vision | Low-light vision | label=likely_reconstructable | indep=mappable | target-term-matches=3
- boar__special_qualities__scent | scent | label=likely_reconstructable | indep=mappable | target-term-matches=2

## Provenance
- Generated at: 2026-12-16T05:19:30.291003+00:00
- Source runs log: `/home/sven-gahlinger/git-repos/Cross-Ontological-PathFinder/llm_transform/logs/runs.jsonl`
- Source cases: `/home/sven-gahlinger/git-repos/Cross-Ontological-PathFinder/llm_transform/data/cat3_full_identical_cases.jsonl`
- PF2e index: {'creatures_indexed': 4128, 'rules_docs': ['cross-ontology-eval/config/pf2e_rules_v1.json', 'cross-ontology-eval/config/ontology_v1.json', 'cross-ontology-eval/config/attribute_mapping_spec_v1.json'], 'rules_docs_sha256': {'cross-ontology-eval/config/pf2e_rules_v1.json': '8ca70348aacdba4b0167687055eb243851c67232bf6507a5b451ec04932650b5', 'cross-ontology-eval/config/ontology_v1.json': '03c3c8310fb7d8a19f2a06a2974a6d6d6665d75a6d95ab31179b8b295a32ac5e', 'cross-ontology-eval/config/attribute_mapping_spec_v1.json': '9564bf831a0f448c2529ffa0a2b350bad37a5ea1c3ca8710dc199e566f1673ac'}}

## Caveats
- Original generation outputs and eval results were not modified.
- Independent model did not receive first model decision or explanation.
- PF2e evidence is deterministic term/name matching only; not semantic equivalence proof.
- Model agreement is not ground truth. No accuracy/precision claimed without expert-confirmed references.
