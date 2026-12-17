# Cross-Ontological PathFinder: D&D 3.5 → Pathfinder 2e Transformation

## Overview

Deterministic monster-to-monster transformation pipeline converting **D&D 3.5 stat blocks** to **Pathfinder 2e format**. Uses graph-based representations with ontology-aware field mapping rules across three categories: direct correspondence, rule-based transformation, and semantic reconstruction.

---

## Quick Start

```bash
cd cross-ontology-eval
python -m monster_eval.cli transform-and-evaluate \
  --config config/eval_v1.json \
  --input monster_equivalences_llm/identical_dict.json
```

See [`cross-ontology-eval/mvp_results/`](cross-ontology-eval/mvp_results/) for MVP validation outputs.

---

## Project Structure

```
Cross-Ontological-PathFinder/
├── cross-ontology-eval/      # Core pipeline & human-curated data
│   ├── monster_eval/         # Transformation code (cli.py, pipeline.py)
│   ├── monster_equivalences_llm/identical.json  # 209 validated pairs
│   ├── attribute_classification_and_mapping.md  # Field mapping rules
│   └── config/eval_v1.json   # Pipeline configuration
│       └── docs/             # Full reference documentation
├── README.md                 # This file
└── .gitignore
```

---

## Categories

- **Cat 1** — Direct correspondence: creature type, size, alignment, senses, languages
- **Cat 2** — Rule-based transformation: CR→level, HD→HP, AC calculations, ability scores  
- **Cat 3** — Semantic reconstruction: edition-specific mechanics, feats, complex abilities

See [`cross-ontology-eval/docs/ONTOLOGY.md`](cross-ontology-eval/docs/ONTOLOGY.md) for detailed mapping rules.

---

## MVP Deliverables

- ✅ 209 human-curated monster pairings (`cross-ontology-eval/monster_equivalences_llm/identical.json`)
- ✅ E2E pipeline validation on 10 random creatures  
- ✅ Deterministic Cat 1/Cat 2 transformations (no LLM inference required)
- ✅ Graph-based IR with ontology classifications

---

## Documentation

Full reference documentation: [`cross-ontology-eval/docs/`](cross-ontology-eval/docs/)

| File | Content |
|------|---------|
| `USAGE.md` | Quick start, commands, examples |
| `ONTOLOGY.md` | Cat 1-3 field mapping rules |
| `END_TO_END_TRANSFORMATION.md` | Pipeline workflow |
| `GRAPH_SCHEMA.md`, `IR_SCHEMA.md` | Schema definitions |
| `PIPELINE_VALIDATION_AUDIT.md` | Validation procedures |
| `LIMITATIONS.md` | Known edge cases |
| `DATASET_INVENTORY.md` | Monster pairings inventory |

---

## License & Data

Transformation code: MIT. Source data complies with SRD/WotC DMCA exemptions. Credit original creators.

---

## Contributing

Reference [`cross-ontology-eval/monster_equivalences_llm/identical.json`](cross-ontology-eval/monster_equivalences_llm/identical.json) for human validation when adding new monster pairs. See GitHub Issues for questions.
