"""S6: Validator. Gibt Fehler (machen den Fall ungueltig) und Warnungen zurueck.

BASIS:       Schema, bedingte Pflichtregeln, Platzhalter <-> Slots, Zahlen-Leak.
ERWEITERUNG: Level-Bereich fuer Schaden/DC, Verweise nur auf vorhandene Angriffe,
             Trait-Whitelist pro Faehigkeitstyp (Grund: Plausibilitaet gegen Teil 2/3).

preserved_function wird bewusst NICHT auf Zahlen geprueft (beschreibt die D&D-Funktion).

Test: llm_transform/src/test_validate.py
"""
import re

from jsonschema import Draft7Validator

PLACEHOLDER = re.compile(r"\[\[([A-Z]+_[0-9]+)\]\]")

NUMBER_CHECKED_ABILITY = ("effect", "trigger", "requirements")
NUMBER_CHECKED_MECHANICS = ("targets", "range", "area", "immunities_exceptions", "restrictions")
SAVE_KEYS = ("critical_success", "success", "failure", "critical_failure")
BALANCE_KINDS = ("damage", "dc", "healing", "duration", "range", "resistance", "weakness")

LEAK_PATTERNS = {
    "dice": re.compile(r"\b\d+d\d+(?:\s*[+-]\s*\d+)?\b", re.I),
    "dc": re.compile(r"\bDC\s*\d+", re.I),
    "unit": re.compile(
        r"\b\d+\s*(?:feet|foot|ft|minutes?|rounds?|hours?|days?|points?|damage|hp"
        r"|minuten?|runden?|stunden?|tage?n?|meter|fuss|schaden|trefferpunkte?)\b",
        re.I,
    ),
}


def empty_mechanics():
    return {
        "targets": "",
        "range": "",
        "area": "",
        "save_outcomes": {k: "" for k in SAVE_KEYS},
        "conditions": [],
        "damage_effects": [],
        "immunities_exceptions": "",
        "restrictions": "",
    }


def mechanics_is_empty(m):
    if not m:
        return True
    if any(str(m.get(f, "")).strip() for f in NUMBER_CHECKED_MECHANICS):
        return False
    so = m.get("save_outcomes") or {}
    if any(str(so.get(k, "")).strip() for k in SAVE_KEYS):
        return False
    if m.get("conditions") or m.get("damage_effects"):
        return False
    return True


def _check_numbers(field, text, errors, warnings, strict=False):
    """strict=True: JEDE Ziffer ist ein Fehler. strict=False: nur klare Balance-Zahlen."""
    text = PLACEHOLDER.sub("", text or "")
    found = False
    for kind, pattern in LEAK_PATTERNS.items():
        for m in pattern.finditer(text):
            errors.append(f"number_leak:{field}:{kind}:{m.group(0)}")
            found = True
    if not found and re.search(r"\d", text):
        if strict:
            errors.append(f"number_leak:{field}:digit:{text[:60]}")
        else:
            warnings.append(f"number_in_text:{field}:{text[:60]}")


def _collect_placeholders(ability):
    used = set()
    for field in NUMBER_CHECKED_ABILITY:
        used |= set(PLACEHOLDER.findall(ability.get(field, "") or ""))
    m = ability.get("mechanics") or {}
    for field in NUMBER_CHECKED_MECHANICS:
        used |= set(PLACEHOLDER.findall(m.get(field, "") or ""))
    so = m.get("save_outcomes") or {}
    for key in SAVE_KEYS:
        used |= set(PLACEHOLDER.findall(so.get(key, "") or ""))
    for c in m.get("conditions") or []:
        used |= set(PLACEHOLDER.findall(c.get("duration", "") or ""))
        used |= set(PLACEHOLDER.findall(c.get("value", "") or ""))
    for d in m.get("damage_effects") or []:
        used |= set(PLACEHOLDER.findall(d.get("placeholder", "") or ""))
    return used


