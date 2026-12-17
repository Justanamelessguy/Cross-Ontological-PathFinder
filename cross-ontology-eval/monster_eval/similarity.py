"""Deterministic graph similarity, attribute comparison and weighted scoring."""

from __future__ import annotations

from collections import Counter
from typing import Any

import networkx as nx

from . import ir
from .util import canonical_json

EDGE_CATEGORIES = {
    "HAS_TRAIT": "creature_trait",
    "HAS_DAMAGE_TYPE": "damage",
    "HAS_STATISTIC": "numeric_statistic",
    "HAS_ABILITY": "ability_existence",
    "HAS_ACTION": "action_cost",
    "HAS_ACTION_COST": "action_cost",
    "HAS_ATTACK": "attack",
    "HAS_TRIGGER": "trigger",
    "APPLIES_CONDITION": "condition",
    "DEALS_DAMAGE": "damage",
    "HAS_EFFECT": "effect_relation",
    "DEPENDS_ON": "effect_relation",
    "MODIFIES_STATISTIC": "effect_relation",
    "HAS_STACKING_RULE": "stacking_rule",
    "HAS_REQUIREMENT": "other",
    "HAS_RANGE": "other",
    "HAS_FREQUENCY": "other",
    "HAS_DURATION": "other",
    "HAS_UNRESOLVED_TEXT": "descriptive_text",
}
SKIP_NODE_ATTRIBUTES = {
    "provenance", "record_id", "record_name", "node_type", "id",
    "original_name", "canonical_name",
}


def prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    jaccard = tp / (tp + fp + fn) if tp + fp + fn else 1.0
    return {
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "jaccard": round(jaccard, 6),
    }


def _match_value(left: Any, right: Any, tolerance: float, attribute: str) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return abs(float(left) - float(right)) <= tolerance
    if isinstance(left, str) and isinstance(right, str):
        return left == right
    if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
        return canonical_json(list(left)) == canonical_json(list(right))
    return canonical_json(left) == canonical_json(right)


def compare_attributes(
    alignment: dict[str, Any],
    reference: nx.MultiDiGraph,
    output: nx.MultiDiGraph,
    config: Any,
) -> dict[str, Any]:
    tolerances = config.get("numeric_tolerances", {})
    statuses: Counter[str] = Counter()
    details: list[dict[str, Any]] = []
    for match in alignment["matched_nodes"]:
        ref_attrs = dict(reference.nodes[match["reference_id"]])
        out_attrs = dict(output.nodes[match["output_id"]])
        for attribute in sorted(set(ref_attrs) | set(out_attrs)):
            if attribute in SKIP_NODE_ATTRIBUTES:
                continue
            in_ref, in_out = attribute in ref_attrs, attribute in out_attrs
            if not in_ref or not in_out:
                status = "missing_reference" if not in_ref else "missing_output"
                statuses[status] += 1
                details.append(
                    {
                        "scope": "node", "owner": match["owner"],
                        "name": match["canonical_name"], "attribute": attribute,
                        "status": status,
                        "reference_value": ref_attrs.get(attribute),
                        "output_value": out_attrs.get(attribute),
                    }
                )
                continue
            left, right = ref_attrs[attribute], out_attrs[attribute]
            if left is None and right is None:
                status = (
                    "unresolved"
                    if ref_attrs.get("parse_status") in ("unparsed", "unknown")
                    else "exact_match"
                )
            elif _match_value(left, right, float(tolerances.get(attribute, 0)), attribute):
                status = "exact_match"
            else:
                status = "mismatch"
            statuses[status] += 1
            if status != "exact_match":
                details.append(
                    {
                        "scope": "node", "owner": match["owner"],
                        "name": match["canonical_name"], "attribute": attribute,
                        "status": status,
                        "reference_value": left, "output_value": right,
                    }
                )
    compared = sum(statuses.values())
    # Unresolved fields are neither a confirmed match nor a conversion error:
    # both sides explicitly declare the same absence of parsed information.
    agreement = statuses["exact_match"] + statuses["unresolved"]
    return {
        "compared_attributes": compared,
        "status_counts": dict(sorted(statuses.items())),
        "exact_match_rate": round(statuses["exact_match"] / compared, 6) if compared else 0.0,
        "agreement_rate": round(agreement / compared, 6) if compared else 0.0,
        "unresolved_rate": round(statuses["unresolved"] / compared, 6) if compared else 0.0,
        "details": [
            detail for detail in details if detail["status"] != "unresolved"
        ],
        "unresolved_details": [
            detail for detail in details if detail["status"] == "unresolved"
        ],
    }


