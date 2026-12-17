# Known Limitations

## Input / pairing

- Pairing is `best_guess_only`. The 514-entry expanded list is authoritative;
  LLM and reviewed lists are diagnostic only. 72 mapped references are
  quarantined for name/level conflicts, leaving 442 evaluable pairs. 86 D&D
  records are unmapped and reported, not scored.
- PF2e has 765 reused creature names; name-based matching is inherently
  ambiguous. Stable `aon_id` is used wherever available.
- Six raw name differences are case/punctuation-only and normalised; 132
  genuine name conflicts and 5 level conflicts are quarantined rather than
  repaired. Quarantine decisions are conservative and reversible by config.

## Parsing / extraction

- The PF2e nested `stat_block` is a flat free-text label map, not structured
  JSON. The deterministic grammar covers the documented labels, action
  markers, ability fields, damage formulas, conditions, stages and save DCs.
  Anything else stays as `unparsed` with original text preserved.
- 1.01% of compared attributes across the selftest corpus are explicitly
  `unparsed` on both sides. These are counted as unresolved, not as conversion
  errors, and are listed in `attribute_unresolved` per evaluation.
- Free-form D&D 3.5e ability text is **not** interpreted into PF2e mechanics.
  It is retained as unresolved provenance. D&D Challenge Rating is recorded as
  `inferred` only and never treated as a PF2e level.
- Some extracted PF2e records append ability text to `Melee`/`Ranged`. The
  splitter recovers abilities from the `[action] <name> +<bonus>` grammar;
  unrecognised trailing text is preserved but may remain unresolved.
- No LLM or learned model is used in extraction, alignment or scoring. This
  guarantees reproducibility but limits coverage of unusual phrasings.

## Graphs and alignment

- `networkx.MultiDiGraph` is in-memory and appropriate for per-creature
  graphs; there is no persistent graph database. Stable IDs and canonical JSON
  make the artifacts portable to one later.
- Exact graph edit distance / maximum common subgraph is intentionally not
  computed: it is superlinear on dense statblock graphs. The evaluator uses
  node/edge F1, attribute comparison and a relationship-type profile instead
  (documented in `structural_agreement.notes`).
- Typed-semantic matching requires a unique best candidate with a 0.1 margin
  over the runner-up. Ambiguous duplicates are left unmatched and reported
  rather than arbitrarily paired.
- Aliases are an explicit, versioned table. Domain-specific renames not in the
  table are not matched; this is deliberate to avoid silent false positives.

## Scoring

- Scores are components, not a single ground-truth verdict. Category weights
  in `config/eval_v1.json` are a policy choice and are versioned/hashed.
- Categories with no reference content do not contribute to
  `weighted_semantic_agreement`; this avoids penalising correct conversions for
  absent mechanics.
- Ontology validity and reference similarity are separate. A generated graph
  can score highly while still being invalid, and vice versa; both are
  reported.
- Generated outputs are assumed to arrive as PF2e-shaped JSON (same shape as
  the reference corpus) or prebuilt IR. If a later conversion agent emits a
  different JSON shape, only `loader.adapt_generated` needs updating.

## Reproducibility

- Config, ontology, aliases, parser and adapter versions are recorded and
  hashed. Stage caches are keyed by stage version, config hashes, code version
  and a dataset fingerprint based on manifests and file lists.
- The dataset fingerprint does not hash every source byte on every CLI call;
  it uses manifests plus file names/counts for efficiency. Editing a record
  in place without changing its name requires `--force` (or a config bump) to
  invalidate caches.
- Timestamps appear only in `generated_at_for_reference_only` in the run
  manifest and are excluded from determinism comparisons.
