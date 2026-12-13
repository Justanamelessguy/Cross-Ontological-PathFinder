"""Prueft die Dateien in library/ (Beispiele, Regelkarte, Kandidaten) vor der Abgabe.

Aufruf (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\check_library.py
Exit-Code 0 = keine Fehler (Warnungen sind erlaubt), 1 = mindestens ein Fehler.
"""
import json
import sys
from pathlib import Path

from context import load_config
from library import case_splits, load_candidates, load_examples, load_rules
from validate import validate

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/
STATUSES = ("demo", "reviewed")


def wrap(ability, preserved=""):
    """Kandidat -> vollstaendiges Ergebnis-Objekt, damit der normale Validator greift."""
    return {"status": "mapped", "ability": ability, "preserved_function": preserved or "x", "unmappable_reason": ""}


def check_status(kind, entry, errors):
    status = entry.get("status")
    if status not in STATUSES:
        errors.append(f"{kind} {entry.get('id')}: status muss {STATUSES} sein, ist '{status}'")
    if status == "reviewed" and not entry.get("reviewed_by", "").strip():
        errors.append(f"{kind} {entry.get('id')}: status=reviewed braucht reviewed_by")


def check(schema):
    errors, warnings = [], []
    splits = case_splits()

    # Beispiele
    examples = load_examples()
    ids = [e.get("id") for e in examples]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"Beispiel {dup}: id kommt mehrfach vor")
    for e in examples:
        eid = e.get("id", "?")
        check_status("Beispiel", e, errors)
        for key in ("monster", "source", "answer"):
            if key not in e:
                errors.append(f"Beispiel {eid}: Feld '{key}' fehlt")
        if "source" in e:
            for key in ("attribute", "value", "text"):
                if not str(e["source"].get(key, "")).strip():
                    errors.append(f"Beispiel {eid}: source.{key} fehlt oder ist leer")
        if e.get("monster") in splits:
            errors.append(
                f"Beispiel {eid}: Monster '{e['monster']}' steht in cases.csv "
                f"(split={sorted(splits[e['monster']])}); Beispiele muessen von anderen Monstern stammen (Leckage)"
            )
        if "answer" in e:
            res = validate(e["answer"], schema)
            errors += [f"Beispiel {eid}: Antwort ungueltig: {m}" for m in res["errors"]]
            warnings += [f"Beispiel {eid}: {m}" for m in res["warnings"]]

    # Kandidaten
    candidates = load_candidates()
    cids = [c.get("id") for c in candidates]
    for dup in sorted({i for i in cids if cids.count(i) > 1}):
        errors.append(f"Kandidat {dup}: id kommt mehrfach vor")
    for c in candidates:
        cid = c.get("id", "?")
        check_status("Kandidat", c, errors)
        for key in ("name", "summary", "ability"):
            if not c.get(key):
                errors.append(f"Kandidat {cid}: Feld '{key}' fehlt oder ist leer")
        if "ability" in c:
            res = validate(wrap(c["ability"], c.get("preserved_function", "")), schema)
            errors += [f"Kandidat {cid}: Faehigkeit ungueltig: {m}" for m in res["errors"]]
            warnings += [f"Kandidat {cid}: {m}" for m in res["warnings"]]

    # Regelkarte
    rules, rules_status = load_rules()
    if rules_status not in STATUSES:
        errors.append(f"pf2e_rules.md: erste Zeile muss '<!-- status: demo -->' oder '<!-- status: reviewed -->' sein")
    if len(rules) < 200:
        warnings.append("pf2e_rules.md ist sehr kurz")

    summary = {
        "examples": (len(examples), sum(e.get("status") == "demo" for e in examples)),
        "candidates": (len(candidates), sum(c.get("status") == "demo" for c in candidates)),
        "rules_status": rules_status,
    }
    return errors, warnings, summary


def main():
    cfg = load_config()
    schema = json.loads((ROOT / cfg["paths"]["schema"]).read_text(encoding="utf-8"))
    errors, warnings, s = check(schema)

    print(f"Beispiele:  {s['examples'][0]} ({s['examples'][1]} davon demo)")
    print(f"Kandidaten: {s['candidates'][0]} ({s['candidates'][1]} davon demo)")
    print(f"Regelkarte: status={s['rules_status']}")
    for w in warnings:
        print("WARNUNG:", w)
    for e in errors:
        print("FEHLER: ", e)
    demo = s["examples"][1] + s["candidates"][1] + (s["rules_status"] == "demo")
    if demo:
        print(f"\nHinweis: {demo} Eintraege/Dateien sind noch 'demo'. Laeufe damit nicht als Ergebnis im Bericht verwenden.")
    print("\nErgebnis:", "OK" if not errors else f"{len(errors)} Fehler")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
