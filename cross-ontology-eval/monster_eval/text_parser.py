"""Deterministic parsers for the supported PF2e statblock text grammar.

This module never guesses a mechanical interpretation.  Anything that does not
match a documented pattern stays as original text with ``unparsed`` status.
LLM interpretation is deliberately not used here.
"""

from __future__ import annotations

import re
from typing import Any

PARSER_NAME = "pf2e_text_grammar_v1"
PARSER_VERSION = "1.0.0"

ACTION_MARKERS: dict[str, str] = {
    "one-action": "one-action",
    "single-action": "one-action",
    "two-actions": "two-actions",
    "three-actions": "three-actions",
    "free-action": "free-action",
    "reaction": "reaction",
}
ACTION_RE = re.compile(r"\[\s*(?P<action>[^\]]+?)\s*\]", re.IGNORECASE)
LABEL_RE = re.compile(r"\*\*(?P<label>[^*]+?)\*\*\s*(?P<value>.*?)(?=\*\*[^*]+\*\*|$)", re.DOTALL)
FORMULA_RE = re.compile(r"(?P<formula>\d+d\d+(?:\s*[+-]\s*\d+)?|\d+)")
DURATION_RE = re.compile(
    r"\(\s*(?P<duration>\d+\s+(?:rounds?|minutes?|hours?|days?))\s*\)", re.IGNORECASE
)
STAGE_RE = re.compile(r"Stage\s+(?P<stage>\d+)\s*(?P<body>.*?)(?=Stage\s+\d+|$)", re.IGNORECASE)
SAVE_RE = re.compile(
    r"DC\s+(?P<dc>\d+)\s+(?P<save>Fortitude|Reflex|Will)", re.IGNORECASE
)
ATTACK_RE = re.compile(
    r"^(?P<kind>Melee|Ranged)\s*(?:\[[^\]]+\]\s*)?(?P<name>.+?)\s+"
    r"(?P<bonus>[+-]\d+)\b",
    re.IGNORECASE | re.DOTALL,
)
_ACTION_TOKEN = r"(?:one-action|single-action|two-actions|three-actions|free-action|reaction)"
# Attack starts inside merged Melee/Ranged blocks.  The optional type keyword
# prevents "melee Strike" inside prose from being mistaken for an attack.
ATTACK_START_RE = re.compile(
    rf"(?:(?:Melee|Ranged)\s+)?\[{_ACTION_TOKEN}\]\s+"
    rf"(?P<name>[A-Za-z][A-Za-z0-9 '\"\'\-]*?)\s+(?P<bonus>[+-]\d+)\b",
    re.IGNORECASE,
)
_DAMAGE_TAIL_RE = re.compile(
    r"Damage\s+\d+d\d+(?:\s*[+-]\s*\d+)?\s+[a-z]+"
    r"(?:\s+plus\s+[A-Za-z][A-Za-z ]*?)?(?=\s|$)",
    re.IGNORECASE,
)
_FIELD_LABELS = (
    r"Saving|Throw|Maximum|Duration|Frequency|Trigger|Requirements|Requirement|"
    r"Range|Targets?|Effect|Damage|Success|Failure|Critical|DC|Stage|Ranged|Melee"
)
_ABILITY_EXCLUDE = rf"(?!{_FIELD_LABELS}\b)"
ABILITY_START_RE = re.compile(
    _ABILITY_EXCLUDE
    + r"(?P<name>[A-Z][A-Za-z0-9'\-]*(?:\s+(?:[A-Z][A-Za-z0-9'\-]*|of|the|and|in|to|with|from|for|on)\b){0,4})"
    + rf"(?=\s*(?:\[{_ACTION_TOKEN}\]"
      r"|\([^)]*\)\s*(?:Saving Throw|Frequency|Trigger|Requirements|Duration|Maximum Duration|DC\b|Large\b|On\b|The\b|If\b)"
      r"|(?:Saving Throw|Frequency|Trigger|Requirements|Duration|Maximum Duration|DC\s+\d+|On a\b|The\b|Large\b|If\b|When\b|Each\b)))"
    + r"|"
    + _ABILITY_EXCLUDE
    + r"(?P<name2>[A-Z][A-Za-z0-9'\-]*(?:\s+[A-Z][A-Za-z0-9'\-]*){0,3})"
    + r"(?=\s+[A-Z][a-z]+\s+(?:is|are|can|makes|deals|gains|becomes|attempts|takes)\b)"
)
PAREN_RE = re.compile(r"\(([^)]*)\)")
PLUS_EFFECT_RE = re.compile(r"\bplus\s+(?P<effect>[A-Z][A-Za-z0-9 '\-]+?)(?=[,;.]|$)")

