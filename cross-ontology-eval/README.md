# Cross-Ontological PathFinder Pipeline

## Components

- **monster_eval/** - Core transformation pipeline code
- **monster_equivalences_llm/identical.json** - 209 human-curated monster pairs
- **config/eval_v1.json** - Pipeline configuration

## Documentation

All reference documentation is in this directory:

| File | Content |
|------|---------|
| `README.md` (this file) | This overview |
| `USAGE.md` | Quick start, commands, examples |
| `ONTOLOGY.md` | Cat 1-3 field mapping rules |
| `END_TO_END_TRANSFORMATION.md` | Pipeline workflow |
| `GRAPH_SCHEMA.md`, `IR_SCHEMA.md` | Schema definitions |
| `PIPELINE_VALIDATION_AUDIT.md` | Validation procedures |
| `LIMITATIONS.md` | Known edge cases |
| `DATASET_INVENTORY.md` | Monster pairings inventory |

See parent [`../README.md`](../README.md) for project overview.

## MVP Reference

Validation results from 10 random creature transformations:
[`mvp_results/identical_mvp_10_random/`](mvp_results/identical_mvp_10_random/)
