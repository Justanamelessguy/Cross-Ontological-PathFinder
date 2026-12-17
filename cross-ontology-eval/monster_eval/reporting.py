"""Per-creature and dataset-level evaluation reports."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from .util import canonical_json, write_json


def write_per_creature_report(path: str | Path, evaluation: dict[str, Any]) -> None:
    write_json(path, evaluation)


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 6) if values else 0.0


def build_dataset_report(
    evaluations: list[dict[str, Any]],
    inventory: dict[str, Any],
    integrity: dict[str, Any],
    pairing: dict[str, Any],
    ontology_summary: dict[str, Any] | None,
    run_manifest: dict[str, Any],
    errors: list[dict[str, Any]],
) -> dict[str, Any]:
    scores = [item["scores"] for item in evaluations]
    parsing = [item.get("parsing", {}) for item in evaluations]
    diagnostic_counts: dict[str, int] = {}
    for item in evaluations:
        for category in item.get("diagnostics", {}).get("categories", []):
            diagnostic_counts[category] = diagnostic_counts.get(category, 0) + 1
    return {
        "report_version": "1.0.0",
        "run_manifest": run_manifest,
        "processing": {
            "records_ingested": inventory.get("total_records", 0),
            "load_errors": sum(
                len(items) for items in inventory.get("load_errors", {}).values()
            ),
            "integrity_errors": integrity.get("error_count", 0),
            "integrity_warnings": integrity.get("warning_count", 0),
            "quarantined_reference_records": len(integrity.get("quarantined_reference_ids", [])),
            "mapped_entries": pairing.get("mapped_entries", 0),
            "evaluable_pairs": len(pairing.get("evaluable_pair_ids", [])),
            "unevaluable_pairs": pairing.get("status_counts", {}).get("unevaluable", 0),
            "evaluated_pairs": len(evaluations),
            "evaluation_failures": sum(
                1 for item in errors if item.get("stage") in ("evaluate", "graph", "ir")
            ),
            "errors_total": len(errors),
        },
        "data_quality": {
            "unresolved_reference_entries": sum(
                item.get("reference", {}).get("unresolved_text_entries", 0) for item in parsing
            ),
            "unresolved_output_entries": sum(
                item.get("output", {}).get("unresolved_text_entries", 0) for item in parsing
            ),
            "unparsed_or_unknown_reference_fields": sum(
                item.get("reference", {}).get("unparsed_or_unknown_fields", 0) for item in parsing
            ),
            "unparsed_or_unknown_output_fields": sum(
                item.get("output", {}).get("unparsed_or_unknown_fields", 0) for item in parsing
            ),
            "diagnostic_category_counts": dict(sorted(diagnostic_counts.items())),
        },
        "ontology_conformance_summary": ontology_summary,
        "aggregate_scores": {
            "mean_node_f1": _mean([item["node_f1"] for item in scores]),
            "mean_relationship_f1": _mean([item["relationship_f1"] for item in scores]),
            "mean_attribute_exact_match_rate": _mean(
                [item["attribute_exact_match_rate"] for item in scores]
            ),
            "mean_attribute_agreement_rate": _mean(
                [item["attribute_agreement_rate"] for item in scores]
            ),
            "mean_attribute_unresolved_rate": _mean(
                [item["attribute_unresolved_rate"] for item in scores]
            ),
            "mean_structural_f1": _mean([item["structural_f1"] for item in scores]),
            "mean_weighted_semantic_agreement": _mean(
                [item["weighted_semantic_agreement"] for item in scores]
            ),
            "component_scores_are_reported_per_creature": True,
        },
        "evaluations": [
            {
                "pair_id": item["pair"]["pair_id"],
                "dnd_name": item["pair"]["dnd_name"],
                "reference_id": item["pair"]["reference_id"],
                "reference_name": item["pair"]["reference_name"],
                "scores": item["scores"],
                "diagnostic_categories": item["diagnostics"]["categories"],
            }
            for item in sorted(
                evaluations, key=lambda item: str(item["pair"]["pair_id"])
            )
        ],
        "errors": errors,
    }


def write_summary_csv(path: str | Path, dataset_report: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "pair_id", "dnd_name", "reference_id", "reference_name", "node_f1",
        "relationship_f1", "attribute_exact_match_rate", "attribute_agreement_rate",
        "attribute_unresolved_rate", "structural_f1", "weighted_semantic_agreement",
        "diagnostic_categories",
    ]
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in dataset_report["evaluations"]:
            scores = item["scores"]
            writer.writerow(
                {
                    **{key: item[key] for key in fieldnames[:4]},
                    **{key: scores[key] for key in fieldnames[4:11]},
                    "diagnostic_categories": "|".join(item["diagnostic_categories"]),
                }
            )


def report_is_deterministic(first: dict[str, Any], second: dict[str, Any]) -> bool:
    """Ignore only explicitly timestamped metadata when comparing two runs."""
    return canonical_json(first) == canonical_json(second)
