"""Schema-specific normalisation into the canonical IR (stage 3)."""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from . import ir
from .loader import RawRecord
from .text_parser import (
    PARSER_NAME,
    PARSER_VERSION,
    BASE_STAT_KEYS,
    SAVE_OUTCOME_KEYS,
    parse_ability_text,
    parse_attack_text,
    parse_stat_line,
    split_melee_block,
)
from .util import canonical_term, normalize_ws, rel_path, to_int_signed


def _prov(raw: RawRecord, field: str, value: Any = None, parser: str | None = None):
    return ir.Provenance.make(
        file=rel_path(raw.path),
        record_id=raw.record_id,
        field=field,
        source_text=value,
        parser=parser,
        parser_version=PARSER_VERSION if parser else None,
        adapter=raw.adapter,
    )


def _fv(raw: RawRecord, field: str, value: Any, status=ir.PresenceStatus.PRESENT, parser=None, reason=""):
    if value is None or value == "":
        return ir.FieldValue(
            value=None,
            status=ir.PresenceStatus.ABSENT,
            provenance=_prov(raw, field, None, parser),
            reason=reason,
        )
    return ir.FieldValue(
        value=value,
        status=status,
        provenance=_prov(raw, field, value, parser),
        reason=reason,
    )


def _named_list(raw: RawRecord, field: str, items: list[dict[str, Any]]) -> list[ir.NamedValue]:
    result: list[ir.NamedValue] = []
    for item in sorted(items, key=lambda entry: canonical_term(str(entry.get("name", "")))):
        value = item.get("value")
        result.append(
            ir.NamedValue(
                name=str(item.get("name") or ""),
                value=_fv(raw, field, value),
                traits=sorted({str(t) for t in item.get("traits", []) if t}),
                provenance=_prov(raw, field, item),
                parse_status=ir.PresenceStatus.PRESENT,
            )
        )
    return result


def _damage_objects(raw: RawRecord, field: str, entries: list[dict[str, Any]]) -> list[ir.Damage]:
    result: list[ir.Damage] = []
    for entry in sorted(entries, key=lambda item: (str(item.get("formula", "")), str(item.get("damage_type", "")))):
        result.append(
            ir.Damage(
                name=str(entry.get("formula") or "damage"),
                formula=_fv(raw, field, entry.get("formula")),
                damage_type=_fv(
                    raw,
                    field,
                    entry.get("damage_type"),
                    status=ir.PresenceStatus.PRESENT if entry.get("damage_type") else ir.PresenceStatus.UNPARSED,
                ),
                source_text=str(entry.get("source_text") or ""),
                provenance=_prov(raw, field, entry.get("source_text"), PARSER_NAME),
            )
        )
    return result


def _condition_objects(raw: RawRecord, field: str, entries: list[dict[str, Any]]) -> list[ir.Condition]:
    result: list[ir.Condition] = []
    for entry in sorted(entries, key=lambda item: str(item.get("name", ""))):
        result.append(
            ir.Condition(
                name=str(entry.get("name")),
                value=_fv(raw, field, entry.get("value")),
                duration=_fv(raw, field, entry.get("duration")),
                source_text=str(entry.get("source_text") or ""),
                provenance=_prov(raw, field, entry.get("source_text"), PARSER_NAME),
            )
        )
    return result


def _effect_from_parsed(raw: RawRecord, field: str, name: str, parsed: dict[str, Any]) -> ir.Effect:
    conditions = _condition_objects(raw, field, parsed.get("conditions", []))
    damage = _damage_objects(raw, field, parsed.get("damage", []))
    for stage in parsed.get("stages", []):
        stage_field = f"{field}.stage.{stage['stage']}"
        conditions.extend(_condition_objects(raw, stage_field, stage.get("conditions", [])))
        damage.extend(_damage_objects(raw, stage_field, stage.get("damage", [])))
    duration = parsed.get("fields", {}).get("duration")
    return ir.Effect(
        name=name,
        category=ir.FieldValue(
            value="parsed_mechanic",
            status=ir.PresenceStatus.PRESENT,
            provenance=_prov(raw, field, name, PARSER_NAME),
        ),
        conditions=conditions,
        damage=damage,
        duration=_fv(raw, field, duration),
        traits=sorted(set(parsed.get("traits", []))),
        text=ir.FieldValue(
            value=parsed.get("text") or "",
            status=ir.PresenceStatus.PRESENT,
            provenance=_prov(raw, field, parsed.get("text"), PARSER_NAME),
        ),
        provenance=_prov(raw, field, parsed.get("text"), PARSER_NAME),
        parse_status=(
            ir.PresenceStatus.PRESENT
            if parsed.get("parse_status") == "present"
            else ir.PresenceStatus.UNPARSED
        ),
    )


