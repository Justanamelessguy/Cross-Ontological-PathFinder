#!/usr/bin/env python3
"""Run deterministic pre-filtering and rough alignment of the two datasets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "news-module"))

from monster_matcher import load_dnd, load_pf2e, match_all, write_outputs


def spot_check(result: dict[str, Any]) -> None:
    print("\n--- Spot checks ---")
    guesses = result["best_guess"]
    for name in ["Ogre", "Balor", "Pit Fiend", "Aboleth", "Black Dragon", "Goblin", "Allip"]:
        entry = guesses.get(name)
        if entry:
            print(f"  {name:18} -> {entry['pf2e_name']:35} (score {entry['score']})")
        else:
            print(f"  {name:18} -> (no candidate)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dnd-dir", default="./monster_data/dnd35")
    parser.add_argument("--pf2e-dir", default="./monster_data/pf2e")
    parser.add_argument("--output-dir", default="./monster_equivalences")
    parser.add_argument("--top-n", type=int, default=3)
    parser.add_argument(
        "--min-score",
        type=float,
        default=0.35,
        help="Drop candidates scoring below this (default: 0.35)",
    )
    args = parser.parse_args()

    dnd = load_dnd(Path(args.dnd_dir))
    pf2e = load_pf2e(Path(args.pf2e_dir))
    print(f"Loaded {len(dnd)} D&D monsters and {len(pf2e)} PF2e monsters")

    result = match_all(
        dnd, pf2e, top_n=max(1, args.top_n), min_score=args.min_score
    )
    write_outputs(result, Path(args.output_dir))

    stats = result["stats"]
    print("\n--- Stats ---")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    spot_check(result)
    print(f"\nOutputs written to {Path(args.output_dir).absolute()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
