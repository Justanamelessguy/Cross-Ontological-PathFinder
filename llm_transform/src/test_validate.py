"""S6-Test: prueft den Validator mit gueltigen und fehlerhaften Beispielen.
Kein Ollama noetig.

Aufruf (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\test_validate.py
"""
import json
import sys
from pathlib import Path

from test_schema import VALID_MAPPED, VALID_UNMAPPABLE, mutate
from validate import validate

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "ability.schema.json").read_text(encoding="utf-8"))

# (Name, Objekt, erwarteter Fehlercode-Teil oder None = muss gueltig sein)
CASES = [
    ("gueltig: mapped", VALID_MAPPED, None),
    ("gueltig: unmappable", VALID_UNMAPPABLE, None),
    (
        "Fehler: Zahl im hint (echter Fund aus troll-01)",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(hint="approximately 2d6+9")),
        "number_leak",
    ),
    (
        "Fehler: nackte Zahl im hint (echter Fund aus zelekhut-02)",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(hint="10")),
        "number_leak",
    ),
    (
        "Fehler: deutsche Einheit im hint (echter Fund aus troll-02)",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(hint="ungefaehr 3-6 Minuten")),
        "number_leak",
    ),
    (
        "Fehler: deutsche Einheit im Effekt",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(effect="Waechst in 3 Minuten nach [[DAMAGE_1]].")),
        "number_leak",
    ),
    (
        "gueltig: Strukturzahl im Effekt nur Warnung (kein Fehler)",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(effect="Greift mit 2 Klauen an [[DAMAGE_1]].")),
        None,
    ),
    (
        "Fehler: DC im Effekt",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(effect="Save DC 22 or [[DAMAGE_1]].")),
        "number_leak",
    ),
    (
        "Fehler: Platzhalter ohne Slot",
        mutate(
            VALID_MAPPED,
            lambda o: o["ability"].update(effect="Reisst [[DAMAGE_2]] heraus [[DAMAGE_1]]."),
        ),
        "placeholder_without_slot",
    ),
    (
        "Fehler: Slot ohne Platzhalter",
        mutate(
            VALID_MAPPED,
            lambda o: (
                o["ability"].update(effect="Reisst am Ziel."),
                o["ability"]["mechanics"].update(damage_effects=[]),
            ),
        ),
        "slot_without_placeholder",
    ),
    (
        "Fehler: unmappable ohne Grund",
        mutate(VALID_UNMAPPABLE, lambda o: o.update(unmappable_reason="")),
        "unmappable_without_reason",
    ),
    (
        "Fehler: mapped ohne Name",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(name="")),
        "mapped_but_empty",
    ),
    (
        "Fehler: Schema (falscher Aktionstyp)",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(action_type="bonus")),
        "schema:",
    ),
    (
        "Fehler: Slot ohne meaning",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(meaning="")),
        "slot_missing_meaning",
    ),
    (
        "Fehler: Slot zu frueh resolved",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(resolution_status="resolved")),
        "slot_resolved_too_early",
    ),
    (
        "Fehler: Platzhalter nur in mechanics.range",
        mutate(
            VALID_MAPPED,
            lambda o: (
                o["ability"].update(effect="Reisst am Ziel.", slots=[]),
                o["ability"]["mechanics"].update(range="[[RANGE_1]]", damage_effects=[]),
            ),
        ),
        "placeholder_without_slot",
    ),
    (
        "Fehler: Zahl in mechanics.area",
        mutate(VALID_MAPPED, lambda o: o["ability"]["mechanics"].update(area="30 feet cone")),
        "number_leak",
    ),
    (
        "Fehler: unmappable mit gefuelltem mechanics",
        mutate(
            VALID_UNMAPPABLE,
            lambda o: o["ability"]["mechanics"].update(targets="one creature"),
        ),
        "unmappable_but_ability_filled",
    ),
    (
        "Fehler: Zahl in slot.meaning",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(meaning="about 2d6 damage")),
        "number_leak",
    ),
    (
        "Fehler: Condition ohne Name",
        mutate(
            VALID_MAPPED,
            lambda o: o["ability"]["mechanics"].update(
                conditions=[{"name": "", "value": "", "duration": "[[DURATION_1]]"}]
            ),
        ),
        "condition_missing_name",
    ),
]


def main():
    failed = 0
    for name, obj, expect in CASES:
        res = validate(obj, SCHEMA)
        ok = (not res["errors"]) if expect is None else any(expect in e for e in res["errors"])
        failed += not ok
        print(f"[{'OK' if ok else 'FEHLER'}] {name}" + ("" if ok else f"  -> {res}"))
    print(f"\n{len(CASES) - failed}/{len(CASES)} Tests bestanden.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
