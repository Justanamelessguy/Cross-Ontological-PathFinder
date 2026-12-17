"""Export llm_transform run records as cross-ontology-eval ability-eval cases.

This adapter keeps generation (llm_transform) and evaluation (cross-ontology-eval)
separate but linkable by stable IDs/provenance. It does not score anything.

Usage (repo root):
  python3 llm_transform/src/export_for_eval.py --run-id <RUN_ID>
  python3 llm_transform/src/export_for_eval.py --run-id <RUN_ID> --review llm_transform/review/review_<RUN_ID>_anna.csv
  python3 llm_transform/src/export_for_eval.py --latest
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from context import load_config

ROOT = Path(__file__).resolve().parent.parent
ADAPTER_VERSION = "1.0.0"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _latest_run_id(runs: list[dict[str, Any]]) -> str:
    if not runs:
        raise SystemExit("No runs found in logs/runs.jsonl")
    return max(r["run_id"] for r in runs)


def _load_annotations(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for ann in doc.get("annotations") or []:
        key = ann.get("case_id") or f"{ann.get('source_creature_id')}::{ann.get('source_ability_id')}"
        out[key] = ann
    return out


def _load_review_decisions(paths: list[Path]) -> dict[str, dict[str, Any]]:
    # Maps case_id -> reviewed reference hints derived from human review CSV.
    # Mapping outcome is a human judgement axis; it informs decision only, never reconstruction correctness.
    by_case: dict[str, dict[str, Any]] = {}
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter=";"):
                case_id = (row.get("case_id") or "").strip()
                outcome = (row.get("mapping_outcome") or "").strip().lower()
                if not case_id or not outcome:
                    continue
                expected = None
                if outcome == "correctly_rejected":
                    expected = "unmappable"
                elif outcome in ("correctly_mapped", "partially_mapped"):
                    expected = "reconstructed"
                elif outcome in ("incorrectly_mapped", "incorrectly_rejected"):
                    # decision was wrong; keep the expected decision as the opposite family when inferable
                    result_status = (row.get("result_status") or "").strip().lower()
                    if outcome == "incorrectly_mapped":
                        expected = "unmappable"
                    elif outcome == "incorrectly_rejected":
                        expected = "reconstructed"
                    elif result_status:
                        expected = "unmappable" if result_status == "mapped" else "reconstructed"
                entry = by_case.setdefault(case_id, {"reviewers": [], "outcomes": []})
                entry["reviewers"].append(path.stem.split("_", 2)[-1])
                entry["outcomes"].append(outcome)
                if expected and "expected_decision" not in entry:
                    entry["expected_decision"] = expected
                    entry["expected_decision_source"] = f"review:{outcome}"
    return by_case


def _norm_state(status: str | None) -> str:
    s = (status or "pending").strip().lower()
    if s == "pending":
        return "pending_balancing"  # intentional: balancing excluded from LLM responsibility
    if s in ("resolved", "not_applicable", "pending_balancing", "missing_required", "unsupported_invented", "unparsed_source"):
        return s
    return "pending_balancing"


def _slot_placeholders(slots: list[dict[str, Any]]) -> dict[str, str]:
    out = {}
    for slot in slots or []:
        sid = slot.get("id")
        if not sid:
            continue
        out[sid] = _norm_state(slot.get("resolution_status"))
    return out


def _structured(ability: dict[str, Any]) -> dict[str, Any]:
    mech = ability.get("mechanics") or {}
    so = mech.get("save_outcomes") or {}
    save_kind = (ability.get("saving_throw") or "").strip()
    structured = {
        "action_cost": (ability.get("action_type") or "").strip() or None,
        "frequency": (ability.get("frequency") or "").strip() or None,
        "requirements": (ability.get("requirements") or "").strip() or None,
        "trigger": (ability.get("trigger") or "").strip() or None,
        "target": (mech.get("targets") or "").strip() or None,
        "range": (mech.get("range") or "").strip() or None,
        "area": (mech.get("area") or "").strip() or None,
        "duration": None,
        "save": {"kind": save_kind} if save_kind else None,
        "critical_success": (so.get("critical_success") or "").strip() or None,
        "success": (so.get("success") or "").strip() or None,
        "failure": (so.get("failure") or "").strip() or None,
        "critical_failure": (so.get("critical_failure") or "").strip() or None,
        "conditions": mech.get("conditions") or [],
        "damage": mech.get("damage_effects") or [],
        "immunities_exceptions": (mech.get("immunities_exceptions") or "").strip() or None,
        "restrictions": (mech.get("restrictions") or "").strip() or None,
        # keep raw mechanics for traceability (extra field, tolerated by contract)
        "mechanics_raw": mech,
        "saving_throw_kind": save_kind or None,
    }
    # drop empty values except explicit raw mechanics
    return {k: v for k, v in structured.items() if v not in (None, "", [], {}) or k == "mechanics_raw"}


def _decision(result: dict[str, Any]) -> str:
    return "unmappable" if (result.get("status") == "unmappable") else "reconstructed"


def _source_text(case: dict[str, Any]) -> str:
    # Unmasked real source content for offline evaluation. The LLM prompt was anonymized; evaluation uses the real source.
    parts = [
        f"Source attribute: {case.get('source_attribute', '')}",
        f"Source value: {case.get('source_value', '')}",
        "",
        (case.get("description") or "").strip(),
    ]
    return "\n".join(parts).strip()


def build_case(record: dict[str, Any], case: dict[str, Any], *, review: dict[str, Any] | None = None, annotation: dict[str, Any] | None = None) -> dict[str, Any] | None:
    result = record.get("result")
    if not isinstance(result, dict):
        return None
    ability = result.get("ability") or {}
    source_creature_id = record.get("source_creature_id") or case.get("source_creature_id") or case.get("monster_id")
    source_ability_id = record.get("source_ability_id") or case.get("source_ability_id")
    # graph-link IDs (deterministic, same scheme as cross-ontology-eval)
    basis = {
        "source_creature_id": source_creature_id,
        "ability_name": str(case.get("source_value") or ability.get("name") or "ability").lower(),
        "source_text": _source_text(case),
    }
    graph_ability_node_id = "abl:" + hashlib.sha256(json.dumps(basis, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]

    reviewed_reference = None
    expected_decision = None
    if annotation and annotation.get("expected_decision"):
        expected_decision = annotation["expected_decision"]
    elif review and review.get("expected_decision"):
        expected_decision = review["expected_decision"]
    if expected_decision or annotation:
        reviewed_reference = {
            "expected_decision": expected_decision,
            "source": "annotation" if annotation else "review",
            "review_outcomes": (review or {}).get("outcomes"),
            "component_correspondences": (annotation or {}).get("component_correspondences"),
        }

    return {
        "case_id": record.get("case_id"),
        "source_creature_id": source_creature_id,
        "target_pf2e_reference_id": (record.get("target_creature_id") or case.get("target_creature_id") or None) or None,
        "source_ability": {
            "source_ability_id": source_ability_id,
            "name": case.get("source_value") or ability.get("name") or "",
            "original_text": _source_text(case),
            "extracted_context": {
                "source_attribute": case.get("source_attribute"),
                "source_value": case.get("source_value"),
                "mapping_category": case.get("mapping_category"),
                "stat_block_fields": case.get("stat_block_fields") or {},
            },
        },
        "llm_output": {
            "decision": _decision(result),
            "mapped": result.get("status") == "mapped",
            "unmappable": result.get("status") == "unmappable",
            "target_name": ability.get("name") or "",
            "target_text": ability.get("effect") or "",
            "structured": _structured(ability),
            "placeholders": _slot_placeholders(ability.get("slots") or []),
            "rationale": result.get("preserved_function") or "",
        },
        "reviewed_reference": reviewed_reference,
        "metadata": {
            "adapter_version": ADAPTER_VERSION,
            "run_id": record.get("run_id"),
            "variant": record.get("variant"),
            "label": record.get("label"),
            "mapping_category": record.get("mapping_category"),
            "split": record.get("split"),
            "validator_status": record.get("status"),
            "model": record.get("model"),
            "digest": record.get("digest"),
            "ollama_version": record.get("ollama_version"),
            "prompt_hash": record.get("prompt_hash"),
            "schema_hash": record.get("schema_hash"),
            "eval_hash": record.get("eval_hash"),
            "config": record.get("config"),
            "library": record.get("library"),
            "context_meta": record.get("context_meta"),
            "extract_flags": record.get("extract_flags"),
            "attempts_count": len(record.get("attempts") or []),
            "errors_last": (record.get("attempts") or [{}])[-1].get("errors") if record.get("attempts") else [],
            "warnings_last": (record.get("attempts") or [{}])[-1].get("warnings") if record.get("attempts") else [],
            "preserved_function": result.get("preserved_function"),
            "unmappable_reason": result.get("unmappable_reason"),
            "graph_links": {
                "source_creature_id": source_creature_id,
                "source_ability_id": source_ability_id,
                "target_reference_id": (record.get("target_creature_id") or case.get("target_creature_id") or None) or None,
                "graph_ability_node_id_hint": graph_ability_node_id,
                "link_mode": "id_level",
            },
        },
        "transformation_run_id": record.get("run_id"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--latest", action="store_true")
    ap.add_argument("--review", action="append", default=[], help="review CSV path (optional, can repeat)")
    ap.add_argument("--annotations", default=None, help="semantic reference annotations JSON")
    ap.add_argument("--cases", default=None, help="extracted cases JSONL (default: config paths.cases_extracted)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    cfg = load_config()
    runs = _read_jsonl(ROOT / cfg["paths"]["runs_log"])
    cases_path = Path(args.cases) if args.cases else (ROOT / cfg["paths"]["cases_extracted"])
    cases = {c["case_id"]: c for c in _read_jsonl(cases_path)}
    run_id = args.run_id or (_latest_run_id(runs) if args.latest or not args.run_id else args.run_id)

    annotations_path = Path(args.annotations) if args.annotations else (ROOT.parent / "cross-ontology-eval" / "config" / "ability_semantic_references_v1.json")
    annotations = _load_annotations(annotations_path)
    review = _load_review_decisions([Path(p) for p in args.review])

    selected = [r for r in runs if r.get("run_id") == run_id]
    if not selected:
        raise SystemExit(f"No records for run_id={run_id}")
    # keep last record per case
    last: dict[str, dict[str, Any]] = {}
    for r in selected:
        last[r["case_id"]] = r

    exported = []
    skipped = []
    for case_id, rec in last.items():
        case = cases.get(case_id)
        if not case:
            skipped.append({"case_id": case_id, "reason": "missing_extracted_case"})
            continue
        built = build_case(rec, case, review=review.get(case_id), annotation=annotations.get(case_id))
        if built is None:
            skipped.append({"case_id": case_id, "reason": "missing_result"})
            continue
        exported.append(built)

    out = Path(args.out) if args.out else (ROOT / "eval" / f"ability_eval_cases_{run_id}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "adapter_version": ADAPTER_VERSION,
        "run_id": run_id,
        "n_selected_records": len(selected),
        "n_exported_cases": len(exported),
        "n_skipped": len(skipped),
        "skipped": skipped,
        "source_run_log": str((ROOT / cfg["paths"]["runs_log"]).resolve()),
        "source_cases": str(cases_path.resolve()),
        "annotations": str(annotations_path),
        "reviews": args.review,
    }
    payload = {"manifest": manifest, "cases": exported}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
