from __future__ import annotations

from monster_eval.attribute_mapping import deterministic_rule
from monster_eval.eval_ability import evaluate_ability_case
from monster_eval.eval_attribute import evaluate_attribute_case
from monster_eval.ids import ability_id, component_id


def test_component_id_is_deterministic() -> None:
    a = component_id("dnd35:aboleth", "stat_block.Speed.land", "10 ft.")
    b = component_id("dnd35:aboleth", "stat_block.Speed.land", "10 ft.")
    c = component_id("dnd35:aboleth", "stat_block.Speed.swim", "60 ft.")
    assert a == b
    assert a != c


def test_ability_id_is_deterministic() -> None:
    a = ability_id("dnd35:aboleth", "Slime", "slime text")
    b = ability_id("dnd35:aboleth", "Slime", "slime text")
    assert a == b


def test_attribute_eval_missing_source_id_is_invalid() -> None:
    result = evaluate_attribute_case({"prediction": {"category": 1}})
    assert result["status"] == "invalid_input"
    assert any(v["code"] == "input.missing_source_creature_id" for v in result["violations"])


def test_attribute_category2_rule_recalculation() -> None:
    result = evaluate_attribute_case({
        "source_creature_id": "dnd35:aboleth",
        "mapping_spec_component_id": "C2.ability_mods",
        "source_component": {"field_path": "Abilities.Str", "component": "ability_scores", "score": 18},
        "prediction": {"category": 2, "target_attribute": "statistics.str", "outcome": "transformed", "value": 4},
    })
    assert result["metrics"]["category_accuracy"]["value"] == 1.0
    assert result["metrics"]["outcome_accuracy"]["value"] == 1.0
    assert not any(v["code"] == "cat2.value_mismatch" for v in result["violations"])


def test_attribute_category2_wrong_value_detected() -> None:
    result = evaluate_attribute_case({
        "source_creature_id": "dnd35:aboleth",
        "mapping_spec_component_id": "C2.ability_mods",
        "source_component": {"field_path": "Abilities.Str", "component": "ability_scores", "score": 18},
        "prediction": {"category": 2, "target_attribute": "statistics.str", "outcome": "transformed", "value": 5},
    })
    assert any(v["code"] == "cat2.value_mismatch" for v in result["violations"])


def test_category3_without_review_is_unresolved() -> None:
    result = evaluate_attribute_case({
        "source_creature_id": "dnd35:aboleth",
        "mapping_spec_component_id": "C3.special_abilities",
        "source_component": {"field_path": "Special Attacks.Slime", "component": "unique_ability", "value": "slime"},
        "prediction": {"category": 3, "target_attribute": "PF2e abilities/actions/spells/traits", "outcome": "reconstructed"},
    })
    assert any(u["kind"] == "semantic_preservation" for u in result["unresolved_cases"])


def test_ability_eval_missing_source_id_invalid() -> None:
    result = evaluate_ability_case({"source_ability": {"name": "Slime", "original_text": "x"}})
    assert result["status"] == "invalid_input"


def test_ability_eval_unmappable_not_scored_as_failure() -> None:
    result = evaluate_ability_case({
        "source_creature_id": "dnd35:aboleth",
        "source_ability": {"name": "Telepathy", "original_text": "The creature can communicate telepathically."},
        "llm_output": {"decision": "unmappable", "target_text": ""},
        "reviewed_reference": {"expected_decision": "unmappable"},
    })
    assert result["metrics"]["mapping_decision_accuracy"]["value"] == 1.0
    assert result["metrics"]["functional_preservation_diagnostic"]["denominator"] == 0 or result["component_results"][0]["preservation_status"] == "not_applicable_unmappable"


def test_ability_eval_placeholder_invented_flagged() -> None:
    result = evaluate_ability_case({
        "source_creature_id": "dnd35:aboleth",
        "source_ability": {"name": "Slime", "original_text": "Fortitude DC 19; frequency 1/round."},
        "llm_output": {
            "decision": "reconstructed",
            "target_text": "The target must attempt a DC 19 Fortitude save.",
            "structured": {"save": {"dc": 19, "kind": "Fortitude"}},
            "placeholders": {"damage": "unsupported_invented"}
        },
    })
    assert any(v["code"] == "placeholder.unsupported_invented" for v in result["violations"])


def test_deterministic_rule_alignment_normalizes_qualifier() -> None:
    out = deterministic_rule("ALIGN_9GRID", {"value": "Usually lawful evil"})
    assert out["status"] == "ok"
    assert out["value"] == "LE"