def _statistics_from_pf2e(raw: RawRecord) -> tuple[ir.Statistics, list[ir.UnresolvedText]]:
    payload = raw.payload
    typed = payload.get("typed", {})
    blocks = payload.get("text_blocks", {})
    parsed_lines = {
        label: parse_stat_line(label, text)
        for label, text in blocks.items()
        if label in BASE_STAT_KEYS
    }
    t = lambda key: typed.get(key)
    unresolved: list[ir.UnresolvedText] = []

    skill_items: list[dict[str, Any]] = []
    sense_items: list[dict[str, Any]] = []
    language_items: list[dict[str, Any]] = []
    item_items: list[dict[str, Any]] = []
    resistance_items: list[dict[str, Any]] = []
    immunity_items: list[dict[str, Any]] = []
    weakness_items: list[dict[str, Any]] = []
    for label, parsed in parsed_lines.items():
        if label == "Skills":
            skill_items.extend(parsed.get("items", []))
        elif label == "Perception":
            sense_items.extend(
                {"name": item, "value": None} for item in parsed.get("senses", [])
            )
        elif label == "Languages":
            language_items.extend(
                {"name": item, "value": None} for item in parsed.get("items", [])
            )
            language_items.extend(
                {"name": item, "value": None} for item in parsed.get("senses", [])
            )
        elif label == "Items":
            item_items.extend(parsed.get("items", []))
        elif label == "Resistances":
            resistance_items.extend(parsed.get("items", []))
        elif label == "Immunities":
            immunity_items.extend(parsed.get("items", []))
        elif label == "Weaknesses":
            weakness_items.extend(parsed.get("items", []))
        if parsed.get("parse_status") == "unparsed":
            unresolved.append(
                ir.UnresolvedText(
                    field=label,
                    text=parsed.get("text", ""),
                    reason="statistic line does not match the supported grammar",
                    provenance=_prov(raw, f"stat_block.stat_block.{label}", parsed.get("text")),
                )
            )

    size_value = t("size")
    if isinstance(size_value, list):
        size_value = ", ".join(str(item) for item in size_value)
    stats = ir.Statistics(
        armor_class=_fv(raw, "search_document.ac", t("ac")),
        hit_points=_fv(raw, "search_document.hp", t("hp")),
        fortitude=_fv(raw, "search_document.fortitude_save", t("fortitude_save")),
        reflex=_fv(raw, "search_document.reflex_save", t("reflex_save")),
        will=_fv(raw, "search_document.will_save", t("will_save")),
        perception=_fv(raw, "search_document.perception", t("perception")),
        strength=_fv(raw, "search_document.strength", t("strength")),
        dexterity=_fv(raw, "search_document.dexterity", t("dexterity")),
        constitution=_fv(raw, "search_document.constitution", t("constitution")),
        intelligence=_fv(raw, "search_document.intelligence", t("intelligence")),
        wisdom=_fv(raw, "search_document.wisdom", t("wisdom")),
        charisma=_fv(raw, "search_document.charisma", t("charisma")),
        skills=_named_list(raw, "stat_block.stat_block.Skills", skill_items),
        speeds=_named_list(
            raw, "stat_block.stat_block.Speed", parsed_lines.get("Speed", {}).get("items", [])
        ),
        senses=_named_list(raw, "stat_block.stat_block.Perception", sense_items),
        languages=_named_list(raw, "stat_block.stat_block.Languages", language_items),
        immunities=_named_list(raw, "stat_block.stat_block.Immunities", immunity_items),
        resistances=_named_list(raw, "stat_block.stat_block.Resistances", resistance_items),
        weaknesses=_named_list(raw, "stat_block.stat_block.Weaknesses", weakness_items),
        items=_named_list(raw, "stat_block.stat_block.Items", item_items),
    )
    return stats, unresolved


