"""Classify extracted source components using attribute_mapping_spec_v1.json.

Classification is spec-driven. Heuristics are only used when no spec row matches,
and they are marked as heuristic/unclassified confidence. No component is silently
discarded.
"""

from __future__ import annotations

from typing import Any

from .attribute_mapping import load_mapping_spec, spec_index
from .util import canonical_term


_SPEC_BY_COMPONENT = {
    ("name", "creature_name"): "C1.name",
    ("Size/Type", "size"): "C1.size",
    ("Size/Type|Type", "shared_type_label"): "C1.type_label",
    ("Size/Type", "shared_subtype_label"): "C1.subtype_label",
    ("Type", "shared_type_label"): "C1.type_label",
    ("Type", "shared_subtype_label"): "C1.subtype_label",
    ("Alignment", "alignment"): "C1.alignment",  # may be escalated to C3 by content
    ("Speed", "movement_mode_name"): "C1.speed_mode",
    ("Speed", "movement_rate"): "C2.speed_values",
    ("Speed", "speed_raw"): "C2.speed_values",
    ("Speed", "speed_part_unparsed"): "C2.speed_values",
    ("Attack", "attack_line"): "C2.attack_mods",
    ("Full Attack", "full_attack_line"): "C2.attack_mods",
    ("Base Attack/Grapple", "bab"): "C2.attack_mods",
    ("Base Attack/Grapple", "grapple"): "C3.bab_grapple",
    ("Base Attack/Grapple", "bab_grapple_raw"): "C3.bab_grapple",
    ("Base Attack/Grapple", "bab_grapple_unparsed"): "C3.bab_grapple",
    ("Hit Dice", "hd_or_hp"): "C2.hp",
    ("Armor Class", "armor_class"): "C2.ac",
    ("Saves", "saves"): "C2.saves",
    ("Abilities", "ability_scores"): "C2.ability_mods",
    ("Skills", "skills"): "C2.skills_perception",
    ("Challenge Rating", "cr"): "C2.cr",
    ("Initiative", "initiative_modifier"): "C3.initiative",
    ("Space/Reach", "space_reach"): "C2.range_reach",
    ("Feats", "feats"): "C3.skill_semantics",
    ("Special Attacks", "special_abilities_raw"): "C3.special_abilities",
    ("Special Qualities", "special_abilities_raw"): "C3.special_abilities",
    ("Special Attacks", "special_ability_named"): "C3.special_abilities",
    ("Special Qualities", "special_ability_named"): "C3.special_abilities",
    ("Special Attacks", "special_ability_see_text"): "C3.special_abilities",
    ("Special Qualities", "special_ability_see_text"): "C3.special_abilities",
    ("Level Adjustment", "level_adjustment"): "C3.level_adjustment",
    ("Advancement", "advancement"): "C3.hd_advancement",
    ("Environment", "environment"): "C3.environment_org_treasure",
    ("Organization", "organization"): "C3.environment_org_treasure",
    ("Treasure", "treasure"): "C3.environment_org_treasure",
    ("description", "description_text"): "C3.special_abilities",
}


def _alignment_category(value: Any) -> str:
    text = canonical_term(str(value or ""))
    if not text:
        return "C3.alignment_semantics"
    if text in {"lawful_good","neutral_good","chaotic_good","lawful_neutral","neutral","chaotic_neutral","lawful_evil","neutral_evil","chaotic_evil"}:
        return "C1.alignment"
    # usually/often/always lawful good etc still nominally map by C1 rule
    for prefix in ("always_","usually_","often_"):
        if text.startswith(prefix):
            return "C1.alignment"
    return "C3.alignment_semantics"


def classify_components(components: list[dict[str, Any]], config: Any) -> list[dict[str, Any]]:
    spec = load_mapping_spec(config)
    index = spec_index(spec["document"])
    out: list[dict[str, Any]] = []
    for comp in components:
        key = (comp.get("source_attribute"), comp.get("source_component_name"))
        spec_id = _SPEC_BY_COMPONENT.get(key)
        if key == ("Alignment", "alignment"):
            spec_id = _alignment_category(comp.get("source_value"))
        # size outlier escalation
        if key == ("Size/Type", "size"):
            v = canonical_term(str(comp.get("source_value") or ""))
            if v in {"fine", "diminutive", "colossal"}:
                spec_id = "C3.size_outlier"
        entry = index.get(spec_id) if spec_id else None
        if entry:
            classification = {
                "mapping_spec_component_id": entry["id"],
                "mapping_category": entry.get("category"),
                "target_attribute": entry.get("target_attribute"),
                "transform_rule_id": entry.get("transform_rule_id"),
                "expects_llm": bool(entry.get("expects_llm")),
                "classification_status": "classified",
                "confidence": "spec_exact",
                "notes": [],
            }
            component_name = str(comp.get("source_component_name") or "")
            if (
                component_name in {"special_abilities_raw", "description_text"}
                or component_name.endswith("_raw")
                or component_name.endswith("_unparsed")
            ):
                # Aggregates, provenance-only prose and unparsed remnants are
                # retained but never submitted to the LLM; smallest components
                # carry the eligible semantics.
                classification["expects_llm"] = False
                classification["notes"].append("container_or_raw_text_not_submitted_to_llm")
        else:
            classification = {
                "mapping_spec_component_id": None,
                "mapping_category": None,
                "target_attribute": None,
                "transform_rule_id": None,
                "expects_llm": False,
                "classification_status": "unclassified",
                "confidence": "unknown",
                "notes": [f"no_spec_match:{comp.get('source_attribute')}:{comp.get('source_component_name')}"],
            }
        out.append({**comp, "classification": classification, "mapping_spec_entry": entry})
    return out


def partition_components(classified: list[dict[str, Any]]) -> dict[str, Any]:
    buckets = {"category_1": [], "category_2": [], "category_3": [], "unclassified": []}
    for c in classified:
        cat = (c.get("classification") or {}).get("mapping_category")
        if cat == 1:
            buckets["category_1"].append(c)
        elif cat == 2:
            buckets["category_2"].append(c)
        elif cat == 3:
            buckets["category_3"].append(c)
        else:
            buckets["unclassified"].append(c)
    return buckets
