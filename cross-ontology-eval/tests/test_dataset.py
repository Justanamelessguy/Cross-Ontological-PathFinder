"""Dataset tests: full-corpus integrity, pairing and ontology coverage."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from monster_eval.config import RunConfig
from monster_eval.integrity import check_dataset
from monster_eval.loader import load_dataset
from monster_eval.ontology import OntologyValidator
from monster_eval.pairing import build_pairs

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def full_loads(config: RunConfig):
    return load_dataset(config)


def test_entire_dataset_loads_without_error(full_loads) -> None:
    for role, result in full_loads.items():
        assert not result.issues, (role, result.issues[:3])


def test_dataset_counts(full_loads) -> None:
    assert len(full_loads["dnd35"].records) == 419
    assert len(full_loads["dnd35_expanded"].records) == 557
    assert len(full_loads["pf2e_reference"].records) == 4128


def test_integrity_quarantines_name_and_level_conflicts(full_loads) -> None:
    integrity = check_dataset(full_loads)
    codes = {item["code"] for item in integrity["issues"]}
    assert "identity.name_disagreement" in codes
    assert "identity.level_disagreement" in codes
    quarantined = set(integrity["quarantined_reference_ids"])
    assert "creature-799" not in quarantined  # ordinary clean record
    assert quarantined  # known conflicting records are excluded


def test_pairing_uses_best_guess_only(config: RunConfig, full_loads) -> None:
    integrity = check_dataset(full_loads)
    pairing = build_pairs(config, full_loads, integrity)
    assert pairing["policy"] == "best_guess_only"
    assert pairing["mapping_source"].endswith("monster_equivalences_expanded/best_guess.json")
    assert pairing["mapped_entries"] == 514
    assert pairing["status_counts"].get("unevaluable", 0) > 0


def test_ontology_validates_every_reference_graph(config: RunConfig) -> None:
    artifact = config.artifacts_root / "run_5d3b5bd810ba034d/ontology/reference_validation.json"
    if not artifact.exists():
        pytest.skip("full reference validation artifact not present; run selftest first")
    data = json.loads(artifact.read_text())
    assert data["records_validated"] == 4128
    assert data["records_nonconformant"] == 0, data["issues_total"]


def test_no_generated_outputs_is_reported_not_assumed() -> None:
    generated = REPO_ROOT / "monster-data/d20srd"
    assert not any(generated.glob("*.json"))