def _add_ability_entry(
    raw: RawRecord,
    field: str,
    name: str,
    text: str,
    abilities: list[ir.Ability],
    unresolved: list[ir.UnresolvedText],
    rules: list[ir.Rule],
) -> None:
    parsed = parse_ability_text(name, text)
    effect = _effect_from_parsed(raw, field, parsed["name"], parsed)
    parsed_fields = parsed["fields"]
    rules.extend(
        [
            ir.Rule(
                kind=kind,
                description=_fv(raw, field, value, parser=PARSER_NAME),
                source_ability=parsed["name"],
                provenance=_prov(raw, field, value, PARSER_NAME),
            )
            for kind, value in (
                ("trigger", parsed_fields.get("trigger")),
                ("requirement", parsed_fields.get("requirements")),
                ("frequency", parsed_fields.get("frequency")),
                ("duration", parsed_fields.get("duration")),
            )
            if value
        ]
    )
    abilities.append(
        ir.Ability(
            name=parsed["name"],
            category=_fv(raw, field, "ability"),
            action_cost=_fv(raw, field, parsed["action_cost"]),
            frequency=_fv(raw, field, parsed_fields.get("frequency")),
            requirements=_fv(raw, field, parsed_fields.get("requirements")),
            triggers=_fv(raw, field, parsed_fields.get("trigger")),
            range=_fv(raw, field, parsed_fields.get("range")),
            targets=_fv(raw, field, parsed_fields.get("targets")),
            duration=_fv(raw, field, parsed_fields.get("duration")),
            effects=[effect] if effect.conditions or effect.damage else [],
            restrictions=[],
            traits=sorted(set(parsed["traits"])),
            text=ir.FieldValue(
                value=parsed["text"],
                status=ir.PresenceStatus.PRESENT,
                provenance=_prov(raw, field, parsed["text"], PARSER_NAME),
            ),
            dependencies=sorted(set(parsed["effect_references"])),
            provenance=_prov(raw, field, parsed["text"], PARSER_NAME),
            parse_status=(
                ir.PresenceStatus.PRESENT
                if parsed["parse_status"] == "present"
                else ir.PresenceStatus.UNPARSED
            ),
        )
    )
    if parsed["parse_status"] == "unparsed":
        unresolved.append(
            ir.UnresolvedText(
                field=field,
                text=parsed["text"],
                reason="ability description does not match the supported mechanic grammar; original text retained",
                provenance=_prov(raw, field, parsed["text"]),
            )
        )


def _abilities_and_attacks_pf2e(
    raw: RawRecord,
) -> tuple[list[ir.Ability], list[ir.Attack], list[ir.UnresolvedText], list[ir.Rule]]:
    blocks = raw.payload.get("text_blocks", {})
    abilities: list[ir.Ability] = []
    attacks: list[ir.Attack] = []
    unresolved: list[ir.UnresolvedText] = []
    rules: list[ir.Rule] = []
    for label, text in sorted(blocks.items()):
        if label in ("Melee", "Ranged"):
            field = f"stat_block.stat_block.{label}"
            for parsed in parse_attack_text(str(text), label):
                attacks.append(
                    ir.Attack(
                        name=parsed["name"],
                        attack_type=_fv(raw, field, parsed["attack_type"]),
                        attack_bonus=_fv(raw, field, parsed["attack_bonus"]),
                        damage=_damage_objects(raw, field, parsed["damage"]),
                        reach_or_range=_fv(raw, field, parsed["reach_or_range"]),
                        effects=[],
                        traits=sorted(set(parsed["traits"])),
                        action_cost=_fv(raw, field, parsed["action_cost"]),
                        text=ir.FieldValue(
                            value=parsed["source_text"],
                            status=ir.PresenceStatus.PRESENT,
                            provenance=_prov(raw, field, parsed["source_text"], PARSER_NAME),
                        ),
                        provenance=_prov(raw, field, parsed["source_text"], PARSER_NAME),
                    )
                )
            _, embedded = split_melee_block(str(text))
            for name, segment in embedded:
                _add_ability_entry(raw, field, name or label, segment, abilities, unresolved, rules)
            continue
        if label in BASE_STAT_KEYS:
            continue
        _add_ability_entry(
            raw, f"stat_block.stat_block.{label}", label, str(text),
            abilities, unresolved, rules,
        )
    return abilities, attacks, unresolved, rules


