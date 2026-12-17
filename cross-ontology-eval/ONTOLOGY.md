# PF2e Ontology and Conformance Validation (v1.0.0)

The ontology is a **validity** check. It answers "is this graph a well-formed
PF2e statblock graph?" It is deliberately independent of similarity to any
reference: a graph can be ontologically valid and factually wrong, or invalid
and structurally close to a reference.

Config: `config/ontology_v1.json`, hashed into every report.

## Checks

1. **Node type membership** — every `node_type` is in the declared set of 16
   types (`Creature`, `Statistic`, `Trait`, `Ability`, `Action`, `Attack`,
   `Damage`, `Condition`, `Effect`, `Trigger`, `Range`, `Requirement`,
   `Frequency`, `Duration`, `StackingRule`, `Unresolved`).
2. **Required attributes** — e.g. `Creature` requires `canonical_name` and
   `original_name`, `Statistic` requires `statistic_type`.
3. **Parse status** — must be one of `present`, `absent`, `unknown`,
   `unparsed`, `inferred`.
4. **Value ranges** — plausible ranges for all numeric fields. `level` is
   `[-1, 30]` because PF2e includes level −1 creatures (93 records in this
   corpus).
5. **Relationship typing** — every `rel` must be declared, and the
   `(source_type, rel, target_type)` triple must be in `allowed_edges`.

## Result shape

```json
{
  "label": "creature-799",
  "valid": true,
  "issue_count": 0,
  "issues": [],
  "node_count": 69,
  "edge_count": 68,
  "ontology_version": "1.0.0",
  "ontology_sha256": "..."
}
```

Dataset summary: `records_validated`, `records_conformant`,
`records_nonconformant`, `issues_total`, per-record `results`.

## Current baseline

All **4,128** PF2e reference graphs conform: 0 nonconformant, 0 issues.

Generated outputs are validated separately
(`ontology/generated_validation.json`) and their conformance is *reported*,
never folded into similarity scores.