def category_for_node(attrs: dict[str, Any], config: Any) -> str:
    category_map = config.get("category_map", {})
    node_type = str(attrs.get("node_type", ""))
    if node_type == "Statistic":
        overrides = config.get("statistic_category_overrides", {})
        return str(overrides.get(attrs.get("statistic_type"), category_map.get(node_type, "other")))
    return str(category_map.get(node_type, "other"))


def compute_categories(
    alignment: dict[str, Any],
    reference: nx.MultiDiGraph,
    output: nx.MultiDiGraph,
    config: Any,
) -> dict[str, Any]:
    counts: dict[str, dict[str, int]] = {}

    def bucket(category: str) -> dict[str, int]:
        return counts.setdefault(category, {"tp": 0, "fp": 0, "fn": 0})

    for match in alignment["matched_nodes"]:
        bucket(category_for_node(reference.nodes[match["reference_id"]], config))["tp"] += 1
    for node in alignment["missing_nodes"]:
        bucket(category_for_node(reference.nodes[node["id"]], config))["fn"] += 1
    for node in alignment["extra_nodes"]:
        bucket(category_for_node(output.nodes[node["id"]], config))["fp"] += 1
    for edge in alignment["matched_edges"]:
        bucket(EDGE_CATEGORIES.get(edge["reference_rel"], "other"))["tp"] += 1
    for edge in alignment["missing_edges"]:
        bucket(EDGE_CATEGORIES.get(edge["reference_rel"], "other"))["fn"] += 1
    for edge in alignment["incorrect_edges"]:
        bucket(EDGE_CATEGORIES.get(edge["reference_rel"], "other"))["fn"] += 1
    for edge in alignment["extra_edges"]:
        bucket(EDGE_CATEGORIES.get(edge["output_rel"], "other"))["fp"] += 1

    weights = config.get("weights", {})
    categories: dict[str, Any] = {}
    weighted_sum = 0.0
    weight_sum = 0.0
    for category in sorted(set(counts) | set(weights)):
        values = counts.get(category, {"tp": 0, "fp": 0, "fn": 0})
        metrics = prf(values["tp"], values["fp"], values["fn"])
        weight = float(weights.get(category, 1.0))
        present = category in counts
        categories[category] = {
            **metrics,
            "weight": weight,
            "present": present,
        }
        # Absent categories carry no evidence; including them with F1=0 would
        # penalise a correct conversion for mechanics simply not present in the
        # reference statblock.
        if present:
            weighted_sum += weight * metrics["f1"]
            weight_sum += weight
    return {
        "categories": categories,
        "weighted_semantic_agreement": round(weighted_sum / weight_sum, 6) if weight_sum else 1.0,
        "weight_sum": round(weight_sum, 6),
        "weighted_contributions": {
            category: round(
                float(weights.get(category, 1.0)) * categories[category]["f1"] / weight_sum, 6
            )
            if weight_sum and categories[category]["present"] else 0.0
            for category in categories
        },
    }


def structural_agreement(
    alignment: dict[str, Any], reference: nx.MultiDiGraph, output: nx.MultiDiGraph
) -> dict[str, Any]:
    edge_metrics = prf(
        len(alignment["matched_edges"]),
        len(alignment["extra_edges"]),
        len(alignment["missing_edges"]) + len(alignment["incorrect_edges"]),
    )
    ref_profile = Counter(
        data.get("rel", key) for _, _, key, data in reference.edges(keys=True, data=True)
    )
    out_profile = Counter(
        data.get("rel", key) for _, _, key, data in output.edges(keys=True, data=True)
    )
    keys = set(ref_profile) | set(out_profile)
    intersection = sum(min(ref_profile[key], out_profile[key]) for key in keys)
    union = sum(max(ref_profile[key], out_profile[key]) for key in keys)
    return {
        "edge_f1": edge_metrics["f1"],
        "edge_metrics": edge_metrics,
        "relationship_type_profile_jaccard": round(intersection / union, 6) if union else 1.0,
        "reference_relationship_profile": dict(sorted(ref_profile.items())),
        "output_relationship_profile": dict(sorted(out_profile.items())),
        "notes": (
            "Exact graph edit distance / maximum common subgraph is intentionally not "
            "computed: it is superlinear on dense statblock graphs. Node and edge F1 "
            "plus the relationship-type profile are used instead."
        ),
    }


