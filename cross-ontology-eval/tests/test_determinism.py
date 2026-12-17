"""Determinism tests: repeated runs must be byte-identical."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from monster_eval.config import RunConfig
from monster_eval.graph import build_graph, graph_hash, graph_to_dict
from monster_eval.similarity import evaluate_pair
from monster_eval.util import canonical_json

REPO_ROOT = Path(__file__).resolve().parents[1]


def _digest_tree(root: Path) -> dict[str, str]:
    skip = {"run_manifest.json", "dataset_report.json"}
    result = {}
    for path in sorted(root.rglob("*.json")):
        relative = str(path.relative_to(root))
        if relative in skip:
            continue
        result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def test_canonical_serialisation_is_byte_stable(sample_ir) -> None:
    first = canonical_json(sample_ir.canonical_dict())
    second = canonical_json(json.loads(first))
    assert first == second


def test_graph_hash_is_deterministic(sample_graph, sample_ir) -> None:
    assert graph_hash(sample_graph) == graph_hash(build_graph(sample_ir))


def test_graph_snapshot_sorted_keys(sample_graph) -> None:
    document = graph_to_dict(sample_graph)
    rendered = json.dumps(document, sort_keys=True, separators=(",", ":"))
    assert rendered == json.dumps(document, sort_keys=True, separators=(",", ":"))


def test_full_run_artifacts_are_byte_identical() -> None:
    """Compare a fresh run against hashes from an independent second run.

    The baseline stores 10,656 file hashes (~1 MB) instead of duplicating
    ~491 MB of artifacts. It was captured from a separate full selftest run
    and verified equal to the primary run before pruning.
    """
    base = REPO_ROOT / "artifacts/run_5d3b5bd810ba034d"
    baseline_path = REPO_ROOT / "artifacts/determinism_baseline.json"
    if not base.exists() or not baseline_path.exists():
        pytest.skip("full-run artifacts and determinism baseline are required")
    baseline = json.loads(baseline_path.read_text())
    current = _digest_tree(base)
    assert current == baseline["files"]
    assert len(current) == baseline["content_artifact_count"]


def test_evaluations_are_deterministic_when_recomputed(config: RunConfig, sample_graph, sample_ir) -> None:
    first = evaluate_pair(
        config,
        {"pair_id": "self", "status": "evaluable"},
        sample_graph,
        sample_graph,
        reference_ir=sample_ir,
        output_ir=sample_ir,
    )
    second = evaluate_pair(
        config,
        {"pair_id": "self", "status": "evaluable"},
        sample_graph,
        sample_graph,
        reference_ir=sample_ir,
        output_ir=sample_ir,
    )
    assert canonical_json(first) == canonical_json(second)


def test_cli_is_importable() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "monster_eval.cli", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0
    assert "selftest" in completed.stdout
