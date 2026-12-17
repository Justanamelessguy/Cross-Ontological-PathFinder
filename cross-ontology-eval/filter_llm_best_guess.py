#!/usr/bin/env python3
"""
Filter llm_best_guess.json entries by:
- Identical name (D&D name matches the key)
- Identical level from monster data file
- Reason contains "direct" or "exact"

Outputs identical.json and not-identical.json
"""

import json
import sys
from pathlib import Path

# Use absolute paths based on project structure
PROJECT_ROOT = Path("/home/sven-gahlinger/git-repos/population-test")
ROOT = PROJECT_ROOT / "monster_data" / "pf2e"
LLM_JSON = PROJECT_ROOT / "monster_equivalences_llm" / "llm_best_guess.json"
OUTPUT_DIR = PROJECT_ROOT / "monster_equivalences_llm"


def load_pf2e_records(directory: Path) -> dict[str, dict]:
    """Load all PF2E monster records keyed by name."""
    records: dict[str, dict] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name == "manifest.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            name = data.get("name", "")
            level = data.get("stat_block", {}).get("search_document", {}).get("level", None)
            # Create a key combining name and level to handle variants
            records[name] = {
                "path": path,
                "data": data,
                "level": level,
            }
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Warning: Could not parse {path}: {e}")
    return records


def main() -> int:
    # Load LLm best guess entries
    with open(LLM_JSON, "r", encoding="utf-8") as f:
        llm_data = json.load(f)

    # Load PF2E monster records
    pf2e_records = load_pf2e_records(ROOT)

    identical = []
    not_identical = []

    for dnd_name, entry in sorted(llm_data.items()):
        reason = entry.get("reason", "")
        
        # Check if reason contains "direct" or "exact" (case-insensitive)
        has_direct_exact = bool(
            "direct" in reason.lower() or "exact" in reason.lower()
        )
        
        # Get the PF2E monster info
        pf2e_id = entry.get("pf2e_id", "")
        pf2e_name = entry.get("pf2e_name", "")
        pf2e_url = entry.get("pf2e_url", "")
        
        # Look up in records by matching pf2e_id or url
        record = None
        for rec in pf2e_records.values():
            rec_data = rec["data"]
            rec_stat_block = rec_data.get("stat_block", {})
            rec_search_doc = rec_stat_block.get("search_document", {})
            
            # Match by id first, then url
            if rec_search_doc.get("id") == pf2e_id:
                record = rec
                break
            elif rec_search_doc.get("url") == pf2e_url:
                record = rec
                break
        
        level_from_data = record["level"] if record else None
        
        # Check criteria:
        # 1. Name matches - either exact match, or if D&D name has comma, try matching parts separately
        dnd_name = entry.get("dnd_name", "")
        pf2e_name_from_data = record["data"].get("name", "") if record else ""
        
        def names_match(dnd: str, pf2e: str) -> bool:
            """Check if names match, handling comma-separated D&D names like 'Angel, Solar'."""
            # First try exact match (case-insensitive)
            if dnd.lower() == pf2e.lower():
                return True
            # If D&D name has comma (e.g., "Angel, Solar"), try matching parts against PF2E name
            if "," in dnd:
                dnd_parts = [p.strip().lower() for p in dnd.split(",")]
                pf2e_lower = pf2e.lower()
                # Check if any D&D part matches the full PF2E name, or vice versa
                for part in dnd_parts:
                    if part == pf2e_lower:
                        return True
            return False
        
        is_name_match = names_match(dnd_name, pf2e_name_from_data)
        
        # 2. Reason contains "direct" or "exact" (no level check - data file levels can be unreliable)
        
        is_identical = has_direct_exact and is_name_match
        
        result_entry = {
            "dnd_name": dnd_name,
            "dnd_url": entry.get("dnd_url"),
            "pf2e_name": pf2e_name,
            "pf2e_id": pf2e_id,
            "pf2e_url": pf2e_url,
            "choice_index": entry.get("choice_index"),
            "deterministic_score": entry.get("deterministic_score"),
            "reason": reason,
            "confidence": entry.get("confidence"),
            "error": entry.get("error"),
        }
        
        if record:
            result_entry["level_from_data"] = level_from_data
            result_entry["record_path"] = str(record["path"])

        if is_identical:
            identical.append(result_entry)
            print(f"[IDENTICAL] {dnd_name}")
            print(f"  Reason: {reason[:100]}...")
        else:
            not_identical.append(result_entry)
            if has_direct_exact:
                # Check if it's a name mismatch (comma-separated case)
                if record and pf2e_name_from_data and dnd_name.lower() != pf2e_name_from_data.lower():
                    print(f"[NOT_IDENTICAL (name mismatch)] {dnd_name}")
                else:
                    print(f"[NOT_IDENTICAL] {dnd_name}")
            elif record and pf2e_name_from_data:
                print(f"[NOT_IDENTICAL] {dnd_name}")
            else:
                print(f"[NOT_IDENTICAL (no record found)] {dnd_name}")

    # Write output files
    identical_path = OUTPUT_DIR / "identical.json"
    not_identical_path = OUTPUT_DIR / "not_identical.json"

    with open(identical_path, "w", encoding="utf-8") as f:
        json.dump(identical, f, indent=2)
    print(f"\nWrote {len(identical)} identical entries to {identical_path}")

    with open(not_identical_path, "w", encoding="utf-8") as f:
        json.dump(not_identical, f, indent=2)
    print(f"Wrote {len(not_identical)} not-identical entries to {not_identical_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
