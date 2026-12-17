from __future__ import annotations

from monster_eval.eval_ability import evaluate_ability_case


BASE = {
    "case_id": "troll-01",
    "source_creature_id": "troll",
    "source_ability": {"source_ability_id": "troll-rend", "name": "Rend", "original_text": "If a troll hits with both claw attacks, it latches onto the opponent's body and tears the flesh. This attack automatically deals an additional 2d6+9 points of damage."},
    "llm_output": {
        "decision": "reconstructed",
        "target_name": "Rend",
        "target_text": "Trigger The troll hits the same creature with two claw Strikes. Effect The troll deals extra slashing damage.",
        "structured": {"action_cost": "one-action", "trigger": "The troll hits the same creature with two claw Strikes.", "target": "the same creature"},
        "placeholders": {"DAMAGE_1": "pending_balancing"}
    },
    "reviewed_reference": {"expected_decision": "reconstructed"}
}


def test_mutation_invalid_action_cost_detected():
    case = dict(BASE)
    case['llm_output'] = dict(BASE['llm_output'])
    case['llm_output']['structured'] = dict(BASE['llm_output']['structured'])
    case['llm_output']['structured']['action_cost'] = 'banana'
    result = evaluate_ability_case(case)
    assert result['metrics']['encoded_pf2e_rule_validity_scoped']['value'] == 0.0
    assert any(v['code'] == 'rules.invalid_action_cost' for v in result['violations'])


def test_mutation_unsupported_invented_placeholder_detected():
    case = dict(BASE)
    case['llm_output'] = dict(BASE['llm_output'])
    case['llm_output']['placeholders'] = {'DAMAGE_1': 'unsupported_invented'}
    result = evaluate_ability_case(case)
    assert any(v['code'] == 'placeholder.unsupported_invented' for v in result['violations'])


def test_mutation_decision_mismatch_detected_separately():
    case = dict(BASE)
    case['llm_output'] = dict(BASE['llm_output'])
    case['llm_output']['decision'] = 'unmappable'
    case['llm_output']['target_text'] = ''
    result = evaluate_ability_case(case)
    assert result['metrics']['mapping_decision_accuracy']['value'] == 0.0
    # structural schema is still fine
    assert result['metrics']['schema_validity']['value'] == 1.0


def test_mutation_missing_required_placeholder_detected():
    case = dict(BASE)
    case['llm_output'] = dict(BASE['llm_output'])
    case['llm_output']['placeholders'] = {'DAMAGE_1': 'missing_required'}
    result = evaluate_ability_case(case)
    assert any(v['code'] == 'placeholder.missing_required' for v in result['violations'])


def test_control_pending_balancing_not_flagged():
    result = evaluate_ability_case(BASE)
    codes = [v['code'] for v in result['violations']]
    assert 'placeholder.missing_required' not in codes
    assert 'placeholder.unsupported_invented' not in codes
    assert result['metrics']['pending_balancing_slot_rate']['numerator'] == 1
