# Canonical IR Schema (v1.0.0)

The intermediate representation is platform-independent: it describes PF2e
mechanics without any D&D-specific assumptions and without presentation
details. Every IR document is generated from a raw record by
`monster_eval.normalize.build_ir` and validated with Pydantic.

## Design rules

1. **Presence is explicit.** Every scalar lives in a `FieldValue` with a
   `status`: `present`, `absent`, `unknown`, `unparsed` or `inferred`. Missing,
   unknown and unparsed values are never interchangeable with present values.
2. **Provenance is mandatory.** Every field records source file, record ID,
   field path, original source text (truncated at 4,000 chars), parser and
   adapter versions.
3. **Deterministic ordering.** Lists are sorted by canonical term; JSON is
   serialised with sorted keys and compact separators.
4. **No guessing.** Text that does not match the documented PF2e grammar is
   copied to `unresolved_text` with `unparsed` status rather than interpreted.

## Top-level shape

```text
IRRecord
  ir_schema_version: str
  record_id: str                     # stable aon_id / search_document.id
  source_system: str                 # pf2e_reference | generated | dnd35...
  creature: Creature
  statistics: Statistics
  abilities: Ability[]
  attacks: Attack[]
  effects: Effect[]
  conditions: Condition[]
  rules: Rule[]
  unresolved_text: UnresolvedText[]
  provenance: Provenance
  extraction: ExtractionMeta
```

### `Creature`

`canonical_id`, `name: FieldValue`, `aliases: string[]`, `level`, `size`,
`rarity`, `traits: NamedValue[]`, `source_system`, `source_url`, `source_file`,
`category`, `alignment`.

`level` accepts `-1` (PF2e has level −1 creatures). D&D Challenge Rating is
mapped only as `inferred` provenance, never as a PF2e level truth.

### `Statistics`

Scalar fields: `armor_class`, `hit_points`, `fortitude`, `reflex`, `will`,
`perception`, and the six ability modifiers.

List fields of `NamedValue`: `skills`, `speeds`, `senses`, `languages`,
`immunities`, `resistances`, `weaknesses`, `items`. Each `NamedValue` carries
its own `FieldValue` and provenance.

### `Ability`

`name`, `category`, `action_cost`, `frequency`, `requirements`, `triggers`,
`range`, `targets`, `duration`, `effects: Effect[]`, `restrictions`, `traits`,
`text`, `dependencies: string[]`, `parse_status`, `provenance`.

### `Attack`

`name`, `attack_type`, `attack_bonus`, `damage: Damage[]`, `reach_or_range`,
`effects`, `traits`, `action_cost`, `text`, `parse_status`, `provenance`.

### `Damage` / `Condition` / `Effect`

- `Damage`: `name`, `formula: FieldValue`, `damage_type: FieldValue`,
  original `source_text`.
- `Condition`: `name`, `value`, `duration`, `source_text`.
- `Effect`: `category`, `conditions`, `damage`, `healing`, `forced_movement`,
  `duration`, `stacking_rule`, `termination`, `restrictions`, `traits`, `text`.

### `ExtractionMeta`

`adapters`, `parsers`, `parser_version`, `unresolved_count`,
`unparsed_field_count`, `identity_status` (`ok` / `conflict` /
`provenance_only`), `identity_notes`.

## Deterministic hashing

`IRRecord.content_hash()` hashes the canonical JSON of the full document,
including provenance and presence statuses. Two runs with identical inputs
produce identical hashes.

## Adapter contract

`monster_eval.loader.adapt_generated` currently supports:

1. The same PF2e record shape as the reference corpus — the evaluator derives
   IR and graphs from it (the default contract chosen for the later
   generated-output step).
2. A prebuilt canonical IR document, still structurally validated.

A later conversion-agent adapter can replace this function without touching
normalization, graph construction, alignment or scoring.