DAMAGE_TYPES = (
    "slashing", "piercing", "bludgeoning", "poison", "acid", "cold", "electricity",
    "fire", "force", "mental", "negative", "positive", "sonic", "vitality", "void",
    "radiant", "chaotic", "lawful", "good", "evil", "adamantine", "cold iron", "silver",
)
CONDITIONS = (
    "blinded", "clumsy", "confused", "dazzled", "deafened", "doomed", "drained",
    "dying", "enfeebled", "fascinated", "fatigued", "frightened", "grabbed",
    "immobilized", "paralyzed", "prone", "restrained", "sickened", "slowed",
    "stunned", "stupefied", "unconscious", "wounded", "poisoned", "bleeding",
    "off-guard", "persistent damage",
)
BASE_STAT_KEYS = {
    "Source", "Recall Knowledge", "Perception", "Languages", "Skills", "Str",
    "Items", "Gear", "AC", "HP", "Speed", "Melee", "Ranged", "Rituals",
    "Spellcasting", "Proficiency without Level", "Elite", "Weak", "Immunities",
    "Resistances", "Weaknesses", "Senses", "Defenses", "Source",
}
SAVE_OUTCOME_KEYS = {"Success", "Failure", "Critical Success", "Critical Failure"}


def parse_action_cost(text: str) -> tuple[str | None, str]:
    """Return canonical action cost and text with the marker removed."""
    found: str | None = None
    for match in ACTION_RE.finditer(text or ""):
        token = re.sub(r"[^a-z-]", "-", match.group("action").strip().lower()).strip("-")
        canonical = ACTION_MARKERS.get(token)
        if canonical:
            found = canonical
    cleaned = ACTION_RE.sub(" ", text or "")
    return found, re.sub(r"\s+", " ", cleaned).strip()


def labeled_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for match in LABEL_RE.finditer(text or ""):
        label = " ".join(match.group("label").split()).title()
        fields[label] = " ".join(match.group("value").split()).strip(" ;")
    return fields


def normalize_damage_type(token: str) -> str | None:
    value = token.strip().lower().strip(" ,.;")
    for damage_type in DAMAGE_TYPES:
        if re.search(rf"\b{re.escape(damage_type)}\b", value):
            return damage_type
    return None


def parse_damage(text: str) -> list[dict[str, Any]]:
    """Extract explicit damage formulas and damage types."""
    results: list[dict[str, Any]] = []
    for raw in re.split(r"[;]", text or ""):
        formula_match = FORMULA_RE.search(raw)
        if not formula_match:
            continue
        formula = re.sub(r"\s+", "", formula_match.group("formula"))
        tail = raw[formula_match.end():]
        damage_type = normalize_damage_type(tail)
        if damage_type is None and "damage" not in tail.lower():
            # A bare number may be a DC or condition value, not damage.
            if "d" not in formula and re.search(r"\bDC\b", raw, re.IGNORECASE):
                continue
        results.append(
            {
                "formula": formula,
                "damage_type": damage_type,
                "source_text": " ".join(raw.split()),
                "parse_status": "present" if damage_type else "unparsed",
            }
        )
    return results


