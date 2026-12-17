# Eval summary: 20261215T215000Z

## Scope
- Run: `20261215T215000Z` (label=silver_benchmark_smoke_qwen35_9b, variant=baseline)
- Model: `qwen3.5:9b` (digest `56671c2ab938`), host `http://172.17.0.1:11434`
- Cases in run log: 12
- Cases in eval report: 12
- Layers reported separately: generation validation / independent ability eval / (creature graph eval separate) / human review. No blended score.

## Generation validation (llm_transform)
- Validator status: {'validation_failed': 7, 'ok': 5}
- Result status (model output): {'mapped': 10, 'unmappable': 2}
- Top error codes: [('mapped_but_empty', 5), ('slot_without_placeholder', 2)]

## Independent ability evaluation (eval-ability, scoped/diagnostic)
- Eval status: {'evaluated': 12}
- Decisions: {'reconstructed': 10, 'unmappable': 2}
- Decision correctness (where reference existed): {None: 12}

### Metrics (micro-aggregated over cases with denominator>0; unresolved excluded)
- **Mapping decision accuracy (decision only)**: n/a (0/0) [unresolved] | unresolved cases: 12/12
- **Semantic component precision (DIAGNOSTIC, extractor)**: 3.4% (1/29) | unresolved cases: 3/12
- **Semantic component recall (DIAGNOSTIC, extractor)**: 16.7% (1/6) | unresolved cases: 9/12
- **Functional preservation recall (DIAGNOSTIC, extractor)**: 16.7% (1/6) | unresolved cases: 9/12
- **Reviewed semantic preservation (expert refs only)**: n/a (0/0) [unresolved] | unresolved cases: 12/12
- **Encoded PF2e rule validity (SCOPED, not completeness)**: 100.0% (10/10) | unresolved cases: 2/12
- **Schema/contract validity**: 100.0% (12/12) | unresolved cases: 0/12
- **Pending balancing slots (intentional, not errors)**: 69.6% (16/23) | unresolved cases: 0/12
- **Unsupported invention rate (HEURISTIC, review-needed)**: 66.7% (14/21) | unresolved cases: 0/12
- **Unresolved component rate**: 62.1% (36/58) | unresolved cases: 0/12

### Violations / unresolved reasons
- Violation codes: none
- Unresolved kinds: [('possible_unsupported_invention', 14), ('decision_reference', 12), ('semantic_reference', 12)]

## Interpretation guardrails
- `mapping_decision_accuracy` measures decision only (reconstructed/mapped vs unmappable), not reconstruction quality.
- Auto semantic precision/recall/F1 are DIAGNOSTIC until extractor calibration against expert-annotated real abilities is complete.
- `encoded_pf2e_rule_validity_scoped` is scoped encoded-rule conformance only; it is NOT proof of complete PF2e correctness.
- `pending_balancing_slot_rate` counts intentional balancing placeholders (excluded from LLM responsibility), not missing semantics.
- Reference-based metrics are unresolved when no human-confirmed reference exists; draft references must be reported separately from gold.
- Creature-level graph evaluation is separate and not proof of ability-level functional equivalence.
