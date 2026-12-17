#!/usr/bin/env python3
"""
Stateless LLM final match: top-10 deterministic candidates -> one LLM pick.

Uses qwen3.5:9b over Ollama HTTP. Sequential, checkpointed, resumable.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "news-module"))

from llm_matcher import run_llm_matching
from monster_matcher import load_dnd, load_pf2e, match_all


def load_records(directory: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name == "manifest.json":
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        records[data["name"]] = data
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host", default=os.environ.get("OLLAMA_HOST", "http://172.17.0.1:11434")
    )
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--dnd-dir", default="./monster_data/dnd35_expanded")
    parser.add_argument("--pf2e-dir", default="./monster_data/pf2e")
    parser.add_argument("--output-dir", default="./monster_equivalences_llm")
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--limit", type=int, default=None, help="Process only the first N monsters")
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--progress-every", type=int, default=10)
    args = parser.parse_args()

    print("Building deterministic top-10 shortlists...")
    dnd_sides = load_dnd(Path(args.dnd_dir))
    pf2e_sides = load_pf2e(Path(args.pf2e_dir))
    deterministic = match_all(
        dnd_sides, pf2e_sides, top_n=max(1, args.top_n), min_score=0.0
    )

    dnd_records = load_records(Path(args.dnd_dir))
    pf2e_records = load_records(Path(args.pf2e_dir))
    pf2e_by_id = {
        str(rec.get("stat_block", {}).get("search_document", {}).get("id", "")): rec
        for rec in pf2e_records.values()
    }

    tasks = []
    for name, entry in deterministic["candidates"].items():
        dnd = dnd_records.get(name)
        if dnd is None:
            continue
        candidates = []
        for candidate in entry["candidates"]:
            enriched = dict(candidate)
            enriched["record"] = pf2e_by_id.get(candidate.get("pf2e_id", ""))
            candidates.append(enriched)
        tasks.append((dnd, candidates))

    if args.limit is not None:
        tasks = tasks[: args.limit]

    print(f"Prepared {len(tasks)} LLM tasks (stateless, one independent call each)")

    stats = run_llm_matching(
        tasks,
        host=args.host,
        model=args.model,
        timeout=args.timeout,
        output_dir=Path(args.output_dir),
        retries=max(0, args.retries),
        progress_every=max(1, args.progress_every),
    )
    print("\n--- LLM run stats ---")
    for key, value in stats.items():
        if key != "summary":
            print(f"  {key}: {value}")
    print(f"  output: {stats['summary'].absolute()}")
    return 0 if stats["successful"] else 1


if __name__ == "__main__":
    sys.exit(main())
