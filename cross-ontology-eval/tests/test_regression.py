"""Regression tests: lock known dataset behaviours and design decisions."""

from __future__ import annotations

import json
from pathlib import Path

from monster_eval.config import RunConfig
from monster_eval.loader import adapt_pf2e

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_reference_identity_conflict_is_detected(config: RunConfig) -> None:
    path = REPO_ROOT / "monster_data/pf2e/pf2e_ancient_brass_dragon_144.json"
    with path.open(encoding="utf-8") as handle:
        raw = adapt_pf2e(path, json.load(handle))
    assert raw.identity["top_name"] != raw.identity["nested_name"]


def test_level_conflict_record_is_detected(config: RunConfig) -> None:
    path = REPO_ROOT / "monster_data/pf2e/pf2e_marilith_103.json"
    with path.open(encoding="utf-8") as handle:
        raw = adapt_pf2e(path, json.load(handle))
    assert str(raw.identity["search_document_level"]) != str(raw.identity["nested_level"])


def test_dnd35_is_provenance_only(sample_ir) -> None:
    assert sample_ir.source_system == "pf2e_reference"
    assert sample_ir.creature.source_system == "pf2e_reference"


def test_ontology_and_similarity_are_separate(config: RunConfig, sample_graph) -> None:
    from monster_eval.ontology import OntologyValidator
    from monster_eval.similarity import evaluate_pair

    validation = OntologyValidator(config).validate(sample_graph, "x")
    evaluation = evaluate_pair(config, {"pair_id": "x", "status": "evaluable"}, sample_graph, sample_graph)
    assert validation["valid"]
    assert "scores" in evaluation
    assert "ontology_conformance" in evaluation  # reported, not folded into the score


def test_unmapped_and_quarantined_pairs_are_not_scored() -> None:
    artifact = REPO_ROOT / "artifacts/run_5d3b5bd810ba034d/pairing.json"
    if not artifact.exists():
        return
    pairing = json.loads(artifact.read_text())
    unevaluable = {p["pair_id"] for p in pairing["pairs"] if not p["status"].startswith("evaluable")}
    evaluated = set(pairing["evaluable_pair_ids"])
    assert not (unevaluable & evaluated)


def test_versions_are_recorded(config: RunConfig) -> None:
    versions = config.versions
    for key in ("code", "eval_config", "ir_schema", "graph_schema", "ontology", "aliases"):
        assert versions[key] != "unknown"
    # Core hashes must always be present; additional versioned rule/spec hashes are allowed.
    for key in ("eval_config_sha256", "ontology_sha256", "aliases_sha256"):
        assert key in config.version_hashes
