# Cross-Ontological PathFinder: D&D 3.5 → Pathfinder 2e Transformation Pipeline

## Overview

This project implements a deterministic monster-to-monster transformation pipeline that converts **D&D 3.5 creature stat blocks** to **Pathfinder 2e format**. The system uses structured graph-based representations with ontology-aware field mapping rules, including expert-level Category 1-3 transformations.

---

## Quick Start

### Prerequisites

- Python 3.10+
- Git

### Installation

```bash
# Clone and set up
git clone https://github.com/Justanamelessguy/Cross-Ontological-PathFinder.git
cd Cross-Ontological-PathFinder
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt  # if you have requirements.txt
```

---

## Project Structure

```
Cross-Ontological-PathFinder/
├── cross-ontology-eval/          # Main transformation pipeline directory
│   ├── monster_eval/             # Core pipeline code (cli.py, pipeline.py, etc.)
│   ├── monster_equivalences_llm/ # Human-curated monster pairings
│   │   └── identical.json        # 209 human-validated D&D 3.5 → PF2e pairs
│   ├── attribute_classification_and_mapping.md  # Field mapping rules (Cat1-3)
│   ├── config/                   # Pipeline configuration
│   └── mvp_results/              # MVP validation outputs (tracked as reference)
├── llm_transform/                # LLM-based candidate selection (Cat3 work in progress)
├── agent_instruction.md          # Agent workflow for LLM transformations
└── README.md                     # This file
```

---

## What This Project Does

Transforms monsters from **Dungeons & Dragons 3.5 Edition** to **Pathfinder 2nd Edition**, handling:

1. **Direct field mappings** (Category 1) - Copy shared attributes like size, type, alignment
2. **Rule-based transformations** (Category 2) - Convert CR→level, HD→HP, AC calculations
3. **Semantic reconstructions** (Category 3) - Map edition-specific mechanics to equivalents

### Key Features

- ✅ Deterministic transformations (no LLM inference required for Cat1/Cat2)
- ✅ Human-curated reference dataset (209 validated pairs in `identical.json`)
- ✅ Graph-based representation with ontology classifications
- ✅ Field mapping taxonomy with explicit rules
- ✅ MVP validation on 10 random creatures from identical pairs

---

## Usage

### Run the E2E Pipeline

```bash
cd cross-ontology-eval

# Using human-curated identical.json pairs (MVP mode)
python -m monster_eval.cli transform-and-evaluate \
  --config config/eval_v1.json \
  --input monster_equivalences_llm/identical_dict.json \
  --output-dir mvp_results
```

### Command-Line Help

```bash
python -m monster_eval.cli --help
```

---

## Understanding Categories

### Category 1 — Direct Correspondence
Fields that map directly between editions:
- Creature name, size labels (Tiny/Medium/Gargantuan)
- Shared creature/subtype traits (Aberration, Plant, Fey, etc.)
- Alignment values (LG, NG, CE)
- Movement modes, senses, languages

### Category 2 — Rule-Based Transformation
Fields requiring deterministic rules:
- `Challenge Rating` → PF2e `Creature Level`
- Hit Dice info → Hit Points
- Ability scores → ability modifiers
- Speed values, damage dice, attack bonuses

### Category 3 — Semantic Reconstruction
Fields requiring interpretation:
- Renamed creatures across editions
- Complex mechanics (full attacks, feats)
- Edition-specific mechanics without direct equivalents

See [`attribute_classification_and_mapping.md`](cross-ontology-eval/attribute_classification_and_mapping.md) for detailed rules.

---

## MVP Deliverables

### Human-Validated Reference Dataset

The repository includes **209 human-curated monster pairings** from `cross-ontology-eval/monster_equivalences_llm/identical.json`:

- ✅ Manually reviewed for semantic validity
- ✅ Validated through the E2E transformation pipeline
- ✅ Tracked in version control as reference data

### MVP Validation Results

See `cross-ontology-eval/mvp_results/identical_mvp_10_random/` for results from transforming 10 random creatures.

---

## Configuration

Edit `cross-ontology-eval/config/eval_v1.json`:

```json
{
  "pairing": {
    "source": "monster_equivalences_llm/identical_dict.json",
    "policy": "identical_only"
  },
  "llm_mode": "off"  // Deterministic, no LLM inference
}
```

---

## Files Versioned vs Ignored

### ✅ Version Control (Keep these)
- `cross-ontology-eval/monster_equivalences_llm/identical.json` - Human-curated pairs
- `attribute_classification_and_mapping.md` - Mapping taxonomy
- `agent_instruction.md` - Agent workflow

### ❌ Git Ignore (Exclude these)
- LLM-generated guesses: `best_guess.json`, `candidates.json`
- Generated artifacts: `artifacts/*`, `docs/`
- Logs and bytecode: `*.log`, `__pycache__/`

See `.gitignore` for full list.

---

## Determinism & Reproducibility

The pipeline is fully deterministic for Categories 1-2 (`llm_mode=off`), ensuring:
- Identical outputs across runs (verified via graph hash stability)
- Reproducible MVP results from `identical.json` pairs
- Stable artifact generation for reference datasets

---

## License & Attribution

The transformation code and scripts are licensed under MIT (or your choice).

Source data compliance: Ensure SRD/WotC DMCA exemption requirements when redistributing monster data. Credit original creators appropriately.

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature-name`)
3. Make your changes
4. Test against the MVP test suite
5. Submit a Pull Request

For MVP contributions, please reference `identical.json` for human validation.

---

## Resources

- [D&D 3.5 Monster Manual](https://dnd.wizards.com/articles/monster-manual) (SRD)
- [Pathfinder 2e Bestiary](https://paizo.com/pathfinder-rpg/pathfinder-bestiary)
- [WotC SRDMaterial FAQ](https://wizards.com/legal/srd-faq) for usage guidelines

---

## Contact

For questions or contributions, see the repository's GitHub Issues or Discussions.
