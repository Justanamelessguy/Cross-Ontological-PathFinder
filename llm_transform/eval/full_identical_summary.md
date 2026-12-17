# Eval summary: 20261215Tfull1

## Scope
- Run: `20261215Tfull1` (label=silver_full_identical_qwen35_9b, variant=baseline)
- Model: `qwen3.5:9b` (digest `56671c2ab938`), host `http://172.17.0.1:11434`
- Cases in run log: 1124
- Cases in eval report: 1120
- Layers reported separately: generation validation / independent ability eval / (creature graph eval separate) / human review. No blended score.

## Generation validation (llm_transform)
- Validator status: {'ok': 546, 'validation_failed': 578}
- Result status (model output): {'mapped': 1034, 'unmappable': 86}
- Top error codes: [('mapped_but_empty', 515), ('slot_without_placeholder', 127), ('number_leak', 40), ('model', 4)]

## Independent ability evaluation (eval-ability, scoped/diagnostic)
- Eval status: {'evaluated': 1120}
- Decisions: {'reconstructed': 1034, 'unmappable': 86}
- Decision correctness (where reference existed): {None: 1120}

### Metrics (micro-aggregated over cases with denominator>0; unresolved excluded)
- **Mapping decision accuracy (decision only)**: n/a (0/0) [unresolved] | unresolved cases: 1120/1120
- **Semantic component precision (DIAGNOSTIC, extractor)**: 5.7% (137/2419) | unresolved cases: 294/1120
- **Semantic component recall (DIAGNOSTIC, extractor)**: 27.6% (137/496) | unresolved cases: 765/1120
- **Functional preservation recall (DIAGNOSTIC, extractor)**: 27.6% (137/496) | unresolved cases: 765/1120
- **Reviewed semantic preservation (expert refs only)**: n/a (0/0) [unresolved] | unresolved cases: 1120/1120
- **Encoded PF2e rule validity (SCOPED, not completeness)**: 100.0% (1034/1034) | unresolved cases: 86/1120
- **Schema/contract validity**: 100.0% (1120/1120) | unresolved cases: 0/1120
- **Pending balancing slots (intentional, not errors)**: 72.3% (1121/1551) | unresolved cases: 0/1120
- **Unsupported invention rate (HEURISTIC, review-needed)**: 55.4% (809/1461) | unresolved cases: 0/1120
- **Unresolved component rate**: 68.3% (3649/5339) | unresolved cases: 0/1120

### Violations / unresolved reasons
- Violation codes: none
- Unresolved kinds: [('decision_reference', 1120), ('semantic_reference', 1120), ('possible_unsupported_invention', 809)]

## Interpretation guardrails
- `mapping_decision_accuracy` measures decision only (reconstructed/mapped vs unmappable), not reconstruction quality.
- Auto semantic precision/recall/F1 are DIAGNOSTIC until extractor calibration against expert-annotated real abilities is complete.
- `encoded_pf2e_rule_validity_scoped` is scoped encoded-rule conformance only; it is NOT proof of complete PF2e correctness.
- `pending_balancing_slot_rate` counts intentional balancing placeholders (excluded from LLM responsibility), not missing semantics.
- Reference-based metrics are unresolved when no human-confirmed reference exists; draft references must be reported separately from gold.
- Creature-level graph evaluation is separate and not proof of ability-level functional equivalence.
