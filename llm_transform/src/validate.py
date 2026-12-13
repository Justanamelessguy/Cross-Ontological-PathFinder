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

# Felder, in denen keine Balance-Zahlen stehen duerfen (+ slot["hint"]).
NUMBER_CHECKED = ("effect", "trigger", "requirements")

# Fehler: eindeutig Balance-Zahlen.
LEAK_PATTERNS = {
    "dice": re.compile(r"\b\d+d\d+(?:\s*[+-]\s*\d+)?\b", re.I),
    "dc": re.compile(r"\bDC\s*\d+", re.I),
    # Einheiten englisch und deutsch (das Modell hat im Pilot einmal deutsch geantwortet).
    "unit": re.compile(
        r"\b\d+\s*(?:feet|foot|ft|minutes?|rounds?|hours?|days?|points?|damage|hp"
        r"|minuten?|runden?|stunden?|tage?n?|meter|fuss|schaden|trefferpunkte?)\b",
        re.I,
    ),
}


def _check_numbers(field, text, errors, warnings, strict=False):
    """strict=True (slot hint): JEDE Ziffer ist ein Fehler, denn der hint soll nur Worte enthalten.
    strict=False: nur eindeutige Balance-Zahlen sind Fehler, sonstige Ziffern nur Warnung."""
    text = PLACEHOLDER.sub("", text)  # Platzhalter-IDs enthalten Ziffern
    found = False
    for kind, pattern in LEAK_PATTERNS.items():
        for m in pattern.finditer(text):
            errors.append(f"number_leak:{field}:{kind}:{m.group(0)}")
            found = True
    if not found and re.search(r"\d", text):
        if strict:
            errors.append(f"number_leak:{field}:digit:{text[:60]}")
        else:
            warnings.append(f"number_in_text:{field}:{text[:60]}")  # nur Hinweis


def validate(parsed, schema):
    """Rueckgabe: {"errors": [...], "warnings": [...]}. Fehlerliste leer = gueltig."""
    errors, warnings = [], []

    # 1. Schema. Bei Schemafehlern sind die weiteren Pruefungen nicht sinnvoll.
    for e in Draft7Validator(schema).iter_errors(parsed):
        path = ".".join(str(p) for p in e.absolute_path) or "<root>"
        errors.append(f"schema:{path}:{e.message}")
    if errors:
        return {"errors": errors, "warnings": warnings}

    ability = parsed["ability"]

    # 2. Bedingte Regeln (im Schema nicht ausdrueckbar, siehe S2)
    if parsed["status"] == "mapped":
        for field in ("name", "action_type", "effect"):
            if not ability[field].strip():
                errors.append(f"mapped_but_empty:{field}")
        if parsed["unmappable_reason"].strip():
            errors.append("mapped_but_has_unmappable_reason")
    else:
        if not parsed["unmappable_reason"].strip():
            errors.append("unmappable_without_reason")
        if ability["name"].strip() or ability["effect"].strip() or ability["slots"]:
            errors.append("unmappable_but_ability_filled")
        return {"errors": errors, "warnings": warnings}

    # 3. Platzhalter <-> Slots
    used = set()
    for field in ("effect", "trigger", "requirements"):
        used |= set(PLACEHOLDER.findall(ability[field]))
    slot_ids = [s["id"] for s in ability["slots"]]
    for dup in sorted({i for i in slot_ids if slot_ids.count(i) > 1}):
        errors.append(f"duplicate_slot:{dup}")
    for missing in sorted(used - set(slot_ids)):
        errors.append(f"placeholder_without_slot:{missing}")
    for unused in sorted(set(slot_ids) - used):
        errors.append(f"slot_without_placeholder:{unused}")

    # 4. Keine Balance-Zahlen
    for field in NUMBER_CHECKED:
        _check_numbers(field, ability[field], errors, warnings)
    for s in ability["slots"]:
        _check_numbers(f"slot.{s['id']}.hint", s["hint"], errors, warnings, strict=True)
        if s["kind"] in ("damage", "resistance", "weakness") and not s["damage_type"]:
            warnings.append(f"slot_without_damage_type:{s['id']}")

    if len(set(ability["traits"])) != len(ability["traits"]):
        warnings.append("duplicate_traits")
    return {"errors": errors, "warnings": warnings}