def parse_conditions(text: str) -> list[dict[str, Any]]:
    """Extract explicitly stated conditions with degree/duration where present."""
    results: list[dict[str, Any]] = []
    lowered = (text or "").lower()
    for condition in CONDITIONS:
        for match in re.finditer(rf"\b{re.escape(condition)}\b", lowered):
            tail = text[match.end(): match.end() + 40]
            value_match = re.match(r"\s+(\d+)", tail)
            duration_match = DURATION_RE.search(tail)
            results.append(
                {
                    "name": condition,
                    "value": int(value_match.group(1)) if value_match else None,
                    "duration": duration_match.group("duration") if duration_match else None,
                    "source_text": " ".join(
                        text[max(0, match.start() - 20): match.end() + 40].split()
                    ),
                }
            )
    return results


def parse_traits(text: str) -> list[str]:
    traits: list[str] = []
    for group in PAREN_RE.findall(text or ""):
        for token in group.split(","):
            value = " ".join(token.split()).lower()
            value = re.sub(r"^\*+|\*+$", "", value).strip()
            if value and not re.search(r"\d", value):
                traits.append(value)
    return sorted(set(traits))


def parse_effect_references(text: str) -> list[str]:
    return sorted({match.group("effect").strip() for match in PLUS_EFFECT_RE.finditer(text or "")})


def parse_save(text: str) -> dict[str, Any] | None:
    match = SAVE_RE.search(text or "")
    if not match:
        return None
    return {"dc": int(match.group("dc")), "save": match.group("save")}


def split_melee_block(text: str) -> tuple[list[str], list[tuple[str, str]]]:
    """Split a merged Melee/Ranged block into attack texts and abilities.

    Some extracted records append ability descriptions (venoms, breaths,
    reactions) to the ``Melee`` value instead of giving them their own label.
    Attack starts are unambiguous because they carry an action marker and an
    attack bonus; text following the final attack's damage is parsed as one or
    more embedded abilities.  Anything unrecognised is returned verbatim so no
    original text is lost.
    """
    normalized = " ".join((text or "").split())
    starts = list(ATTACK_START_RE.finditer(normalized))
    if not starts:
        return [], [(normalized, normalized)] if normalized else []
    attack_texts: list[str] = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(normalized)
        attack_texts.append(normalized[match.start():end].strip())
    last = starts[-1]
    damage = _DAMAGE_TAIL_RE.search(normalized, last.end())
    trailing = normalized[damage.end():].strip() if damage else ""
    abilities: list[tuple[str, str]] = []
    boundaries = list(ABILITY_START_RE.finditer(trailing))
    if boundaries:
        for index, boundary in enumerate(boundaries):
            end = boundaries[index + 1].start() if index + 1 < len(boundaries) else len(trailing)
            segment = trailing[boundary.start():end].strip()
            name = (boundary.group("name") or boundary.group("name2") or "").strip()
            abilities.append((name, segment))
    elif trailing:
        abilities.append(("", trailing))
    return attack_texts, abilities


def parse_attack_text(text: str, label: str = "Melee") -> list[dict[str, Any]]:
    attacks: list[dict[str, Any]] = []
    chunks, _ = split_melee_block(text)
    for chunk in chunks:
        match = ATTACK_START_RE.search(chunk)
        if not match:
            match = ATTACK_RE.match(chunk.strip())
        if not match:
            continue
        action_cost, rest = parse_action_cost(chunk)
        name = " ".join(match.group("name").split())
        after_bonus = chunk[match.end():]
        damage_text = rest
        damage_match = re.search(r"Damage\s+(?P<damage>.+)$", rest, re.IGNORECASE | re.DOTALL)
        if damage_match:
            damage_text = damage_match.group("damage")
        attacks.append(
            {
                "name": name,
                "attack_type": label.lower(),
                "attack_bonus": int(match.group("bonus")),
                "damage": parse_damage(damage_text),
                "traits": parse_traits(after_bonus),
                "action_cost": action_cost,
                "effect_references": parse_effect_references(after_bonus),
                "reach_or_range": None,
                "source_text": " ".join(chunk.split()),
            }
        )
    return attacks


