# Typed Directed Multigraph Schema (v1.0.0)

`monster_eval.graph.build_graph(ir)` converts a canonical IR record into a
`networkx.MultiDiGraph`. Graph construction is deterministic and lossless with
respect to IR semantic content: text bodies are hashed rather than copied into
node attributes, but remain available in IR and in unresolved-text nodes.

## Node identity

Stable semantic IDs have the form:

```text
<NodeType>:<sha256(record_id|node_type|canonical_key|ordinal)[:16]>
```

- `record_id` scopes the graph to one creature.
- `canonical_key` is a lowercase, punctuation-insensitive term.
- `ordinal` disambiguates repeated concepts (e.g. two `poison` damage-type
  traits) in insertion order, which is itself sorted.

Because IDs are deterministic, identical IR produces identical graph IDs. This
is what makes reference-vs-reference identity alignment exact by construction.

## Node attributes

Common: `node_type`, `canonical_name`, `original_name`, `owner`,
`parse_status`, `record_id`, `record_name`, optional `provenance`.

Type-specific examples:

| Type | Attributes |
|---|---|
| `Creature` | `level`, `size`, `rarity`, `aliases`, `identity_status`, `source_system` |
| `Statistic` | `statistic_type`, `value`, `unit`, `value_status` |
| `Trait` | `value`, `damage_type` (for damage-type traits) |
| `Action` | `action_cost` |
| `Attack` | `attack_type`, `attack_bonus`, `reach_or_range`, `traits`, `text_hash` |
| `Damage` | `damage_formula`, `formula_status`, `source_text` |
| `Condition` | `condition_value`, `duration`, `source_text` |
| `Effect` | `category`, `text`, `traits` |
| `StackingRule` | `value` |
| `Unresolved` | `text_hash`, `reason`, `has_original_text` |

## Edges

Every edge has `rel` and `attributes` (and optional `provenance`). Multiple
edges between the same pair are allowed via the `key=rel` multigraph key.
Edges are serialised sorted by `(source, rel, target)`; nodes by ID.

Common relationships:

- `HAS_STATISTIC`, `HAS_TRAIT`, `HAS_ABILITY`, `HAS_ACTION`, `HAS_ATTACK`,
  `HAS_EFFECT`
- `APPLIES_CONDITION`, `DEALS_DAMAGE`, `HAS_DAMAGE_TYPE`
- `HAS_TRIGGER`, `HAS_RANGE`, `HAS_REQUIREMENT`, `HAS_ACTION_COST`,
  `HAS_DURATION`, `HAS_FREQUENCY`, `HAS_STACKING_RULE`
- `MODIFIES_STATISTIC`, `DEPENDS_ON`, `HAS_UNRESOLVED_TEXT`

See `docs/ONTOLOGY.md` for the allowed type triples.

## Determinism

`graph_hash(g)` hashes `graph_to_dict(g)` canonical JSON. Two independently
built graphs from the same IR have identical hashes; the full 4,128-reference
corpus produced 10,656 byte-identical content artifacts across two full runs.
