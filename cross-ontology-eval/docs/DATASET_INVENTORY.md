# Dataset Inventory

Generated from the **entire** dataset by `monster-eval inventory`. Raw files are
read only and never modified.

## Roles

| Role | Records | Unique names | Unique IDs | Schema variants |
|---|---:|---:|---:|---|
| `dnd35` | 419 | 419 | 419 | 352 `full_stat_block`, 57 `empty_stat_block`, 10 `type_only` |
| `dnd35_expanded` | 557 | 557 | 557 | 491 `full_stat_block`, 56 `empty_stat_block`, 10 `type_only` |
| `pf2e_reference` | 4,128 | 3,335 | 4,128 | 4,128 `pf2e.search_document+flat_text` |
| **Total ingested** | **5,104** | — | — | — |

No generated PF2e outputs were present at the time of implementation. The
`monster-data/d20srd/` and `monster_data/full_dataset/` directories are empty.

## Schema observations

### PF2e reference records (`monster_data/pf2e/`)

Top-level shape:

```json
{
  "name": "...",
  "source": "...",
  "page_url": "...",
  "anchor": "...",
  "extracted_at": "...",
  "stat_block": {
    "search_document": {"ac": ..., "level": ..., "name": ..., "...": "..."},
    "stat_block": {"Perception": "+8; darkvision", "Melee": "...", "...": "..."},
    "name": "...",
    "level": ...
  },
  "description": "...",
  "metadata": {"aon_id": "creature-799", "...": "..."}
}
```

- `search_document` holds typed, semi-structured fields (`ac`, saves, ability
  modifiers, `level`, `rarity`, `size`, `traits`, …). `alignment` is present in
  2,253 records only; absence is preserved as `absent`, never guessed.
- The nested `stat_block` is a **flat label → text map** with 3,331 distinct
  label keys. It mixes fixed statistic lines (`AC`, `HP`, `Skills`, `Perception`,
  `Str`, `Speed`, …) with free-form ability names (`Slithering Attack`,
  `Serpentfolk Venom`, …).
- Some records append ability text to the `Melee`/`Ranged` value instead of
  giving it a separate label. The deterministic splitter recovers these from
  the unambiguous `[action] <name> +<bonus>` attack grammar; unmatched text is
  retained verbatim in `unresolved_text`.
- 765 names are reused by multiple record IDs. Names are therefore **not**
  record identities; the `metadata.aon_id` / `search_document.id` is.

### D&D 3.5e inputs (`monster_data/dnd35/`, `monster_data/dnd35_expanded/`)

- `stat_block` values are lists of free-form strings.
- Multi-column records (55 in `dnd35`, 28 in `dnd35_expanded`) carry one string
  per variant column; variant 0 is treated as primary and the rest are retained
  as warnings.
- Empty `stat_block` records (57 and 56) are group/template records; their
  descriptive text is retained for provenance only.
- 10 records per role use the alternate `Type`-only stat-block schema.
- These are **conversion inputs/provenance only**. They are never reference
  truth and never scored as PF2e ground truth.

## Integrity

- 138 records have a raw top-level/`search_document` name differing from the
  nested `stat_block.name`. Case/punctuation-only differences (6 records) are
  normalised and are **not** treated as conflicts; 132 remain genuine conflicts.
- 5 records have conflicting levels (e.g. `creature-103` 17 vs 18).
- All conflicting records are **quarantined from scoring**: 135 unique PF2e
  reference IDs. Of the 514 mapped pairs, 72 are unevaluable for this reason.
- Separately, 216 warnings cover multi-column D&D records, empty stat blocks and
  the alternate schema variant.

## Pairing

- Authoritative source: `monster_equivalences_expanded/best_guess.json`
  (514 entries). Policy: `best_guess_only`.
- Alternative base list: `monster_equivalences/best_guess.json` (403 entries).
- LLM/reviewed lists are **diagnostic only** and never used for scoring.
- All mapped `pf2e_id` values resolve to actual reference files.
- 86 D&D records have no mapping and are reported, not silently dropped.

## Artifacts

A full run writes to `artifacts/<run_id>/`:

- `inventory.json`, `schema_report.json`, `integrity.json`, `pairing.json`
- `ir/<role>/<record_id>.json`, `graphs/<role>/<record_id>.json`
- `ontology/reference_validation.json`, `ontology/generated_validation.json`
- `evaluations/<pair_id>.json`
- `dataset_report.json`, `dataset_report.csv`, `run_manifest.json`,
  `errors.jsonl`, `stage_cache.json`

Current full-selftest baseline: 10,656 content artifacts, all byte-identical
across two independent runs. The independent run's hashes are kept compactly in
`artifacts/determinism_baseline.json` instead of duplicating ~491 MB of files.