def parse_ability_text(name: str, text: str) -> dict[str, Any]:
    """Parse a single ability/effect entry from the flat label->text statblock."""
    key_cost, clean_name = parse_action_cost(name)
    text_cost, clean_text = parse_action_cost(text or "")
    cost = key_cost or text_cost
    labels = labeled_fields(clean_text)
    fields = {
        "frequency": labels.get("Frequency"),
        "requirements": labels.get("Requirements"),
        "trigger": labels.get("Trigger") or labels.get("Triggers"),
        "range": labels.get("Range"),
        "targets": labels.get("Targets") or labels.get("Target"),
        "duration": labels.get("Duration") or labels.get("Maximum Duration"),
        "save": parse_save(clean_text),
    }
    damage = parse_damage(clean_text)
    conditions = parse_conditions(clean_text)
    stages: list[dict[str, Any]] = []
    for match in STAGE_RE.finditer(clean_text):
        stages.append(
            {
                "stage": int(match.group("stage")),
                "damage": parse_damage(match.group("body")),
                "conditions": parse_conditions(match.group("body")),
                "source_text": " ".join(match.group("body").split()),
            }
        )
    mechanics_found = any(
        (cost, damage, conditions, stages, fields["trigger"], fields["frequency"],
         fields["range"], fields["duration"], fields["save"])
    )
    return {
        "name": " ".join(clean_name.split()) or name,
        "original_name": name,
        "action_cost": cost,
        "fields": fields,
        "damage": damage,
        "conditions": conditions,
        "stages": stages,
        "traits": parse_traits(clean_text),
        "effect_references": parse_effect_references(clean_text),
        "text": clean_text,
        "parse_status": "present" if mechanics_found else "unparsed",
    }


def parse_stat_line(label: str, text: str) -> dict[str, Any]:
    """Parse the fixed statistic lines of a PF2e statblock."""
    value = " ".join((text or "").split())
    result: dict[str, Any] = {"label": label, "text": value, "items": [], "parse_status": "present"}
    if label == "Perception":
        head, _, senses = value.partition(";")
        result["value"] = _signed(head)
        result["senses"] = [item.strip() for item in senses.split(",") if item.strip()]
    elif label == "Languages":
        head, _, extra = value.partition(";")
        result["items"] = [item.strip() for item in head.split(",") if item.strip()]
        result["senses"] = [item.strip() for item in extra.split(",") if item.strip()]
    elif label == "Skills":
        for token in value.split(","):
            match = re.match(r"(.+?)\s+([+-]\d+)", token.strip())
            if match:
                result["items"].append(
                    {"name": match.group(1).strip(), "value": int(match.group(2))}
                )
    elif label == "Str":
        for token in re.finditer(r"(?P<key>Str|Dex|Con|Int|Wis|Cha)\s+(?P<value>[+-]\d+)", value):
            result["items"].append(
                {"name": token.group("key"), "value": int(token.group("value"))}
            )
    elif label == "AC":
        head, _, rest = value.partition(";")
        result["value"] = _signed(head)
        result["saves"] = {}
        for match in re.finditer(r"(Fort|Ref|Will)\s+([+-]\d+)", rest):
            result["saves"][match.group(1)] = int(match.group(2))
        if "vs." in rest or "vs " in rest:
            result["notes"] = rest.strip()
    elif label == "HP":
        head, _, rest = value.partition(";")
        result["value"] = _unsigned(head)
        if rest:
            result["notes"] = rest.strip()
    elif label == "Speed":
        result["items"] = [{"name": "land", "value": value}]
    elif label == "Items":
        result["items"] = [
            {"name": item.strip(), "value": None}
            for item in value.split(",")
            if item.strip()
        ]
    elif label == "Recall Knowledge":
        result["notes"] = value
    elif label in ("Immunities", "Resistances", "Weaknesses"):
        for token in value.split(","):
            token = token.strip()
            if token:
                match = re.match(r"(?P<name>.+?)\s+(?P<value>\d+)", token)
                result["items"].append(
                    {
                        "name": match.group("name").strip() if match else token,
                        "value": int(match.group("value")) if match else None,
                    }
                )
    else:
        result["parse_status"] = "unparsed"
    return result


def _signed(text: str) -> int | None:
    match = re.search(r"[+-]\d+", text or "")
    return int(match.group(0)) if match else None


def _unsigned(text: str) -> int | None:
    match = re.search(r"\d+", text or "")
    return int(match.group(0)) if match else None
