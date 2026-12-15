"""S3: Kontext-Builder.

Baut aus einem extrahierten Fall (cases_extracted.jsonl) den Kontext, den das
LLM sieht. Der Monstername wird maskiert (anonymize=true).

BASIS:       Quellfaehigkeit, Statblock-Felder, Beschreibung mit maskiertem Namen.
ERWEITERUNG: PF2e-Level, Rolle, PF2e-Angriffe des Monsters (Teil 3),
             Benchmark-Werte, Kandidatenliste (siehe build_context, Parameter extra).

Das LLM sieht NIE: monster_id, case_id, intended_concept, split, status, flags,
source_creature_id, target_creature_id, source_ability_id, mapping_category.
(intended_concept ist die menschliche Loesungsidee und wuerde die Antwort verraten.
IDs gehoeren nur ins Run-Log fuer die Evaluation, nicht in den Prompt.)

Test (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\context.py
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/

SINGULAR = "[MONSTER]"
PLURAL = "[MONSTERS]"


def load_config(path=None):
    path = path or ROOT / "config.yaml"
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def mask_name(text, monster_id):
    """Ersetzt den Monsternamen (Singular/Plural, beliebige Gross-/Kleinschreibung).

    Rueckgabe: (maskierter Text, Anzahl Ersetzungen).
    BASIS: einfache Wortgrenzen-Ersetzung auf Basis von monster_id.
    Grenze: Lore ("Trolls speak Giant") verraet den Typ trotzdem teilweise.
    """
    name = re.escape(monster_id.replace("_", " "))
    count = 0

    def plural_sub(m):
        nonlocal count
        count += 1
        return PLURAL

    def singular_sub(m):
        nonlocal count
        count += 1
        return SINGULAR

    # Plural zuerst (sonst bleibt bei "Trolls" ein "s" uebrig)
    text = re.sub(rf"\b{name}(?:s|es)\b", plural_sub, text, flags=re.IGNORECASE)
    text = re.sub(rf"\b{name}\b", singular_sub, text, flags=re.IGNORECASE)

    # Doppelter Titel am Anfang: "[MONSTER] [MONSTERS] walk ..." -> "[MONSTERS] walk ..."
    text = re.sub(
        rf"^{re.escape(SINGULAR)} (?={re.escape(SINGULAR)}|{re.escape(PLURAL)})", "", text
    )
    return text, count


def _flatten(value):
    """stat_block_fields enthaelt Listen von Strings -> ein String."""
    if isinstance(value, list):
        return "; ".join(str(v) for v in value)
    return str(value)


def build_context(case, anonymize=True, extra=None):
    """case: ein Eintrag aus cases_extracted.jsonl.

    extra (ERWEITERUNG): optionales Dict, z. B. {"pf2e_level": 7, "role": "brute"}.
    Wird unveraendert unter "extra" angehaengt (BASIS: None).

    Rueckgabe: (ctx, meta). ctx geht in den Prompt, meta nur ins Log.
    """
    monster_id = case["monster_id"]
    total = 0

    def prep(text):
        nonlocal total
        if not anonymize:
            return text
        masked, n = mask_name(text, monster_id)
        total += n
        return masked

    ctx = {
        "source_attribute": case["source_attribute"],
        "source_value": prep(case["source_value"]),
        "stat_block": {k: prep(_flatten(v)) for k, v in case["stat_block_fields"].items()},
        "description": prep(case["description"]),
    }
    if extra:
        ctx["extra"] = extra

    name = monster_id.replace("_", " ").lower()
    leaked = bool(anonymize) and name in json.dumps(ctx, ensure_ascii=False).lower()
    meta = {"anonymized": anonymize, "name_replacements": total, "name_leaked": leaked}
    return ctx, meta


def main():
    cfg = load_config()
    anonymize = cfg["pipeline"]["anonymize"]
    path = ROOT / cfg["paths"]["cases_extracted"]
    lines = path.read_text(encoding="utf-8").splitlines()
    failed = 0
    for line in lines:
        case = json.loads(line)
        ctx, meta = build_context(case, anonymize=anonymize)
        ok = not meta["name_leaked"]
        failed += not ok
        print(
            f"{case['case_id']:<14} ersetzt={meta['name_replacements']:<3} "
            f"{'OK' if ok else 'NAME NOCH DRIN'}"
        )
    first = json.loads(lines[0])
    ctx, _ = build_context(first, anonymize=anonymize)
    print("\nBeispiel (erste 300 Zeichen Beschreibung):")
    print(ctx["description"][:300])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