def parsing_diagnostics(record: ir.IRRecord | None) -> dict[str, Any]:
    if record is None:
        return {"available": False}
    return {
        "available": True,
        "unresolved_text_entries": len(record.unresolved_text),
        "unparsed_or_unknown_fields": ir.count_unparsed(record),
        "identity_status": record.extraction.identity_status,
        "identity_notes": record.extraction.identity_notes,
        "parsers": record.extraction.parsers,
        "parser_version": record.extraction.parser_version,
    }


def diagnose(
    alignment: dict[str, Any],
    reference_validation: dict[str, Any] | None,
    output_validation: dict[str, Any] | None,
    reference_parsing: dict[str, Any],
    output_parsing: dict[str, Any],
    pair_status: str,
) -> dict[str, Any]:
    categories: list[str] = []
    if pair_status != "evaluable":
        categories.append("incorrect_pairing")
    if reference_parsing.get("unresolved_text_entries", 0) or output_parsing.get("unresolved_text_entries", 0):
        categories.append("parsing_or_extraction_limit")
    if reference_parsing.get("identity_status") == "conflict" or output_parsing.get("identity_status") == "conflict":
        categories.append("data_integrity")
    if output_validation and not output_validation.get("valid", True):
        categories.append("ontology_or_schema_limitation")
    if alignment["missing_nodes"] or alignment["missing_edges"] or alignment["incorrect_edges"]:
        categories.append("possible_conversion_error")
    if alignment["extra_nodes"] or alignment["extra_edges"]:
        categories.append("additional_output_content")
    return {
        "categories": sorted(set(categories)) or ["full_agreement"],
        "explanation": (
            "Categories are independent hypotheses; a poor score can have several "
            "causes and these are not collapsed into one error label."
        ),
    }


def evaluate_pair(
    config: Any,
    pair: dict[str, Any],
    reference_graph: nx.MultiDiGraph,
    output_graph: nx.MultiDiGraph,
    reference_validation: dict[str, Any] | None = None,
    output_validation: dict[str, Any] | None = None,
    reference_ir: ir.IRRecord | None = None,
    output_ir: ir.IRRecord | None = None,
    alignment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from .alignment import align_graphs

    alignment = alignment or align_graphs(reference_graph, output_graph, config)
    node_metrics = prf(
        len(alignment["matched_nodes"]),
        len(alignment["extra_nodes"]),
        len(alignment["missing_nodes"]),
    )
    edge_metrics = prf(
        len(alignment["matched_edges"]),
        len(alignment["extra_edges"]),
        len(alignment["missing_edges"]) + len(alignment["incorrect_edges"]),
    )
    attributes = compare_attributes(alignment, reference_graph, output_graph, config)
    categories = compute_categories(alignment, reference_graph, output_graph, config)
    structure = structural_agreement(alignment, reference_graph, output_graph)
    ref_parsing = parsing_diagnostics(reference_ir)
    out_parsing = parsing_diagnostics(output_ir)
    return {
        "evaluation_version": "1.0.0",
        "pair": pair,
        "node_agreement": node_metrics,
        "relationship_agreement": edge_metrics,
        "attribute_agreement": attributes,
        "structural_agreement": structure,
        "categories": categories,
        "scores": {
            "node_f1": node_metrics["f1"],
            "relationship_f1": edge_metrics["f1"],
            "attribute_exact_match_rate": attributes["exact_match_rate"],
            "attribute_agreement_rate": attributes["agreement_rate"],
            "attribute_unresolved_rate": attributes["unresolved_rate"],
            "structural_f1": structure["edge_f1"],
            "weighted_semantic_agreement": categories["weighted_semantic_agreement"],
            "components_are_reported_separately": True,
        },
        "ontology_conformance": {
            "reference": reference_validation,
            "output": output_validation,
        },
        "parsing": {"reference": ref_parsing, "output": out_parsing},
        "diagnostics": diagnose(
            alignment, reference_validation, output_validation,
            ref_parsing, out_parsing, str(pair.get("status", "evaluable")),
        ),
        "differences": {
            "missing_nodes": alignment["missing_nodes"],
            "additional_nodes": alignment["extra_nodes"],
            "missing_relationships": alignment["missing_edges"],
            "incorrect_relationships": alignment["incorrect_edges"],
            "additional_relationships": alignment["extra_edges"],
            "attribute_mismatches": attributes["details"],
            "attribute_unresolved": attributes["unresolved_details"],
        },
        "alignment_method_counts": alignment["method_counts"],
    }