def normalize_pf2e(raw: RawRecord, ir_version: str) -> ir.IRRecord:
    payload = raw.payload
    typed = payload.get("typed", {})
    traits = typed.get("trait") or []
    if isinstance(traits, str):
        traits = [item.strip() for item in traits.split(",")]
    size_value = typed.get("size")
    if isinstance(size_value, list):
        size_value = ", ".join(str(item) for item in size_value)
    stats, unresolved = _statistics_from_pf2e(raw)
    abilities, attacks, ability_unresolved, rules = _abilities_and_attacks_pf2e(raw)
    unresolved.extend(ability_unresolved)
    identity_notes: list[str] = []
    identity_status = "ok"
    names = {
        "top_level": raw.identity.get("top_name"),
        "search_document": raw.identity.get("search_document_name"),
        "nested_statblock": raw.identity.get("nested_name"),
    }
    if len({canonical_term(str(value)) for value in names.values() if value}) > 1:
        identity_status = "conflict"
        identity_notes.append("name disagreement across identity fields")
    if raw.identity.get("search_document_level") != raw.identity.get("nested_level"):
        identity_status = "conflict"
        identity_notes.append("level disagreement across identity fields")

    creature = ir.Creature(
        canonical_id=raw.record_id,
        name=_fv(raw, "name", raw.name),
        aliases=sorted(
            {
                str(value)
                for value in names.values()
                if value and canonical_term(str(value)) != canonical_term(raw.name)
            }
        ),
        level=_fv(raw, "search_document.level", typed.get("level")),
        size=_fv(raw, "search_document.size", size_value),
        rarity=_fv(raw, "search_document.rarity", typed.get("rarity")),
        traits=_named_list(
            raw,
            "search_document.trait",
            [{"name": item, "value": None} for item in sorted({str(t) for t in traits})],
        ),
        source_system=raw.source_system,
        source_url=_fv(raw, "page_url", raw.identity.get("url")),
        source_file=rel_path(raw.path),
        category=_fv(raw, "search_document.category", typed.get("category")),
        alignment=_fv(raw, "search_document.alignment", typed.get("alignment")),
    )
    return ir.IRRecord(
        ir_schema_version=ir_version,
        record_id=raw.record_id,
        source_system=raw.source_system,
        creature=creature,
        statistics=stats,
        abilities=sorted(abilities, key=lambda ability: canonical_term(ability.name)),
        attacks=sorted(attacks, key=lambda attack: canonical_term(attack.name)),
        effects=[],
        conditions=[],
        rules=rules,
        unresolved_text=unresolved,
        provenance=_prov(raw, "$", raw.name),
        extraction=ir.ExtractionMeta(
            adapters=[raw.adapter],
            parsers=[PARSER_NAME],
            parser_version=PARSER_VERSION,
            unresolved_count=len(unresolved),
            unparsed_field_count=ir.count_unparsed(stats),
            identity_status=identity_status,
            identity_notes=identity_notes,
        ),
    )


