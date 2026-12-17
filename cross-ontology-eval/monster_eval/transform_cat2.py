"""Deterministic Category 2 rule-based transformations.

Only explicitly implemented rules produce mapped values. Missing/unimplemented
rules return unresolved results with rule IDs and reasons.
"""

from __future__ import annotations

import re
from typing import Any

from .attribute_mapping import deterministic_rule
from .contracts import MappingOutcome
from .ids import stable_case_id
from .transform_contract import (
    Classification,
    PresenceStatus,
    SourceComponent,
    TargetValue,
    TransformationResult,
    TransformStatus,
    result_id,
    target_component_id,
)
from .util import canonical_term


def _base(source: dict[str, Any], run_id: str) -> dict[str, Any]:
    cls = source.get("classification") or {}
    return {
        "result_id": result_id(run_id, source["source_component_id"], cls.get("mapping_spec_component_id")),
        "transformation_run_id": run_id,
        "transformation_case_id": stable_case_id("cat2", {"run": run_id, "source_component_id": source["source_component_id"], "spec": cls.get("mapping_spec_component_id")}),
        "source": SourceComponent(**{k: source[k] for k in SourceComponent.model_fields if k in source}).model_dump(),
        "classification": Classification(**cls).model_dump(),
        "transformation_method": "rule_based",
        "rule_id": cls.get("transform_rule_id"),
        "original_source_value": source.get("source_value"),
        "provenance": {"source_file": source.get("source_file"), "source_field_path": source.get("source_field_path")},
    }


def _parse_int(text: str) -> int | None:
    m = re.search(r"[-+]?\d+", text or "")
    return int(m.group(0)) if m else None


def _parse_saves(text: str) -> dict[str, int | None]:
    out = {"fortitude": None, "reflex": None, "will": None}
    for key, label in (("fortitude","Fort"), ("reflex","Ref"), ("will","Will")):
        m = re.search(rf"{label}\s*([+-]?\d+)", text or "", re.I)
        if m:
            out[key] = int(m.group(1))
    return out


def _parse_abilities(text: str) -> dict[str, int | None]:
    keys = ["str","dex","con","int","wis","cha"]
    out = {k: None for k in keys}
    for k in keys:
        m = re.search(rf"{k}\s*(\d+)", text or "", re.I)
        if m:
            out[k] = int(m.group(1))
    return out


