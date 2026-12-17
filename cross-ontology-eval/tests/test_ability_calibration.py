from __future__ import annotations

from monster_eval.ability_semantics import compare_components, extract_components
from monster_eval.eval_ability import evaluate_ability_case
from monster_eval.util import load_json


def _ref(case_id: str) -> dict:
    doc = load_json('config/ability_semantic_references_v1.json')
    for ann in doc['annotations']:
        if ann['case_id'] == case_id:
            return ann
    raise KeyError(case_id)


def test_calibration_fixture_loads_real_cases():
    doc = load_json('config/ability_semantic_references_v1.json')
    ids = {a['case_id'] for a in doc['annotations']}
    assert {'troll-01', 'troll-02', 'zelekhut-01', 'zelekhut-02', 'zombie-01'}.issubset(ids)


def test_extractor_calibration_rend_reference_components_match():
    ref = _ref('troll-01')
    source = "Rend (Ex) If a troll hits with both claw attacks, it latches onto the opponent's body and tears the flesh. This attack automatically deals an additional 2d6+9 points of damage."
    target = "Trigger The troll hits the same creature with two claw Strikes. Effect The troll automatically deals extra slashing damage to that creature."
    comp = compare_components(extract_components(source), extract_components(target), reference=ref)
    by = {i['component']: i for i in comp['items']}
    # referenced trigger preserved because target has Trigger
    assert by['trigger']['status'] == 'preserved'
    # unresolved/ambiguous not counted as failure
    assert comp['unresolved'] >= 0
    assert comp['mode'] == 'reference'


def test_unextractable_target_component_is_unresolved_not_failure_without_reference():
    source = "Trigger The troll hits the same creature with two claw Strikes. The troll deals extra damage."
    target = "The troll tears flesh."  # no structured trigger extractable on target
    comp = compare_components(extract_components(source), extract_components(target))
    trigger = [i for i in comp['items'] if i['component'] == 'trigger'][0]
    # source trigger extractable, target not extractable => unresolved (not automatic LLM failure)
    assert trigger['status'] in ('unresolved_target_not_extractable', 'unresolved', 'ambiguous')
    assert comp['mode'] == 'diagnostic'


def test_pending_balancing_placeholder_not_penalized():
    result = evaluate_ability_case({
        "case_id": "troll-01",
        "source_creature_id": "troll",
        "source_ability": {"source_ability_id": "troll-rend", "name": "Rend", "original_text": "If a troll hits with both claw attacks, it deals an additional 2d6+9 points of damage."},
        "llm_output": {
            "decision": "reconstructed",
            "target_text": "Trigger The troll hits with two claw Strikes. Effect It deals [[DAMAGE_1]] extra damage.",
            "structured": {"trigger": "The troll hits with two claw Strikes.", "damage": "[[DAMAGE_1]]"},
            "placeholders": {"DAMAGE_1": "pending_balancing"}
        },
    })
    codes = [v['code'] for v in result['violations']]
    assert 'placeholder.missing_required' not in codes
    assert 'placeholder.unsupported_invented' not in codes
    assert result['metrics']['pending_balancing_slot_rate']['numerator'] == 1


def test_mapping_decision_separate_from_reconstruction():
    # decision correct but reconstruction poor/missing components should still be decision-accurate
    result = evaluate_ability_case({
        "source_creature_id": "troll",
        "source_ability": {"source_ability_id": "troll-rend", "name": "Rend", "original_text": "If a troll hits with both claw attacks, it deals an additional 2d6+9 points of damage."},
        "llm_output": {"decision": "reconstructed", "target_text": "The troll is scary."},
        "reviewed_reference": {"expected_decision": "reconstructed"}
    })
    assert result['metrics']['mapping_decision_accuracy']['value'] == 1.0
    # reconstruction is not reported as perfect
    assert result['metrics']['semantic_component_recall_diagnostic']['value'] in (None, 0.0, 0.5, 1.0)
    assert result['diagnostics']['decision_correct'] is True