def validate(parsed, schema):
    """Rueckgabe: {"errors": [...], "warnings": [...]}. Fehlerliste leer = gueltig."""
    errors, warnings = [], []

    for e in Draft7Validator(schema).iter_errors(parsed):
        path = ".".join(str(p) for p in e.absolute_path) or "<root>"
        errors.append(f"schema:{path}:{e.message}")
    if errors:
        return {"errors": errors, "warnings": warnings}

    ability = parsed["ability"]
    mechanics = ability.get("mechanics") or {}

    if parsed["status"] == "mapped":
        for field in ("name", "action_type", "effect"):
            if not ability[field].strip():
                errors.append(f"mapped_but_empty:{field}")
        if parsed["unmappable_reason"].strip():
            errors.append("mapped_but_has_unmappable_reason")
    else:
        if not parsed["unmappable_reason"].strip():
            errors.append("unmappable_without_reason")
        filled = (
            ability["name"].strip()
            or ability["effect"].strip()
            or ability["slots"]
            or not mechanics_is_empty(mechanics)
        )
        if filled:
            errors.append("unmappable_but_ability_filled")
        return {"errors": errors, "warnings": warnings}

    used = _collect_placeholders(ability)
    slot_ids = [s["id"] for s in ability["slots"]]
    for dup in sorted({i for i in slot_ids if slot_ids.count(i) > 1}):
        errors.append(f"duplicate_slot:{dup}")
    for missing in sorted(used - set(slot_ids)):
        errors.append(f"placeholder_without_slot:{missing}")
    for unused in sorted(set(slot_ids) - used):
        errors.append(f"slot_without_placeholder:{unused}")

    for field in NUMBER_CHECKED_ABILITY:
        _check_numbers(field, ability[field], errors, warnings)
    for field in NUMBER_CHECKED_MECHANICS:
        _check_numbers(f"mechanics.{field}", mechanics.get(field, ""), errors, warnings)
    so = mechanics.get("save_outcomes") or {}
    for key in SAVE_KEYS:
        _check_numbers(f"mechanics.save_outcomes.{key}", so.get(key, ""), errors, warnings)

    for i, c in enumerate(mechanics.get("conditions") or []):
        if not str(c.get("name", "")).strip():
            errors.append(f"condition_missing_name:{i}")
        _check_numbers(f"mechanics.conditions[{i}].value", c.get("value", ""), errors, warnings, strict=True)
        _check_numbers(f"mechanics.conditions[{i}].duration", c.get("duration", ""), errors, warnings)

    for i, d in enumerate(mechanics.get("damage_effects") or []):
        ph = d.get("placeholder", "") or ""
        if ph and not PLACEHOLDER.fullmatch(ph.strip()):
            # also allow bare ID? schema says [[ID]] or empty
            if not PLACEHOLDER.search(ph):
                errors.append(f"damage_effect_bad_placeholder:{i}:{ph[:40]}")
        _check_numbers(f"mechanics.damage_effects[{i}].when", d.get("when", ""), errors, warnings)

    if ability.get("saving_throw", "").strip():
        if not any(str(so.get(k, "")).strip() for k in ("success", "failure", "critical_failure")):
            warnings.append("save_without_outcomes")

    for s in ability["slots"]:
        sid = s["id"]
        _check_numbers(f"slot.{sid}.hint", s["hint"], errors, warnings, strict=True)
        _check_numbers(f"slot.{sid}.meaning", s.get("meaning", ""), errors, warnings, strict=True)
        if not str(s.get("meaning", "")).strip():
            errors.append(f"slot_missing_meaning:{sid}")
        status = s.get("resolution_status", "")
        if status not in ("pending", "resolved", "not_applicable"):
            errors.append(f"slot_bad_resolution_status:{sid}:{status}")
        if s["kind"] in BALANCE_KINDS and status == "resolved":
            errors.append(f"slot_resolved_too_early:{sid}")
        if s["kind"] in BALANCE_KINDS and status == "pending" and s.get("required") is not True:
            warnings.append(f"slot_pending_not_marked_required:{sid}")
        if s["kind"] in ("damage", "resistance", "weakness") and not s["damage_type"]:
            warnings.append(f"slot_without_damage_type:{sid}")

    if len(set(ability["traits"])) != len(ability["traits"]):
        warnings.append("duplicate_traits")
    return {"errors": errors, "warnings": warnings}