def _parse_speed_value(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        parsed = dict(raw)
        # source_extract emits structured movement components as
        # {mode, feet, raw} without a status field.
        if parsed.get("status") is None and isinstance(parsed.get("feet"), int):
            parsed["status"] = "ok"
            parsed.setdefault("mode", "land")
        return parsed
    text = str(raw or "")
    m = re.match(r"^(?:(\w+)\s+)?(\d+)\s*ft", text.strip(), re.I)
    if not m:
        return {"status":"unresolved","reason":"unparsed_speed"}
    mode = (m.group(1) or "land").lower()
    feet = int(m.group(2))
    return {"status":"ok","mode":mode,"feet":feet}


def transform_cat2(source: dict[str, Any], *, run_id: str, target_creature_id: str | None) -> TransformationResult:
    spec = (source.get("classification") or {}).get("mapping_spec_component_id")
    rule_id = (source.get("classification") or {}).get("transform_rule_id")
    value = source.get("source_value")
    base = _base(source, run_id)

    def unresolved(reason: str, rule_result: dict[str, Any] | None = None) -> TransformationResult:
        # base already includes the spec rule_id; validation records the rule result.
        return TransformationResult(**base, outcome=MappingOutcome.INSUFFICIENT_SOURCE_INFORMATION, status=TransformStatus.UNRESOLVED, targets=[], unresolved_reason=reason, validation={"status":"unresolved","issues":[reason],"rule_result":rule_result})

    def ok_multi(targets: list[TargetValue], rule_result: dict[str, Any]) -> TransformationResult:
        return TransformationResult(**base, outcome=MappingOutcome.TRANSFORMED, status=TransformStatus.OK, targets=targets, validation={"status":"ok","issues":[],"rule_result":rule_result})

    # Implemented explicit rules
    if rule_id == "ALIGN_9GRID":
        rr = deterministic_rule(rule_id, {"value": value})
        if rr.get("status") != "ok":
            return unresolved(rr.get("reason","alignment_rule_unresolved"), rr)
        tgt = TargetValue(target_creature_id=target_creature_id, target_component_id=target_component_id(source["source_component_id"], "creature.alignment"), target_field_path="creature.alignment", target_node_type="Creature", target_attribute="alignment", value=rr["value"], value_status=PresenceStatus.PRESENT)
        return ok_multi([tgt], rr)

    if rule_id == "SPEED_MODE_NAME":
        rr = deterministic_rule(rule_id, {"value": value, "mode": value})
        if rr.get("status") != "ok":
            return unresolved(rr.get("reason","speed_mode_rule_unresolved"), rr)
        mode = rr.get("mode") or canonical_term(str(value))
        path = f"statistics.speeds.{canonical_term(str(rr['value']))}.{mode}"
        tgt = TargetValue(target_creature_id=target_creature_id, target_component_id=target_component_id(source["source_component_id"], path), target_field_path=path, target_node_type="Statistic", target_attribute="speed_mode", value=rr["value"], value_status=PresenceStatus.PRESENT)
        return ok_multi([tgt], rr)

    if rule_id == "CR_TO_LEVEL":
        rr = deterministic_rule(rule_id, {"cr": value})
        if rr.get("status") != "ok":
            return unresolved(rr.get("reason","cr_rule_unresolved"), rr)
        tgt = TargetValue(target_creature_id=target_creature_id, target_component_id=target_component_id(source["source_component_id"], "creature.level"), target_field_path="creature.level", target_node_type="Creature", target_attribute="level", value=rr["value"], value_status=PresenceStatus.INFERRED, provenance_note=rr.get("assumption","cr_approximately_equals_pf2e_level"))
        return ok_multi([tgt], rr)

    if rule_id == "ABILITY_SCORES_TO_MODS":
        scores = _parse_abilities(str(value or ""))
        if not any(v is not None for v in scores.values()):
            return unresolved("missing_ability_scores")
        targets = []
        details = {}
        for abbr, score in scores.items():
            rr = deterministic_rule(rule_id, {"score": score})
            details[abbr] = rr
            if rr.get("status") != "ok":
                continue
            tgt = TargetValue(target_creature_id=target_creature_id, target_component_id=target_component_id(source["source_component_id"], f"statistics.{abbr}"), target_field_path=f"statistics.{abbr}", target_node_type="Statistic", target_attribute=abbr, value=rr["value"], value_status=PresenceStatus.PRESENT, provenance_note="score_to_modifier")
            targets.append(tgt)
        if not targets:
            return unresolved("no_ability_mods_computed", {"details": details})
        return ok_multi(targets, {"status":"ok","details":details})

    # Conservative deterministic partial implementations
    if rule_id == "SAVES_TO_PF2E_SAVES":
        parsed = _parse_saves(str(value or ""))
        if all(v is None for v in parsed.values()):
            return unresolved("missing_save_values", {"parsed": parsed})
        # Provisional: mark parsed saves as inferred but unresolved - MVP supports running without full PF2e recalculation
        targets = []
        for save_type, bonus in parsed.items():
            if bonus is not None:
                tgt = TargetValue(
                    target_creature_id=target_creature_id,
                    target_component_id=target_component_id(source["source_component_id"], f"statistics.{save_type}"),
                    target_field_path=f"statistics.{save_type}",
                    target_node_type="Statistic",
                    target_attribute=save_type.replace("fortitude", "fd").replace("reflex", "rd").replace("will", "wd"),  # Mapped to PF2e save types
                    value=bonus,
                    value_status=PresenceStatus.INFERRED,
                    provenance_note=f"Source save bonus mapped provisionally without PF2e formula (requires_level_based_recalculation)",
                )
                targets.append(tgt)
        if targets:
            return ok_multi(targets, {"status":"inferred_provisional","saved":parsed})
        return unresolved("saves_require_level_based_pf2e_recalculation_rule", {"parsed_source": parsed})

    if rule_id == "AC_TO_PF2E_AC":
        # Provisional MVP: treat AC as-is with provenance note (D&D AC ≈ PF2E AC for semantic comparison)
        ac_value = _parse_int(str(value or ""))
        if ac_value is not None:
            tgt = TargetValue(
                target_creature_id=target_creature_id,
                target_component_id=target_component_id(source["source_component_id"], "statistics.armor_class"),
                target_field_path="statistics.armor_class",
                target_node_type="Statistic",
                target_attribute="armor_class",
                value=ac_value,
                value_status=PresenceStatus.INFERRED,
                provenance_note="D&D35 AC treated as-is for MVP; full PF2e AC recalculation requires expert approval",
            )
            return ok_multi([tgt], {"status":"inferred_provisional","ac_value": ac_value})
        # Fallback: unresolved if no numeric value found
        return unresolved("missing_armor_class_value")

    if rule_id == "SPEED_VALUE_CONVERSION":
        parsed = _parse_speed_value(value)
        if parsed.get("status") != "ok":
            return unresolved(parsed.get("reason","unparsed_speed"), parsed)
        # D&D/PF2e both use feet in stat blocks; transfer numeric feet as normalized value but mark inferred until full rule approved.
        path = f"statistics.speeds.{parsed['mode']}.value"
        tgt = TargetValue(target_creature_id=target_creature_id, target_component_id=target_component_id(source["source_component_id"], path), target_field_path=path, target_node_type="Statistic", target_attribute="speed_value", value=parsed["feet"], value_status=PresenceStatus.INFERRED, provenance_note="feet_value_extracted_no_full_pf2e_speed_rule")
        return ok_multi([tgt], parsed)

    # Not implemented by design
    return unresolved(f"rule_not_implemented:{rule_id}")
