# Usage

## Setup

Dependencies are declared in `pyproject.toml`:

```bash
uv sync          # pydantic, networkx, pytest + existing scraper deps
```

## Commands

Run from the repository root:

```bash
# Individual stages (write artifacts into artifacts/<run_id>/)
monster-eval inventory
monster-eval integrity
monster-eval ir
monster-eval graph
monster-eval validate
monster-eval pair

# Full reference-vs-reference identity validation (no generated outputs needed)
monster-eval selftest

# Evaluate generated outputs once available
monster-eval run --generated-dir /path/to/generated_json

# Debug a single record
monster-eval --record-id creature-799 graph
monster-eval show --record-id creature-799

# End-to-end transformation -> combined graph -> reference comparison
monster-eval transform-and-evaluate --source-id dnd35_troll --target-id creature-395
monster-eval transform-and-evaluate --batch --limit 10 --run-id run_batch
```

See `docs/END_TO_END_TRANSFORMATION.md` for the complete data flow and
artifact contract.

Useful flags:

- `--config PATH` — alternate versioned config.
- `--run-id NAME` — reuse a named artifact directory.
- `--force` — recompute cached stages (cache keys include stage version,
  config hashes, code version and dataset fingerprint).
- `--record-id ID` — restrict a stage to one record.
- `--verbose` — debug logging.

Ensure `.venv/bin` is on `PATH`, or use `.venv/bin/monster-eval` /
`python -m monster_eval.cli`.

## Outputs

- Per-creature: `artifacts/<run_id>/evaluations/<pair_id>.json`. Contains
  alignment, node/relationship/attribute/structural agreement, category scores,
  ontology conformance, parsing diagnostics and concrete differences.
- Dataset: `artifacts/<run_id>/dataset_report.json` and `.csv`. Contains
  processing counts, data-quality counts, aggregate scores, per-pair summary
  and all captured errors.
- Provenance: `run_manifest.json` records versions, config hashes, dataset
  fingerprint, pairing source and policy. The timestamp is explicitly marked
  `generated_at_for_reference_only` and never affects scoring.

## Score contract

Each evaluation reports components separately — there is **no single blended
score**:

| Score | Meaning |
|---|---|
| `node_f1` | Aligned semantic node F1 |
| `relationship_f1` | Aligned typed-edge F1 |
| `attribute_agreement_rate` | Exact + explicitly-unresolved attributes / compared |
| `attribute_exact_match_rate` | Strict exact matches only |
| `attribute_unresolved_rate` | Fields unparsed on both sides |
| `structural_f1` | Edge F1 plus relationship-type profile Jaccard |
| `weighted_semantic_agreement` | Weighted F1 over categories actually present |

Reference-vs-reference self-evaluation yields `1.0` for all five primary
scores across all 442 evaluable pairs. The ~0.99 strict exact-match rate is
**parsing uncertainty**, not conversion error: those fields are explicitly
`unparsed` on both sides and are reported separately.

Ontology conformance, integrity status and parsing limitations are reported
alongside scores, not merged into them. Diagnostic categories are independent
hypotheses (`parsing_or_extraction_limit`, `possible_conversion_error`,
`data_integrity`, `incorrect_pairing`, `additional_output_content`,
`ontology_or_schema_limitation`, `full_agreement`).

## Alignment

Alignment is one-to-one and deterministic, in four ordered passes:

1. `exact_stable_id` — identical deterministic semantic IDs.
2. `exact_canonical_identity` — canonical type, owner, name and identity
   attributes.
3. `alias_or_explicit_equivalence` — versioned alias table only.
4. `typed_semantic` — best-in-group attribute overlap with score ≥ 0.6 and
   margin ≥ 0.1 over the runner-up.

There is no fuzzy/stochastic final scoring (`fuzzy_final_scoring: false`).
Unknown concepts are never silently aliased.
