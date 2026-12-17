"""Deterministic Category 1 direct mappings."""

from __future__ import annotations

from typing import Any

from .attribute_mapping import is_shared_damage_type, normalize_alignment, normalize_speed_mode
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


SUPPORTED_SIZES = {"tiny", "small", "medium", "large", "huge", "gargantuan"}
# D&D and PF2e share these broad labels as labels; mechanics are not transferred.
SHARED_TYPE_LABELS = {
    "aberration","animal","beast","celestial","construct","dragon","elemental","fey",
    "fiend","giant","humanoid","monstrosity","ooze","plant","undead","fungus",
}
SHARED_SUBTYPE_LABELS = {"air","earth","fire","water","cold","aquatic","incorporeal","spirit","angel","demon","devil"}
SHARED_SENSES = {"darkvision","low-light vision","low light vision","scent","tremorsense"}


def _base(source: dict[str, Any], run_id: str, method: str) -> dict[str, Any]:
    cls = source.get("classification") or {}
    return {
        "result_id": result_id(run_id, source["source_component_id"], cls.get("mapping_spec_component_id")),
        "transformation_run_id": run_id,
        "transformation_case_id": stable_case_id("cat1", {"run": run_id, "source_component_id": source["source_component_id"], "spec": cls.get("mapping_spec_component_id")}),
        "source": SourceComponent(**{k: source[k] for k in SourceComponent.model_fields if k in source}).model_dump(),
        "classification": Classification(**cls).model_dump(),
        "transformation_method": method,
        # transform_contract carries both a generic rule_id and classification-specific
        # transform_rule_id. Set only the generic one here; callers may add the spec rule
        # explicitly when needed.

        "original_source_value": source.get("source_value"),
        "provenance": {"source_file": source.get("source_file"), "source_field_path": source.get("source_field_path")},
    }


def transform_cat1(source: dict[str, Any], *, run_id: str, target_creature_id: str | None) -> TransformationResult:
    cls = source.get("classification") or {}
    spec = cls.get("mapping_spec_component_id")
    value = source.get("source_value")
    text = str(value or "")
    norm = canonical_term(text)
    base = _base(source, run_id, "direct_mapping")

    def ok(target_attr: str, field_path: str, node_type: str, out_value: Any, note: str = "") -> TransformationResult:
        tgt = TargetValue(
            target_creature_id=target_creature_id,
            target_component_id=target_component_id(source["source_component_id"], field_path),
            target_field_path=field_path,
            target_node_type=node_type,
            target_attribute=target_attr,
            value=out_value,
            value_status=PresenceStatus.PRESENT,
            provenance_note=note,
        )
        return TransformationResult(**base, outcome=MappingOutcome.TRANSFERRED, status=TransformStatus.OK, targets=[tgt], rule_id=cls.get("transform_rule_id"), validation={"status":"ok","issues":[]})

    def unresolved(reason: str) -> TransformationResult:
        return TransformationResult(**base, outcome=MappingOutcome.INSUFFICIENT_SOURCE_INFORMATION, status=TransformStatus.UNRESOLVED, targets=[], unresolved_reason=reason, validation={"status":"unresolved","issues":[reason]})

    def unmappable(reason: str) -> TransformationResult:
        return TransformationResult(**base, outcome=MappingOutcome.UNMAPPABLE, status=TransformStatus.UNMAPPABLE, targets=[], unmappable_reason=reason, validation={"status":"unmappable","issues":[reason]})

    if spec == "C1.name":
        return ok("creature.name", "creature.name", "Creature", text, "copy source name as candidate; final identity uses explicit IDs")
    if spec == "C1.size":
        if norm in SUPPORTED_SIZES:
            return ok("creature.size", "creature.size", "Creature", norm.capitalize(), "shared size token")
        return unmappable(f"unsupported_or_nonshared_size:{text}")
    if spec == "C1.type_label":
        if norm in SHARED_TYPE_LABELS:
            return ok("creature.traits[type]", f"creature.traits.{norm}", "Trait", norm, "label-only transfer; no D&D type mechanics")
        return unresolved(f"nonshared_type_label:{text}")
    if spec == "C1.subtype_label":
        if norm in SHARED_SUBTYPE_LABELS:
            return ok("creature.traits[subtype]", f"creature.traits.{norm}", "Trait", norm, "label-only transfer")
        return unresolved(f"nonshared_subtype_label:{text}")
    if spec == "C1.alignment":
        r = normalize_alignment(text)
        if r.get("status") == "ok":
            return ok("creature.alignment", "creature.alignment", "Creature", r["value"], "normalized 9-grid alignment")
        return unresolved(r.get("reason", "alignment_unresolved"))
    if spec == "C1.speed_mode":
        r = normalize_speed_mode(text)
        if r.get("status") == "ok":
            # Use the canonical PF2e mode name for the target path so multiple D&D
            # spellings for "land" do not create duplicate graph nodes.
            path = f"statistics.speeds.{canonical_term(str(r['value']))}"
            return ok("statistics.speeds[].name", path, "Statistic", r["value"], "mode name only")
        return unresolved(r.get("reason", "speed_mode_unresolved"))
    if spec == "C1.sense_name":
        if norm in {canonical_term(s) for s in SHARED_SENSES}:
            return ok("statistics.senses/perception", f"statistics.senses.{norm}", "Statistic", text.lower().replace("low light vision", "low-light vision"), "sense name only")
        return unresolved(f"nonshared_or_mechanical_sense:{text}")
    if spec == "C1.language_name":
        # conservative: transfer explicit label only
        return unresolved("language_transfer_requires_explicit_shared_name_validation")
    if spec == "C1.attack_channel":
        c = norm
        if c in {"melee", "ranged"}:
            return ok("attacks[].attack_type/entry label", f"attacks.channel.{c}", "Attack", c.capitalize(), "channel only")
        return unresolved(f"unknown_attack_channel:{text}")
    if spec == "C1.attack_name":
        return unresolved("attack_name_transfer_requires_target_match_verification")
    if spec == "C1.damage_type":
        if is_shared_damage_type(text):
            return ok("damage.damage_type", f"damage.type.{norm}", "Damage", norm, "shared explicit damage type")
        return unresolved(f"nonshared_damage_type:{text}")
    if spec in {"C1.immunity_target","C1.resistance_target","C1.weakness_target"}:
        return unresolved("target_label_transfer_requires_scope_confirmation")

    return unresolved(f"no_cat1_handler:{spec}")
