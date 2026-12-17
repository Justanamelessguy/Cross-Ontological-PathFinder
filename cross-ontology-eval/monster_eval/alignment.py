"""Deterministic, one-to-one reference/output graph alignment."""

from __future__ import annotations

from typing import Any

import networkx as nx

from .util import canonical_json, canonical_term, sha256_text

# Attributes that participate in semantic identity; large text and provenance
# are compared separately as attributes, never used for identity.
IDENTITY_ATTRIBUTES = (
    "statistic_type", "value", "unit", "value_status", "action_cost", "frequency",
    "triggers", "range", "duration", "attack_bonus", "attack_type",
    "damage_formula", "condition_value", "damage_type", "aliases", "level",
    "size", "rarity", "owner",
)
COMPARABLE_TEXT_ATTRIBUTES = (
    "frequency", "triggers", "requirements", "range", "targets", "duration",
)


class AliasResolver:
    def __init__(self, document: dict[str, Any]) -> None:
        self.overrides = {
            canonical_term(key): canonical_term(value)
            for key, value in (document.get("canonical_overrides") or {}).items()
        }
        self.aliases: dict[str, str] = {}
        for canonical, values in (document.get("term_aliases") or {}).items():
            target = self.overrides.get(canonical_term(canonical), canonical_term(canonical))
            for value in values:
                self.aliases[canonical_term(value)] = target

    def canon(self, value: Any) -> str:
        term = canonical_term(str(value or ""))
        return self.overrides.get(term, self.aliases.get(term, term))


def _identity_fingerprint(attrs: dict[str, Any], aliases: AliasResolver) -> tuple[Any, ...]:
    selected = []
    for key in IDENTITY_ATTRIBUTES:
        if key not in attrs:
            continue
        value = attrs[key]
        if key in ("owner",):
            value = aliases.canon(value)
        elif key in ("canonical_name",):
            value = aliases.canon(value)
        elif isinstance(value, str):
            value = aliases.canon(value)
        elif isinstance(value, (list, tuple)):
            value = tuple(aliases.canon(item) for item in value)
        if isinstance(value, (dict, list, tuple)):
            value = canonical_json(value)
        selected.append((key, value))
    return tuple(sorted(selected))


def _semantic_key(attrs: dict[str, Any], aliases: AliasResolver) -> tuple[str, str, str]:
    return (
        str(attrs.get("node_type", "")),
        aliases.canon(attrs.get("owner")),
        aliases.canon(attrs.get("canonical_name")),
    )


def _score_semantic(ref: dict[str, Any], out: dict[str, Any], aliases: AliasResolver) -> float:
    ref_fp = dict(_identity_fingerprint(ref, aliases))
    out_fp = dict(_identity_fingerprint(out, aliases))
    keys = set(ref_fp) | set(out_fp)
    if not keys:
        return 1.0 if _semantic_key(ref, aliases) == _semantic_key(out, aliases) else 0.0
    matches = sum(1 for key in keys if key in ref_fp and key in out_fp and ref_fp[key] == out_fp[key])
    return matches / len(keys)