def normalize_dnd35(raw: RawRecord, ir_version: str) -> ir.IRRecord:
    payload = raw.payload
    fields = payload.get("list_fields", {})
    first = {key: (value[0] if isinstance(value, list) and value else None) for key, value in fields.items()}
    size_type = str(first.get("Size/Type") or first.get("Type") or "")
    size_match = re.match(r"\s*(Tiny|Small|Medium|Large|Huge|Gargantuan|Colossal)", size_type, re.I)
    size = size_match.group(1) if size_match else None
    trait_tokens = [token.strip() for token in re.split(r"[()]", size_type) if token.strip()]
    hp_match = re.search(r"\((\d+)\s*hp\)", str(first.get("Hit Dice") or ""), re.I)
    ac_match = re.match(r"\s*(\d+)", str(first.get("Armor Class") or ""))
    saves = {}
    for match in re.finditer(r"(Fort|Ref|Will)\s*([+-]\d+)", str(first.get("Saves") or "")):
        saves[match.group(1)] = int(match.group(2))
    ability_mods = {}
    for match in re.finditer(r"(Str|Dex|Con|Int|Wis|Cha)\s+([+-]?\d+)", str(first.get("Abilities") or "")):
        ability_mods[match.group(1).lower()] = int(match.group(2))
    skills = []
    for token in str(first.get("Skills") or "").split(","):
        match = re.match(r"\s*(.+?)\s+([+-]\d+)", token)
        if match:
            skills.append({"name": match.group(1).strip(), "value": int(match.group(2))})

    stats = ir.Statistics(
        armor_class=_fv(raw, "stat_block.Armor Class", int(ac_match.group(1)) if ac_match else None),
        hit_points=_fv(raw, "stat_block.Hit Dice", int(hp_match.group(1)) if hp_match else None),
        fortitude=_fv(raw, "stat_block.Saves", saves.get("Fort")),
        reflex=_fv(raw, "stat_block.Saves", saves.get("Ref")),
        will=_fv(raw, "stat_block.Saves", saves.get("Will")),
        perception=ir.FieldValue(
            value=None,
            status=ir.PresenceStatus.UNKNOWN,
            reason="D&D 3.5e source has no direct PF2e Perception equivalent",
        ),
        strength=_fv(raw, "stat_block.Abilities", ability_mods.get("str")),
        dexterity=_fv(raw, "stat_block.Abilities", ability_mods.get("dex")),
        constitution=_fv(raw, "stat_block.Abilities", ability_mods.get("con")),
        intelligence=_fv(raw, "stat_block.Abilities", ability_mods.get("int")),
        wisdom=_fv(raw, "stat_block.Abilities", ability_mods.get("wis")),
        charisma=_fv(raw, "stat_block.Abilities", ability_mods.get("cha")),
        skills=_named_list(raw, "stat_block.Skills", skills),
        speeds=_named_list(
            raw,
            "stat_block.Speed",
            [{"name": "land", "value": first.get("Speed")}] if first.get("Speed") else [],
        ),
        senses=[],
        languages=[],
        immunities=[],
        resistances=[],
        weaknesses=[],
        items=[],
    )
    abilities: list[ir.Ability] = []
    unresolved: list[ir.UnresolvedText] = []
    for key in ("Special Attacks", "Special Qualities", "Feats"):
        value = first.get(key)
        if not value:
            continue
        text = normalize_ws(value)
        abilities.append(
            ir.Ability(
                name=key,
                category=_fv(raw, f"stat_block.{key}", key),
                action_cost=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                frequency=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                requirements=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                triggers=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                range=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                targets=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                duration=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
                text=_fv(raw, f"stat_block.{key}", text),
                parse_status=ir.PresenceStatus.UNPARSED,
                provenance=_prov(raw, f"stat_block.{key}", text),
            )
        )
        unresolved.append(
            ir.UnresolvedText(
                field=f"stat_block.{key}",
                text=text,
                reason="D&D 3.5e free-form ability text is not used as PF2e reference truth",
                provenance=_prov(raw, f"stat_block.{key}", text),
            )
        )
    if payload.get("description"):
        unresolved.append(
            ir.UnresolvedText(
                field="description",
                text=str(payload["description"])[:4000],
                reason="free-form flavour/source text retained for provenance only",
                provenance=_prov(raw, "description", payload["description"]),
            )
        )
    cr = str(first.get("Challenge Rating") or "")
    creature = ir.Creature(
        canonical_id=raw.record_id,
        name=_fv(raw, "name", raw.name),
        aliases=[],
        level=ir.FieldValue(
            value=to_int_signed(cr),
            status=ir.PresenceStatus.INFERRED if cr else ir.PresenceStatus.ABSENT,
            provenance=_prov(raw, "stat_block.Challenge Rating", cr),
            reason="D&D Challenge Rating is not a PF2e creature level; provenance only",
        ),
        size=_fv(raw, "stat_block.Size/Type", size),
        rarity=ir.FieldValue(value=None, status=ir.PresenceStatus.UNKNOWN),
        traits=_named_list(
            raw,
            "stat_block.Size/Type",
            [{"name": token, "value": None} for token in trait_tokens],
        ),
        source_system=raw.source_system,
        source_url=_fv(raw, "page_url", raw.identity.get("url")),
        source_file=rel_path(raw.path),
        category=None,
        alignment=_fv(raw, "stat_block.Alignment", first.get("Alignment")),
    )
    return ir.IRRecord(
        ir_schema_version=ir_version,
        record_id=raw.record_id,
        source_system=raw.source_system,
        creature=creature,
        statistics=stats,
        abilities=abilities,
        attacks=[],
        effects=[],
        conditions=[],
        rules=[],
        unresolved_text=unresolved,
        provenance=_prov(raw, "$", raw.name),
        extraction=ir.ExtractionMeta(
            adapters=[raw.adapter],
            parsers=[],
            parser_version=PARSER_VERSION,
            unresolved_count=len(unresolved),
            unparsed_field_count=ir.count_unparsed(stats),
            identity_status="provenance_only",
            identity_notes=["D&D 3.5e source is conversion input, never evaluation truth"],
        ),
    )


def build_ir(raw: RawRecord, ir_version: str) -> ir.IRRecord:
    if raw.source_system == "generated" and raw.payload.get("prebuilt_ir"):
        try:
            record = ir.IRRecord.model_validate(raw.payload["prebuilt_ir"])
        except ValidationError as exc:
            raise ValueError(f"prebuilt IR failed schema validation: {exc.errors()}") from exc
        return record
    if raw.source_system in ("dnd35", "dnd35_expanded"):
        return normalize_dnd35(raw, ir_version)
    return normalize_pf2e(raw, ir_version)
