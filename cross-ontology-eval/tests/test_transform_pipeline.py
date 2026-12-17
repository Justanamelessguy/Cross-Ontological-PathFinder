"""Tests for the end-to-end attribute transformation pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from monster_eval.classify import classify_components, partition_components
from monster_eval.config import RunConfig
from monster_eval.graph import build_graph, graph_hash, graph_to_dict
from monster_eval.llm_bridge import build_llm_case, run_cat3_case
from monster_eval.similarity import evaluate_pair
from monster_eval.source_extract import extract_components
from monster_eval.transform_cat1 import transform_cat1
from monster_eval.transform_cat2 import transform_cat2
from monster_eval.transform_contract import TransformationResult
from monster_eval.transform_pipeline import (
    _read_dnd_record,
    resolve_single_pair,
    run_transform_for_creature,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "monster_data" / "dnd35_expanded" / "dnd35_troll.json"
TYPE_SOURCE = REPO_ROOT / "monster_data" / "dnd35_expanded" / "dnd35_black_dragon.json"
TARGET_ID = "creature-395"


def components(config: RunConfig):
    source = _read_dnd_record(SOURCE)
    comps, failures = extract_components(
        source, source_creature_id="dnd35_troll", source_file=str(SOURCE)
    )
    classified = classify_components(comps, config)
    return source, classified, partition_components(classified), failures


def test_partitioning_and_compound_decomposition(config: RunConfig) -> None:
    source, classified, partitions, failures = components(config)
    names = [(c["source_attribute"], c["source_component_name"]) for c in classified]
    assert ("Size/Type", "size") in names
    assert ("Size/Type|Type", "shared_type_label") in names
    assert ("Saves", "saves") in names
    assert {"category_1", "category_2", "category_3", "unclassified"} <= set(partitions)
    assert failures == []
    assert all(c["source_component_id"].startswith("cmp:") for c in classified)
    assert all(c["source_field_path"] for c in classified)
    assert all(c["source_value"] is not None or c["source_text"] is not None for c in classified)


def test_cat1_deterministic_mapping(config: RunConfig) -> None:
    _, _, partitions, _ = components(config)
    size = next(c for c in partitions["category_1"] if c["source_component_name"] == "size")
    result = transform_cat1(size, run_id="r1", target_creature_id="creature-1")
    assert result.status.value == "ok"
    assert result.outcome.value == "transferred"
    assert result.targets[0].value == "Large"
    assert result.targets[0].target_creature_id == "creature-1"
    assert result.targets[0].target_component_id.startswith("tgt:")
    again = transform_cat1(size, run_id="r1", target_creature_id="creature-1")
    assert result.model_dump(mode="json") == again.model_dump(mode="json")


def test_cat2_rule_success_and_unresolved(config: RunConfig) -> None:
    _, _, partitions, _ = components(config)
    cr = next(c for c in partitions["category_2"] if c["source_component_name"] == "cr")
    ok = transform_cat2(cr, run_id="r2", target_creature_id="creature-1")
    assert ok.status.value == "ok"
    assert ok.rule_id == "CR_TO_LEVEL"
    assert ok.targets[0].value_status.value == "inferred"

    hp = next(c for c in partitions["category_2"] if c["source_component_name"] == "hd_or_hp")
    unresolved = transform_cat2(hp, run_id="r2", target_creature_id="creature-1")
    assert unresolved.status.value == "unresolved"
    assert unresolved.targets == []
    assert "rule_not_implemented" in unresolved.unresolved_reason
    assert unresolved.rule_id == "HD_HP_TO_PF2E_HP"


mock_parsed = {
    "status": "mapped",
    "ability": {
        "name": "[MONSTER] Rend",
        "action_type": "one-action",
        "traits": [],
        "frequency": "",
        "requirements": "",
        "trigger": "",
        "effect": "Make two strikes against [[DC_1]].",
        "saving_throw": "",
        "slots": [{"id": "DC_1", "resolution_status": "pending"}],
        "mechanics": {},
    },
    "preserved_function": "tear apart a foe",
    "unmappable_reason": "",
}


def mock_call(messages, schema, cfg, model=None):
    serialized = json.dumps(messages, ensure_ascii=False)
    return {
        "status": "ok",
        "parsed": mock_parsed,
        "attempts": [{
            "try": 1,
            "result": {
                "raw": json.dumps(mock_parsed),
                "model": "mock-model",
                "digest": "sha256:mock",
                "ollama_version": "mock",
                "options": {},
                "seconds": 0,
                "prompt_tokens": 1,
                "output_tokens": 1,
                "done_reason": "stop",
            },
            "errors": [],
            "warnings": [],
        }],
        "_messages": serialized,
    }


def test_cat3_anonymization_and_identity_preservation(config: RunConfig) -> None:
    _, _, partitions, _ = components(config)
    ability = next(
        c for c in partitions["category_3"]
        if c["source_component_name"] == "special_ability_named"
    )
    source = dict(ability)
    source["target_creature_id"] = TARGET_ID
    source["stat_block_context"] = {"Size/Type": ["Large Giant"]}
    source["description"] = "The Troll lurks here."
    captured = {}

    def call(messages, schema, cfg, model=None):
        captured["messages"] = messages
        return mock_call(messages, schema, cfg, model)

    result = run_cat3_case(
        source,
        run_id="r3",
        target_creature_id=TARGET_ID,
        llm_cfg={"pipeline": {"strategy": "zero_shot", "max_tries": 0}},
        schema={},
        call_model_fn=call,
    )
    assert result.status.value == "ok"
    assert result.source.source_creature_id == "dnd35_troll"
    assert result.targets[0].target_creature_id == TARGET_ID
    placeholder = result.targets[0].placeholders["DC_1"]
    assert str(getattr(placeholder, "value", placeholder)) == "pending_balancing"
    prompt = json.dumps(captured["messages"], ensure_ascii=False).lower()
    for forbidden in ("dnd35_troll", TARGET_ID, "target_creature_id", "source_ability_id", "mapping_category", "the troll lurks"):
        assert forbidden not in prompt
    assert "[monster]" in prompt


def test_full_integration_with_mock_llm(config: RunConfig, tmp_path: Path) -> None:
    captured = {}

    def call(messages, schema, cfg, model=None):
        captured["messages"] = messages
        return mock_call(messages, schema, cfg, model)

    out = run_transform_for_creature(
        source_path=SOURCE,
        target_path=REPO_ROOT / "monster_data" / "pf2e" / "pf2e_troll_395.json",
        source_creature_id="dnd35_troll",
        target_creature_id=TARGET_ID,
        config=config,
        run_id="integration",
        llm_mode="live",
        llm_call_fn=call,
    )
    statuses = {r["classification"].get("mapping_category"): r["status"] for r in out["results"]}
    assert "ok" in statuses.values()  # Cat1/Cat2
    assert any(
        r["classification"].get("mapping_category") == 3 and r["status"] == "ok"
        for r in out["results"]
    )
    assert any(
        r["classification"].get("mapping_category") == 3
        and r["status"] in {"unresolved", "unmappable", "skipped"}
        for r in out["results"]
    )
    assert out["manifest"]["result_count"] == len(out["results"])
    assert out["manifest"]["generated_graph_hash"]
    assert out["reference_eval"]["comparison"]["scores"]
    prompt = json.dumps(captured["messages"], ensure_ascii=False).lower()
    assert TARGET_ID not in prompt
    assert "dnd35_troll" not in prompt

    # Deterministic repeat with the same mock behaves identically.
    out2 = run_transform_for_creature(
        source_path=SOURCE,
        target_path=REPO_ROOT / "monster_data" / "pf2e" / "pf2e_troll_395.json",
        source_creature_id="dnd35_troll",
        target_creature_id=TARGET_ID,
        config=config,
        run_id="integration",
        llm_mode="live",
        llm_call_fn=mock_call,
    )
    assert out["manifest"]["generated_graph_hash"] == out2["manifest"]["generated_graph_hash"]
    assert out["manifest"]["config_hashes"] == out2["manifest"]["config_hashes"]


def test_explicit_pair_resolution(config: RunConfig) -> None:
    source, target, target_id = resolve_single_pair(
        config, source_id="dnd35_troll", target_id=TARGET_ID
    )
    assert target_id == TARGET_ID
    assert source.exists() and target.exists()
    assert source.parent.name == "dnd35_expanded"
    with pytest.raises(ValueError):
        resolve_single_pair(config, source_id="dnd35_troll", target_id="creature-does-not-exist")


def test_standalone_type_field_is_extracted(config: RunConfig) -> None:
    source = _read_dnd_record(TYPE_SOURCE)
    comps, failures = extract_components(source, source_creature_id="dnd35_black_dragon", source_file=str(TYPE_SOURCE))
    classified = classify_components(comps, config)
    names = [(c["source_attribute"], c["source_component_name"]) for c in classified]
    assert ("Type", "shared_type_label") in names
    assert ("Type", "shared_subtype_label") in names
    assert failures == []
    type_comp = next(c for c in classified if c["source_component_name"] == "shared_type_label" and c["source_attribute"] == "Type")
    assert type_comp["classification"]["mapping_spec_component_id"] == "C1.type_label"


def test_bab_grapple_is_split_by_semantics(config: RunConfig) -> None:
    _, classified, _, _ = components(config)
    by_name = {c["source_component_name"]: c for c in classified}
    assert by_name["bab"]["classification"]["mapping_spec_component_id"] == "C2.attack_mods"
    assert by_name["grapple"]["classification"]["mapping_spec_component_id"] == "C3.bab_grapple"
    assert by_name["grapple"]["classification"]["expects_llm"] is True
    assert by_name["bab_grapple_raw"]["classification"]["expects_llm"] is False


def test_raw_and_description_components_are_not_llm_eligible(config: RunConfig) -> None:
    _, classified, _, _ = components(config)
    ineligible = [
        c for c in classified
        if c["source_component_name"] in {"special_abilities_raw", "description_text"}
    ]
    assert ineligible
    assert all(c["classification"]["expects_llm"] is False for c in ineligible)


def test_negative_prompt_boundary_blocks_identity_and_reference_info(config: RunConfig) -> None:
    _, _, partitions, _ = components(config)
    ability = next(
        c for c in partitions["category_3"]
        if c["source_component_name"] == "special_ability_named"
    )
    source = dict(ability)
    source.update({
        "source_value": "Troll Rend",
        "source_text": "Troll Rend",
        "target_creature_id": TARGET_ID,
        "target_creature_name": "Troll",
        "reference_graph": {"nodes": ["gold-ability"]},
        "reference_ir": {"gold": True},
        "description": "The Troll lurks here.",
        "stat_block_context": {"Size/Type": ["Large Giant"]},
    })
    captured = {}

    def call(messages, schema, cfg, model=None):
        captured["messages"] = messages
        return mock_call(messages, schema, cfg, model)

    result = run_cat3_case(
        source,
        run_id="negative",
        target_creature_id=TARGET_ID,
        llm_cfg={"pipeline": {"strategy": "zero_shot", "max_tries": 0}},
        schema={},
        call_model_fn=call,
    )
    prompt = json.dumps(captured["messages"], ensure_ascii=False).lower()
    for forbidden in (
        "troll", "dnd35_troll", TARGET_ID, "target_creature_id",
        "target_creature_name", "reference_graph", "reference_ir",
        "the troll lurks",
    ):
        assert forbidden not in prompt
    assert "[monster]" in prompt
    assert result.source.source_creature_id == "dnd35_troll"
    assert result.targets[0].target_creature_id == TARGET_ID


def test_unknown_source_fields_have_explicit_disposition(config: RunConfig) -> None:
    payload = {
        "name": "Probe",
        "description": "",
        "list_fields": {"Future Field": ["mystery value"]},
    }
    comps, failures = extract_components(payload, source_creature_id="probe", source_file="probe.json")
    classified = classify_components(comps, config)
    unknown = next(c for c in classified if c["source_component_name"] == "unhandled_source_field")
    assert unknown["classification"]["classification_status"] == "unclassified"
    assert failures == []


def test_reviewed_source_record_keeps_cr_and_alignment_resolvable(config: RunConfig) -> None:
    out = run_transform_for_creature(
        source_path=SOURCE,
        target_path=None,
        source_creature_id="dnd35_troll",
        target_creature_id=None,
        config=config,
        run_id="source-record",
        llm_mode="off",
    )
    statuses = {
        r["source"]["source_component_name"]: r
        for r in out["results"]
        if r["classification"].get("mapping_category") in (1, 2)
    }
    assert statuses["alignment"]["status"] == "ok"
    assert statuses["alignment"]["targets"][0]["value"] == "CE"
    assert statuses["cr"]["status"] == "ok"
    assert statuses["cr"]["targets"][0]["value"] == 5
    assert statuses["movement_rate"]["status"] == "ok"
    assert statuses["movement_rate"]["targets"][0]["value"] == 30
    traits = {n["canonical_name"] for n in out["generated_graph"]["nodes"] if n["node_type"] == "Trait"}
    assert {"ce", "large", "giant"} <= traits


def test_no_duplicate_speed_nodes_and_no_default_rarity(config: RunConfig) -> None:
    out = run_transform_for_creature(
        source_path=SOURCE,
        target_path=None,
        source_creature_id="dnd35_troll",
        target_creature_id=None,
        config=config,
        run_id="merge-check",
        llm_mode="off",
    )
    speeds = [
        n for n in out["generated_graph"]["nodes"]
        if n["node_type"] == "Statistic" and n.get("statistic_type") == "speed"
    ]
    assert len(speeds) == 1
    assert out["generated_ir"]["creature"]["rarity"]["status"] == "unknown"


def test_unresolved_components_are_not_absent(config: RunConfig) -> None:
    out = run_transform_for_creature(
        source_path=SOURCE,
        target_path=None,
        source_creature_id="dnd35_troll",
        target_creature_id=None,
        config=config,
        run_id="no-ref",
        llm_mode="off",
    )
    ir_doc = out["generated_ir"]
    assert ir_doc["extraction"]["unresolved_count"] > 0
    reasons = " ".join(u["reason"] for u in ir_doc["unresolved_text"])
    assert "insufficient_source_information:rule_not_implemented" in reasons
    assert out["reference_eval"] is None
    assert all(r["status"] != "ok" for r in out["results"] if not r["targets"])