def align_graphs(
    reference: nx.MultiDiGraph,
    output: nx.MultiDiGraph,
    config: Any,
) -> dict[str, Any]:
    aliases = AliasResolver(config.aliases_document)
    matching = config.get("matching", {})
    ref_nodes = dict(reference.nodes(data=True))
    out_nodes = dict(output.nodes(data=True))
    remaining_ref = set(ref_nodes)
    remaining_out = set(out_nodes)
    matches: list[dict[str, Any]] = []

    def accept(ref_id: str, out_id: str, method: str, score: float = 1.0) -> None:
        matches.append(
            {
                "reference_id": ref_id,
                "output_id": out_id,
                "method": method,
                "score": round(float(score), 6),
                "reference_type": ref_nodes[ref_id].get("node_type"),
                "output_type": out_nodes[out_id].get("node_type"),
                "canonical_name": ref_nodes[ref_id].get("canonical_name"),
                "owner": ref_nodes[ref_id].get("owner"),
            }
        )
        remaining_ref.discard(ref_id)
        remaining_out.discard(out_id)

    # Stable semantic IDs are derived from record identity, node type, canonical
    # key and ordinal.  An identical ID is therefore an exact identity match;
    # this also resolves duplicate canonical keys unambiguously and makes
    # reference-vs-reference identity exact by construction.
    for node_id in sorted(remaining_ref & remaining_out):
        accept(node_id, node_id, "exact_stable_id")

    if matching.get("exact", True):
        exact: dict[tuple[Any, ...], list[str]] = {}
        for node_id in sorted(remaining_ref):
            key = (
                _semantic_key(ref_nodes[node_id], aliases)
                + (_identity_fingerprint(ref_nodes[node_id], aliases),)
            )
            exact.setdefault(key, []).append(node_id)
        for node_id in sorted(remaining_out):
            key = (
                _semantic_key(out_nodes[node_id], aliases)
                + (_identity_fingerprint(out_nodes[node_id], aliases),)
            )
            if len(exact.get(key, [])) == 1:
                accept(exact[key][0], node_id, "exact_canonical_identity")

    if matching.get("alias", True):
        alias_groups: dict[tuple[str, str, str], list[str]] = {}
        for node_id in sorted(remaining_ref):
            alias_groups.setdefault(_semantic_key(ref_nodes[node_id], aliases), []).append(node_id)
        for node_id in sorted(remaining_out):
            key = _semantic_key(out_nodes[node_id], aliases)
            candidates = alias_groups.get(key, [])
            if len(candidates) == 1:
                accept(candidates[0], node_id, "alias_or_explicit_equivalence")

    if matching.get("typed_semantic", True):
        min_score = float(matching.get("typed_semantic_min_score", 0.6))
        min_margin = float(matching.get("typed_semantic_min_margin", 0.1))
        groups: dict[tuple[str, str], list[str]] = {}
        for node_id in sorted(remaining_ref):
            attrs = ref_nodes[node_id]
            groups.setdefault(
                (str(attrs.get("node_type", "")), aliases.canon(attrs.get("owner"))), []
            ).append(node_id)
        out_by_type: dict[tuple[str, str], list[str]] = {}
        for node_id in sorted(remaining_out):
            attrs = out_nodes[node_id]
            out_by_type.setdefault(
                (str(attrs.get("node_type", "")), aliases.canon(attrs.get("owner"))), []
            ).append(node_id)
        for group_key in sorted(set(groups) & set(out_by_type)):
            unresolved_pairs: list[tuple[str, str, float]] = []
            for ref_id in groups[group_key]:
                best: tuple[str, float] | None = None
                second = 0.0
                for out_id in out_by_type[group_key]:
                    score = _score_semantic(ref_nodes[ref_id], out_nodes[out_id], aliases)
                    if best is None or score > best[1]:
                        second = best[1] if best else 0.0
                        best = (out_id, score)
                    elif score > second:
                        second = score
                if best and best[1] >= min_score and best[1] - second >= min_margin:
                    unresolved_pairs.append((ref_id, best[0], best[1]))
            used_out: set[str] = set()
            for ref_id, out_id, score in sorted(
                unresolved_pairs, key=lambda item: (-item[2], item[0], item[1])
            ):
                if ref_id in remaining_ref and out_id in remaining_out and out_id not in used_out:
                    accept(ref_id, out_id, "typed_semantic", score)
                    used_out.add(out_id)

    node_map = {item["reference_id"]: item["output_id"] for item in matches}
    matched_edges: list[dict[str, Any]] = []
    missing_edges: list[dict[str, Any]] = []
    incorrect_edges: list[dict[str, Any]] = []
    extra_edges: list[dict[str, Any]] = []
    consumed_out_edges: set[tuple[str, str, str]] = set()

    ref_edges = sorted(
        reference.edges(keys=True, data=True),
        key=lambda item: (str(item[0]), str(item[2]), str(item[1])),
    )
    for ref_source, ref_target, rel, attrs in ref_edges:
        if ref_source not in node_map or ref_target not in node_map:
            continue
        out_source, out_target = node_map[ref_source], node_map[ref_target]
        descriptor = {
            "reference_source": ref_source,
            "reference_target": ref_target,
            "reference_rel": rel,
            "output_source": out_source,
            "output_target": out_target,
        }
        same_endpoints = sorted(
            [
                (out_source, out_target, key, attrs)
                for key, attrs in (output.get_edge_data(out_source, out_target) or {}).items()
            ],
            key=lambda item: (str(item[2]), canonical_json(item[3].get("attributes", {}))),
        )
        matching_rel = [edge for edge in same_endpoints if edge[2] == rel]
        if matching_rel:
            matched_edges.append({**descriptor, "output_rel": rel})
            consumed_out_edges.add((out_source, out_target, rel))
        elif same_endpoints:
            incorrect_edges.append(
                {**descriptor, "output_rel": same_endpoints[0][2]}
            )
            consumed_out_edges.add(
                (out_source, out_target, same_endpoints[0][2])
            )
        else:
            missing_edges.append(descriptor)

    for out_source, out_target, rel, _attrs in sorted(
        output.edges(keys=True, data=True),
        key=lambda item: (str(item[0]), str(item[2]), str(item[1])),
    ):
        if (out_source, out_target, rel) in consumed_out_edges:
            continue
        if out_source in node_map.values() and out_target in node_map.values():
            extra_edges.append(
                {"output_source": out_source, "output_target": out_target, "output_rel": rel}
            )

    return {
        "alignment_version": "1.0.0",
        "matched_nodes": matches,
        "missing_nodes": [
            {
                "id": node_id,
                "type": ref_nodes[node_id].get("node_type"),
                "canonical_name": ref_nodes[node_id].get("canonical_name"),
                "owner": ref_nodes[node_id].get("owner"),
            }
            for node_id in sorted(remaining_ref)
        ],
        "extra_nodes": [
            {
                "id": node_id,
                "type": out_nodes[node_id].get("node_type"),
                "canonical_name": out_nodes[node_id].get("canonical_name"),
                "owner": out_nodes[node_id].get("owner"),
            }
            for node_id in sorted(remaining_out)
        ],
        "matched_edges": matched_edges,
        "missing_edges": missing_edges,
        "incorrect_edges": incorrect_edges,
        "extra_edges": extra_edges,
        "node_map": node_map,
        "method_counts": {
            method: sum(1 for item in matches if item["method"] == method)
            for method in sorted({item["method"] for item in matches})
        },
    }
