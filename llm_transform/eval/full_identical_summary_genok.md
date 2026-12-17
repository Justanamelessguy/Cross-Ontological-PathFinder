# Eval summary: 20261215Tfull1

## Scope
- Run: `20261215Tfull1` (label=silver_full_identical_qwen35_9b, variant=baseline)
- Model: `qwen3.5:9b` (digest `56671c2ab938`), host `http://172.17.0.1:11434`
- Cases in run log: 1124
- Cases in eval report (scored): 546
- Filter: ONLY generation-validator `ok` cases counted for eval metrics (excluded 574 non-ok/missing cases). Generation failures remain reported above.
- Layers reported separately: generation validation / independent ability eval / (creature graph eval separate) / human review. No blended score.

## Generation validation (llm_transform)
- Validator status: {'ok': 546, 'validation_failed': 578}
- Result status (model output): {'mapped': 1034, 'unmappable': 86}
- Top error codes: [('mapped_but_empty', 515), ('slot_without_placeholder', 127), ('number_leak', 40), ('model', 4)]

## Independent ability evaluation (eval-ability, scoped/diagnostic)
- Eval status: {'evaluated': 546}
- Decisions: {'reconstructed': 460, 'unmappable': 86}
- Decision correctness (where reference existed): {None: 546}

### Metrics (micro-aggregated over cases with denominator>0; unresolved excluded)
- **Mapping decision accuracy (decision only)**: n/a (0/0) [unresolved] | unresolved cases: 546/546
- **Semantic component precision (DIAGNOSTIC, extractor)**: 5.2% (82/1576) | unresolved cases: 86/546
- **Semantic component recall (DIAGNOSTIC, extractor)**: 28.1% (82/292) | unresolved cases: 355/546
- **Functional preservation recall (DIAGNOSTIC, extractor)**: 28.1% (82/292) | unresolved cases: 355/546
- **Reviewed semantic preservation (expert refs only)**: n/a (0/0) [unresolved] | unresolved cases: 546/546
- **Encoded PF2e rule validity (SCOPED, not completeness)**: 100.0% (460/460) | unresolved cases: 86/546
- **Schema/contract validity**: 100.0% (546/546) | unresolved cases: 0/546
- **Pending balancing slots (intentional, not errors)**: 67.4% (518/768) | unresolved cases: 0/546
- **Unsupported invention rate (HEURISTIC, review-needed)**: 78.8% (625/793) | unresolved cases: 0/546
- **Unresolved component rate**: 57.7% (1708/2961) | unresolved cases: 0/546

### Violations / unresolved reasons
- Violation codes: none
- Unresolved kinds: [('possible_unsupported_invention', 625), ('decision_reference', 546), ('semantic_reference', 546)]

## Interpretation guardrails
- `mapping_decision_accuracy` measures decision only (reconstructed/mapped vs unmappable), not reconstruction quality.
- Auto semantic precision/recall/F1 are DIAGNOSTIC until extractor calibration against expert-annotated real abilities is complete.
- `encoded_pf2e_rule_validity_scoped` is scoped encoded-rule conformance only; it is NOT proof of complete PF2e correctness.
- `pending_balancing_slot_rate` counts intentional balancing placeholders (excluded from LLM responsibility), not missing semantics.
- Reference-based metrics are unresolved when no human-confirmed reference exists; draft references must be reported separately from gold.
- Creature-level graph evaluation is separate and not proof of ability-level functional equivalence.
