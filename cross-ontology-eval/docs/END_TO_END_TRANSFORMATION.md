# End-to-end D&D 3.5 → PF2e transformation

## Scope

This document describes the implemented orchestration layer that transforms one
complete D&D 3.5 creature into a canonical PF2e IR and ontology graph, then
compares that graph with the official PF2e reference graph.

The orchestration is additive:

- It reuses the existing PF2e IR, graph builder, ontology/rules validators,
  alignment and similarity evaluator, and the existing `llm_transform/`
  anonymization/prompt/validation/repair pipeline.
- It does not alter the evaluation metrics or replace the LLM subsystem.
- The PF2e reference is loaded only after transformation, for comparison.

## Entry point

```bash
monster-eval transform-and-evaluate \
  --source-id dnd35_troll \
  --target-id creature-395 \
  --run-id run_troll \
  --output artifacts/run_troll/transform_and_evaluate
```

Batch mode over the configured reviewed equivalence list:

```bash
monster-eval transform-and-evaluate --batch --limit 10 --run-id run_batch
```

`--input` can supply an explicit source JSON path. `--force` permits writing
into a non-empty output directory. All existing `monster-eval` commands remain
unchanged.

## Identity and input policy

- `--source-id` and `--target-id` are explicit.
- `resolve_single_pair()` validates the pair against the configured equivalence
  list; the target id is never inferred from a name at transformation time.
- Category 3 prompt cases carry internal IDs only outside the prompt context.
- The PF2e reference record, graph, and annotations are never passed to the LLM
  or to Category 1/2 transformation functions.

## Data flow

```text
D&D 3.5 creature JSON
  -> source_extract.extract_components()
       - splits compound fields (Size/Type, Speed, Special Attacks/Qualities, etc.)
       - emits SourceComponent with source field path, exact value, deterministic ID
       - emits extraction failures explicitly
  -> classify.classify_components()
       - matches mapping_spec_component_id from config/attribute_mapping_spec_v1.json
       - records category, target attribute, rule id, expects_llm, confidence
       - unmatched components are retained as unclassified
  -> partition_components()
       - category_1 / category_2 / category_3 / unclassified
  -> dispatch
       Cat 1 -> transform_cat1.transform_cat1()  (deterministic direct mapping)
       Cat 2 -> transform_cat2.transform_cat2()  (versioned deterministic rules)
       Cat 3 -> llm_bridge.run_cat3_case() when expects_llm=true
                (existing llm_transform context/prompts/repair/validate)
             -> explicit unmappable/no-PF2e-field result when expects_llm=false
       unclassified -> explicit unresolved result
  -> transform_merge.merge_to_ir()
       - generates one canonical IRRecord with provenance and unresolved text
       - explicit presence statuses (present/absent/unknown/unparsed/inferred)
       - placeholders retained as pending_balancing (not numeric inventions)
  -> graph.build_graph()
       - one combined graph per transformed creature
  -> independently: PF2e reference JSON -> adapt_pf2e -> build_ir -> build_graph
  -> ontology/rules validation of both graphs
  -> similarity.evaluate_pair()
```

## Unified transformation record

`monster_eval/transform_contract.py` defines the unified per-component record:

- `source`: source creature id, source component id, source field path,
  source attribute/component name, exact source value/text, source file.
- `classification`: spec component id, category, target attribute, rule id,
  LLM expectation, status and confidence.
- `outcome`/`decision`/`status`: transferred/transformed/reconstructed/unmappable/
  insufficient information, plus pipeline status.
- `transformation_method`: `direct_mapping`, `rule_based`, `llm_transform`,
  or `none`.
- `rule_id` / `model_ref`: rule or model/digest/prompt/schema hashes.
- `targets[]`: stable target component id, target field path, node type, value,
  presence status, placeholders and provenance note.
- `validation` / `provenance` / `diagnostics`.

Unresolved, unmappable and validation-failed results have no fabricated target
value. They are materialized as explicit `UnresolvedText` entries in the IR and
as `HAS_UNRESOLVED_TEXT` graph nodes where applicable.

## Category 1 and Category 2

Category 1 uses explicit normalizers only for shared labels and explicitly
permitted formatting differences (name, size, type/subtype labels, alignment,
speed mode, damage type, attack channel). No unrelated mechanics are copied.

Category 2 calls the versioned rule dispatcher in `attribute_mapping.py`.
Implemented rules currently produce mapped values:

- `ALIGN_9GRID`
- `SPEED_MODE_NAME`
- `ABILITY_SCORES_TO_MODS`
- `CR_TO_LEVEL` (with recorded `cr_approximately_equals_pf2e_level` assumption)
- `SPEED_VALUE_CONVERSION` (feet extraction only, marked inferred)

Rules named in the mapping spec but not implemented (e.g. HP, AC, saves,
skills, attack bonus, damage, reach/range, defense values, ability numeric
parameters) return explicit unresolved results with `rule_not_implemented:<id>`.
No LLM is used for Category 2 and no fallback values are invented.

## Category 3 and anonymization

`llm_bridge.run_cat3_case()`:

1. Builds an internal case with stable `source_ability_id`, case id and
   metadata.
2. Builds prompt context from a restricted copy containing only
   `source_attribute`, `source_value`, structural stat-block context and
   ability text. Raw descriptive lore text is excluded from the prompt path.
3. Calls the existing `llm_transform` prompt builder and
   `repair.generate_validated()` (or an injected test model function).
4. Verifies that source/target IDs and raw description text do not appear in
   the prompt context.
5. Converts validated LLM output into a unified `TransformationResult`:
   mapped → reconstructed, unmappable → unmappable, placeholders →
   `pending_balancing`, model digest/prompt hash/schema hash/attempts/validation
   retained in metadata.

The model never receives target creature names/IDs, reference stat blocks or
gold-standard annotations, and never performs numerical balancing.

## Merge policy

`transform_merge.merge_to_ir()` starts every target statistic at explicit
`unknown` and applies only successful target values. Multiple sources writing
to the same target are not silently overwritten: target component ids are
deterministic per source component and target path; source provenance is
attached to every materialized IR field. Conflicting writes are kept visible
through distinct unresolved entries rather than merged into an invented value.

## Evaluation outputs

Per creature the command writes:

- `manifest.json`: ids, versions/hashes, counts, IR/graph hashes, llm mode.
- `partition_report.json`: category components, unclassified, extraction failures.
- `transformation_results.json`: unified records for every component.
- `generated_ir.json` / `generated_graph.json`: combined transformation output.
- `generated_ontology.json` / `generated_rules.json`: validation reports.
- `reference_ir.json` / `reference_graph.json` / `reference_eval.json`:
  independently constructed gold graph and comparison.

Comparison scores are reported separately (no blended score): node P/R/F1,
relationship P/R/F1, attribute agreement, structural agreement, weighted
semantic agreement, unresolved counts and category-specific status counts.
Unresolved components are reported, not treated as incorrect or absent.

Batch runs add `batch_manifest.json` with per-creature artifact paths and
status.

## Known limits

- Category 2 rule coverage is intentionally partial; unresolved rules are
  explicit and require human-approved rule definitions before implementation.
- Category 3 graph materialization currently keeps validated LLM ability
  structure as one Ability node plus an Effect, rather than decomposing
  mechanics into synthetic Condition/Damage nodes.
- `llm_mode=live` requires a reachable Ollama host and the existing
  `llm_transform/config.yaml`. Tests use an injected model function so they
  stay deterministic and offline.
- The LLM anonymization masks the monster name token; raw descriptive prose is
  excluded from the prompt path to reduce identity leakage risk.
