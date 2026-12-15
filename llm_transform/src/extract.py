"""S1: cases.csv -> pro Fall die festen Stat-Block-Felder + bereinigte description.

Aufruf (Repo-Root, .venv aktiv):
    python llm_transform/src/extract.py
Ausgabe: llm_transform/data/cases_extracted.jsonl (eine Zeile pro Fall)

BASIS: Das LLM bekommt spaeter den GANZEN bereinigten description-Text und waehlt
       selbst, welcher Teil zur Faehigkeit gehoert.
ERWEITERUNG: Absatz zur Faehigkeit gezielt suchen (Regex/Abschnittsgrenzen) und nur
       diesen uebergeben. Grund: kuerzerer Kontext, weniger Rauschen. Wirkung in der
       Ablation getrennt messen.
"""

import csv
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent  # .../llm_transform
BOILERPLATE = "The Hypertext d20 SRD"
CONTEXT_KEYS = ["Size/Type", "Special Attacks", "Special Qualities", "Full Attack", "Space/Reach"]
# Metadaten aus cases.csv (IDs + Kategorie). Gehen NICHT ins LLM-Prompt (siehe context.py).
META_KEYS = (
    "case_id", "monster_id", "source_creature_id", "target_creature_id",
    "source_ability_id", "mapping_category", "split", "status",
    "source_attribute", "source_value", "intended_concept",
)


def clean(text: str) -> str:
    """Entfernt Lizenz-Boilerplate und Zeilenumbrueche, die durch Links entstanden sind."""
    text = text.split(BOILERPLATE)[0]
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\(\s+", "(", text)       # "( Ex )" -> "(Ex)"
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return text.strip()


def load_monster(dnd_dir: Path, monster_id: str) -> dict:
    # BASIS: Dateiname dnd35_<monster_id>.json.
    # ERWEITERUNG: anderes Datenformat von Teil 1 -> nur diese Funktion anpassen.
    return json.loads((dnd_dir / f"dnd35_{monster_id}.json").read_text(encoding="utf-8"))


def build_case(row: dict, dnd_dir: Path) -> dict:
    flags = []
    base = {k: row.get(k, "") for k in META_KEYS}
    try:
        monster = load_monster(dnd_dir, row["monster_id"])
    except FileNotFoundError:
        return {**base, "stat_block_fields": {}, "description": "", "description_chars": 0,
                "flags": ["monster_file_missing"]}

    sb = monster.get("stat_block", {})
    fields = {}
    for key in CONTEXT_KEYS:
        if key not in sb:
            flags.append(f"missing_key:{key}")
        fields[key] = [clean(v) for v in sb.get(key, [])]

    description = clean(monster.get("description", ""))

    # source_value muss im angegebenen Feld stehen (sonst Tippfehler in cases.csv).
    attr_text = " ".join(clean(v) for v in sb.get(row["source_attribute"], []))
    if row["source_value"].lower() not in attr_text.lower():
        flags.append("source_value_not_in_stat_block")

    # Hinweis, kein Abbruch: Begriff kommt im Beschreibungstext nicht vor.
    term = re.split(r"\s+\d", row["source_value"])[0].lower()
    if term not in description.lower():
        flags.append("term_not_in_description")

    return {**base, "stat_block_fields": fields, "description": description,
            "description_chars": len(description), "flags": flags}


def main() -> int:
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    dnd_dir = (ROOT / cfg["paths"]["dnd_data"]).resolve()
    with open(ROOT / cfg["paths"]["cases"], newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    cases = [build_case(r, dnd_dir) for r in rows]

    out = ROOT / cfg["paths"]["cases_extracted"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n", encoding="utf-8")

    for c in cases:
        print(f"{c['case_id']:<14} chars={c['description_chars']:<6} flags={c['flags'] or 'ok'}")
    print(f"\n{len(cases)} Faelle -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
