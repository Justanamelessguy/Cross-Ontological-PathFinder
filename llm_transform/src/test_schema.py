"""S2-Test: prueft, dass das Schema selbst gueltig ist und gute/schlechte
Beispiele richtig erkannt werden. Kein Ollama noetig.

Aufruf (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\test_schema.py
"""
import copy
import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator
from validate import empty_mechanics

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "ability.schema.json").read_text(encoding="utf-8"))

VALID_MAPPED = {
    "status": "mapped",
    "ability": {
        "name": "Rend",
        "action_type": "free-action",
        "traits": [],
        "frequency": "",
        "requirements": "",
        "trigger": "Du triffst ein Ziel mit beiden Klauen-Strikes im selben Zug.",
        "effect": "Du reisst am Ziel und fuegst ihm [[DAMAGE_1]] zu.",
        "saving_throw": "",
        "slots": [
            {
                "id": "DAMAGE_1",
                "kind": "damage",
                "damage_type": "slashing",
                "hint": "zusaetzlicher Schaden, ungefaehr ein Klauen-Strike",
                "meaning": "bonus damage after two claw Strikes",
                "resolution_status": "pending",
                "required": True,
            }
        ],
        "mechanics": {
            "targets": "the same enemy hit by two claw Strikes",
            "range": "",
            "area": "",
            "save_outcomes": {
                "critical_success": "",
                "success": "",
                "failure": "",
                "critical_failure": "",
            },
            "conditions": [],
            "damage_effects": [
                {
                    "placeholder": "[[DAMAGE_1]]",
                    "damage_type": "slashing",
                    "when": "after two claw Strikes hit",
                }
            ],
            "immunities_exceptions": "",
            "restrictions": "",
        },
    },
    "preserved_function": "Bonusschaden nach zwei Klauentreffern.",
    "unmappable_reason": "",
}

VALID_UNMAPPABLE = {
    "status": "unmappable",
    "ability": {
        "name": "",
        "action_type": "",
        "traits": [],
        "frequency": "",
        "requirements": "",
        "trigger": "",
        "effect": "",
        "saving_throw": "",
        "slots": [],
        "mechanics": empty_mechanics(),
    },
    "preserved_function": "",
    "unmappable_reason": "Keine Entsprechung in PF2e.",
}


def mutate(base, fn):
    obj = copy.deepcopy(base)
    fn(obj)
    return obj


CASES = [
    ("gueltig: mapped (Rend)", VALID_MAPPED, True),
    ("gueltig: unmappable", VALID_UNMAPPABLE, True),
    (
        "ungueltig: status unbekannt",
        mutate(VALID_MAPPED, lambda o: o.update(status="maybe")),
        False,
    ),
    (
        "ungueltig: action_type unbekannt",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(action_type="bonus-action")),
        False,
    ),
    (
        "ungueltig: Pflichtfeld fehlt (effect)",
        mutate(VALID_MAPPED, lambda o: o["ability"].pop("effect")),
        False,
    ),
    (
        "ungueltig: zusaetzliches Feld",
        mutate(VALID_MAPPED, lambda o: o.update(comment="hallo")),
        False,
    ),
    (
        "ungueltig: Trait nicht in Whitelist",
        mutate(VALID_MAPPED, lambda o: o["ability"].update(traits=["spooky"])),
        False,
    ),
    (
        "ungueltig: Slot-ID ohne Muster",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(id="damage1")),
        False,
    ),
    (
        "ungueltig: Slot-kind unbekannt",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(kind="magic")),
        False,
    ),
    (
        "ungueltig: Slot ohne resolution_status",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].pop("resolution_status")),
        False,
    ),
    (
        "ungueltig: Slot ohne meaning",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].pop("meaning")),
        False,
    ),
    (
        "ungueltig: mechanics fehlt",
        mutate(VALID_MAPPED, lambda o: o["ability"].pop("mechanics")),
        False,
    ),
    (
        "ungueltig: resolution_status unbekannt",
        mutate(VALID_MAPPED, lambda o: o["ability"]["slots"][0].update(resolution_status="done")),
        False,
    ),
]


def main():
    Draft7Validator.check_schema(SCHEMA)
    print("Schema ist gueltiges Draft-7-JSON-Schema.")
    validator = Draft7Validator(SCHEMA)
    failed = 0
    for name, obj, expected_valid in CASES:
        errors = list(validator.iter_errors(obj))
        ok = (not errors) == expected_valid
        failed += not ok
        print(f"[{'OK' if ok else 'FEHLER'}] {name}")
        if not ok:
            for e in errors:
                print("     ", e.message)
    print(f"\n{len(CASES) - failed}/{len(CASES)} Tests bestanden.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
