"""Integration tests: IR -> graph -> ontology -> alignment -> scoring."""

from __future__ import annotations

from monster_eval.alignment import align_graphs
from monster_eval.graph import build_graph, graph_hash, graph_to_dict
from monster_eval.ontology import OntologyValidator
from monster_eval.similarity import evaluate_pair


def test_ir_has_explicit_presence_and_provenance(sample_ir) -> None:
    assert sample_ir.creature.level.provenance is not None
    assert sample_ir.statistics.armor_class.status in {"present", "absent", "unparsed"}


def test_graph_is_typed_directed_multigraph(sample_graph) -> None:
    document = graph_to_dict(sample_graph)
    assert document["node_count"] == len(document["nodes"])
    assert document["edge_count"] == len(document["edges"])
    assert all("node_type" in node for node in document["nodes"])
    assert all("rel" in edge for edge in document["edges"])


def test_graph_hash_is_stable(sample_graph) -> None:
    assert graph_hash(sample_graph) == graph_hash(build_graph_from_snapshot(sample_graph))


def build_graph_from_snapshot(graph):
    import networkx as nx

    clone = nx.MultiDiGraph()
    for node_id, attrs in graph.nodes(data=True):
        clone.add_node(node_id, **dict(attrs))
    for source, target, key, attrs in graph.edges(keys=True, data=True):
        clone.add_edge(source, target, key=key, **dict(attrs))
    return clone


def test_ontology_validates_reference_graph(config: RunConfig, sample_graph) -> None:
    result = OntologyValidator(config).validate(sample_graph, "sample")
    assert result["valid"], result["issues"][:5]


def test_self_alignment_is_exact(config: RunConfig, sample_graph, sample_ir) -> None:
    alignment = align_graphs(sample_graph, sample_graph, config)
    assert not alignment["missing_nodes"]
    assert not alignment["extra_nodes"]
    assert not alignment["missing_edges"]
    assert not alignment["extra_nodes"]


def test_self_evaluation_scores_are_one(config: RunConfig, sample_graph, sample_ir) -> None:
    scores = evaluate_pair(
        config,
        {"pair_id": "self", "status": "evaluable"},
        sample_graph,
        sample_graph,
        reference_ir=sample_ir,
        output_ir=sample_ir,
    )["scores"]
    assert scores["node_f1"] == 1.0
    assert scores["relationship_f1"] == 1.0
    assert scores["attribute_agreement_rate"] == 1.0
    assert scores["structural_f1"] == 1.0
    assert scores["weighted_semantic_agreement"] == 1.0


def test_unresolved_fields_are_reported_separately(config: RunConfig, sample_graph, sample_ir) -> None:
    evaluation = evaluate_pair(
        config,
        {"pair_id": "self", "status": "evaluable"},
        sample_graph,
        sample_graph,
        reference_ir=sample_ir,
        output_ir=sample_ir,
    )
    assert "unresolved" in evaluation["attribute_agreement"]["status_counts"] or (
        evaluation["attribute_agreement"]["unresolved_rate"] == 0.0
    )
