"""Pathfinder 2e ontology validation (stage 6), separate from reference similarity."""

from __future__ import annotations

from typing import Any

import networkx as nx

from .config import RunConfig
from .util import sha256_file


class OntologyValidator:
    def __init__(self, config: RunConfig) -> None:
        self.document = config.ontology_document
        self.node_types = set(self.document["node_types"])
        self.edge_types = set(self.document["edge_types"])
        self.allowed = {
            (source, rel, target)
            for source, rel, target in self.document["allowed_edges"]
        }
        self.required = self.document["required_attributes"]
        self.ranges = self.document.get("value_ranges", {})
        self.valid_statuses = set(self.document["valid_parse_statuses"])
        self.version = str(self.document.get("ontology_version", "unknown"))
        self.version_hash = sha256_file(config.ontology_path)

    def validate(self, graph: nx.MultiDiGraph, label: str = "graph") -> dict[str, Any]:
        issues: list[dict[str, Any]] = []

        def issue(code: str, message: str, **context: Any) -> None:
            issues.append({"code": code, "message": message, "context": context})

        for node_id, attrs in graph.nodes(data=True):
            node_type = attrs.get("node_type")
            if node_type not in self.node_types:
                issue("ontology.unknown_node_type", "unknown node type", node_id=node_id, node_type=node_type)
                continue
            for attr in self.required.get(node_type, []):
                if attr not in attrs:
                    issue(
                        "ontology.missing_required_attribute",
                        "required node attribute is missing",
                        node_id=node_id, node_type=node_type, attribute=attr,
                    )
            parse_status = attrs.get("parse_status")
            if parse_status not in self.valid_statuses:
                issue(
                    "ontology.invalid_parse_status",
                    "parse status is not in the ontology's allowed set",
                    node_id=node_id, parse_status=parse_status,
                )
            for attribute, (low, high) in self.ranges.items():
                value = attrs.get(attribute)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    if value < low or value > high:
                        issue(
                            "ontology.value_out_of_range",
                            "numeric attribute outside the configured plausible range",
                            node_id=node_id, attribute=attribute, value=value,
                        )

        for source, target, key, attrs in graph.edges(data=True, keys=True):
            rel = attrs.get("rel", key)
            source_type = graph.nodes[source].get("node_type")
            target_type = graph.nodes[target].get("node_type")
            if rel not in self.edge_types:
                issue("ontology.unknown_relationship", "unknown relationship type", rel=rel, source=source, target=target)
            if (source_type, rel, target_type) not in self.allowed:
                issue(
                    "ontology.disallowed_structure",
                    "relationship is not allowed for these node types",
                    source_type=source_type, rel=rel, target_type=target_type,
                    source=source, target=target,
                )

        return {
            "label": label,
            "valid": not issues,
            "issue_count": len(issues),
            "issues": issues,
            "node_count": graph.number_of_nodes(),
            "edge_count": graph.number_of_edges(),
            "ontology_version": self.version,
            "ontology_sha256": self.version_hash,
            "graph_snapshot": {
                "node_count": graph.number_of_nodes(),
                "edge_count": graph.number_of_edges(),
            }
            if not issues
            else None,
        }

    def validate_many(self, graphs: dict[str, nx.MultiDiGraph]) -> dict[str, Any]:
        results = {
            key: self.validate(graph, label=key) for key, graph in sorted(graphs.items())
        }
        return {
            "ontology_version": self.version,
            "ontology_sha256": self.version_hash,
            "records_validated": len(results),
            "records_conformant": sum(1 for item in results.values() if item["valid"]),
            "records_nonconformant": sum(1 for item in results.values() if not item["valid"]),
            "issues_total": sum(item["issue_count"] for item in results.values()),
            "results": results,
        }
