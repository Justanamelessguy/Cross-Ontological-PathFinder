#!/usr/bin/env python3
"""
Expand multi-column D&D stat blocks into variants, re-run matching, and
carry over human review locks (minus locks for split parents).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "news-module"))

from monster_matcher import load_dnd, load_pf2e, match_all, write_outputs
from monster_variants import adjust_review_state, expand_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dnd-dir", default="./monster_data/dnd35")
    parser.add_argument("--pf2e-dir", default="./monster_data/pf2e")
    parser.add_argument("--cache-dir", default="./monster_cache")
    parser.add_argument("--expanded-dir", default="./monster_data/dnd35_expanded")
    parser.add_argument("--equiv-dir", default="./monster_equivalences_expanded")
    parser.add_argument("--review-file", default="./monster_equivalences/reviewed.json")
    parser.add_argument("--top-n", type=int, default=3)
    parser.add_argument("--min-score", type=float, default=0.35)
    args = parser.parse_args()

    print("Expanding multi-column stat blocks...")
    expanded = expand_dataset(
        Path(args.dnd_dir), Path(args.cache_dir), Path(args.expanded_dir)
    )
    print(f"  original records: {expanded['original']}")
    print(f"  new variants:     {len(expanded['new_variants'])}")
    print(f"  merged columns:   {len(expanded['merged_columns'])}")
    print(f"  group parents:    {len(expanded['group_parents'])}")
    for parent in sorted(expanded["group_parents"])[:15]:
        print(f"    - {parent}")

    review_out = Path(args.equiv_dir) / "reviewed.json"
    cleared = adjust_review_state(
        Path(args.review_file),
        expanded["group_parents"],
        review_out,
        previous_output=review_out if review_out != Path(args.review_file) else None,
    )
    print(f"  review locks cleared for split parents: {cleared}")

    print("\nRe-running matcher on expanded dataset...")
    dnd = load_dnd(Path(args.expanded_dir))
    pf2e = load_pf2e(Path(args.pf2e_dir))
    print(f"  matched D&D creatures: {len(dnd)} (group parents excluded)")
    result = match_all(
        dnd, pf2e, top_n=max(1, args.top_n), min_score=args.min_score
    )
    write_outputs(result, Path(args.equiv_dir))

    print("\n--- Stats ---")
    for key, value in result["stats"].items():
        print(f"  {key}: {value}")

    print("\n--- Variant spot checks ---")
    guesses = result["best_guess"]
    for name in [
        "Air Elemental, Small", "Air Elemental, Medium", "Air Elemental, Large",
        "Five-Headed Hydra", "Seven-Headed Hydra", "Werebear, Bear Form",
        "Aboleth Mage", "Monstrous Spider, Tiny", "Monstrous Spider, Colossal",
    ]:
        entry = guesses.get(name)
        if entry:
            print(f"  {name:32} -> {entry['pf2e_name']:32} ({entry['score']})")
        else:
            print(f"  {name:32} -> (no candidate)")

    print(f"\nExpanded dataset: {Path(args.expanded_dir).absolute()}")
    print(f"Equivalences:     {Path(args.equiv_dir).absolute()}")
    print(f"Review file:      {review_out.absolute()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
