import json

from export_for_eval import build_case


def test_build_case_maps_pending_and_ids():
    record = {
        "run_id": "20260101T000000Z",
        "label": "baseline",
        "variant": "baseline",
        "case_id": "troll-01",
        "source_creature_id": "troll",
        "target_creature_id": "",
        "source_ability_id": "troll-rend",
        "mapping_category": "3",
        "split": "dev",
        "status": "ok",
        "result": {
            "status": "mapped",
            "ability": {
                "name": "Rend",
                "action_type": "one-action",
                "traits": ["attack"],
                "frequency": "",
                "requirements": "",
                "trigger": "Hit with both claw attacks",
                "effect": "Deals [[DAMAGE_1]] damage.",
                "saving_throw": "",
                "slots": [{"id": "DAMAGE_1", "kind": "damage", "damage_type": "slashing", "hint": "about one claw strike", "meaning": "extra damage", "resolution_status": "pending", "required": True}],
                "mechanics": {"targets": "one creature", "range": "", "area": "", "save_outcomes": {"critical_success": "", "success": "", "failure": "", "critical_failure": ""}, "conditions": [], "damage_effects": [{"placeholder": "[[DAMAGE_1]]", "damage_type": "slashing", "when": "on hit"}], "immunities_exceptions": "", "restrictions": ""},
            },
            "preserved_function": "Deals extra damage after two claw hits.",
            "unmappable_reason": "",
        },
        "model": "llama3.1:8b",
        "digest": "abc",
        "prompt_hash": "p",
        "schema_hash": "s",
        "eval_hash": "e",
        "config": {},
        "library": {},
        "context_meta": {},
        "extract_flags": [],
        "attempts": [{"errors": [], "warnings": ["w"]}],
    }
    case = {
        "case_id": "troll-01",
        "monster_id": "troll",
        "source_creature_id": "troll",
        "target_creature_id": "",
        "source_ability_id": "troll-rend",
        "mapping_category": "3",
        "source_attribute": "Special Attacks",
        "source_value": "Rend 2d6+9",
        "description": "Rend (Ex) If a troll hits with both claw attacks, it latches onto the opponent's body and tears the flesh.",
        "stat_block_fields": {},
    }
    out = build_case(record, case)
    assert out["llm_output"]["decision"] == "reconstructed"
    assert out["llm_output"]["placeholders"]["DAMAGE_1"] == "pending_balancing"
    assert out["source_ability"]["original_text"].startswith("Source attribute:")
    assert out["metadata"]["graph_links"]["source_ability_id"] == "troll-rend"
    assert out["llm_output"]["structured"]["action_cost"] == "one-action"
