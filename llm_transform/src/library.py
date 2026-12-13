"""Bibliothek (library/): Beispiele, Regelkarte, Kandidaten. Nur Daten, kein Code in library/.

Wer die Daten ersetzt, aendert nur die Dateien in library/ (siehe library/README.md) und prueft
sie mit check_library.py.

Leckageschutz: Beispiele duerfen nie vom Monster des aktuellen Falls und nie von einem
test-Monster stammen (excluded_monsters / select_examples).
"""
import copy
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/
LIB = ROOT / "library"
FILES = ("examples_dev.json", "pf2e_rules.md", "candidates.json")


def _read_json(name):
    return json.loads((LIB / name).read_text(encoding="utf-8"))


def load_examples():
    return _read_json("examples_dev.json")["examples"]


def load_candidates():
    return _read_json("candidates.json")["candidates"]


def load_rules():
    """(Regeltext ohne HTML-Kommentare, status)."""
    raw = (LIB / "pf2e_rules.md").read_text(encoding="utf-8")
    m = re.search(r"<!--\s*status:\s*(\w+)", raw)
    status = m.group(1) if m else "unknown"
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S).strip()
    return text, status


def library_hash():
    h = hashlib.sha256()
    for name in FILES:
        h.update((LIB / name).read_bytes())
    return h.hexdigest()[:12]


def case_splits(cases_csv=None):
    """{monster_id: set(splits)} aus cases.csv."""
    out = {}
    with Path(cases_csv or ROOT / "cases.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out.setdefault(row["monster_id"], set()).add(row["split"])
    return out


def excluded_monsters(case_monster, splits=None):
    """Monster, die nicht als Beispiel dienen duerfen: der aktuelle Fall und alle test-Monster."""
    splits = case_splits() if splits is None else splits
    return {case_monster} | {m for m, s in splits.items() if "test" in s}


def select_examples(exclude_monsters=()):
    return [e for e in load_examples() if e["monster"] not in set(exclude_monsters)]


def schema_with_candidates(schema, candidates):
    """Schema-Kopie mit Pflichtfeld candidate_id (Enum: 'none' + IDs der Bibliothek)."""
    out = copy.deepcopy(schema)
    out["properties"]["candidate_id"] = {
        "type": "string",
        "enum": ["none"] + [c["id"] for c in candidates],
        "description": "Id of the matching library ability, or 'none' if no library ability matches.",
    }
    out["required"] = list(out["required"]) + ["candidate_id"]
    return out


def apply_candidate(parsed, candidates):
    """Wurde eine Bibliotheksfaehigkeit gewaehlt, ersetzt ihr Eintrag die Felder des Modells.
    Der urspruengliche Modell-Output bleibt im Run-Log (attempts[].raw) erhalten."""
    cid = parsed.get("candidate_id", "none")
    if cid == "none":
        return parsed
    cand = next((c for c in candidates if c["id"] == cid), None)
    if cand is None:
        return parsed
    out = copy.deepcopy(parsed)
    out["status"] = "mapped"
    out["ability"] = copy.deepcopy(cand["ability"])
    out["unmappable_reason"] = ""
    if not out["preserved_function"].strip():
        out["preserved_function"] = cand.get("preserved_function", "")
    return out


def library_usage(strategy, use_candidates, exclude_monsters):
    """Was ein Lauf an Bibliotheksdaten benutzt (fuers Log); demo_entries > 0 = nicht fuer den Bericht."""
    examples, demo, rules = [], 0, False
    if strategy in ("few_shot", "few_shot_rules"):
        used = select_examples(exclude_monsters)
        examples = [e["id"] for e in used]
        demo += sum(e["status"] == "demo" for e in used)
    if strategy == "few_shot_rules":
        rules = True
        demo += load_rules()[1] == "demo"
    if use_candidates:
        demo += sum(c["status"] == "demo" for c in load_candidates())
    return {
        "hash": library_hash(),
        "examples": examples,
        "rules": rules,
        "candidates": bool(use_candidates),
        "demo_entries": int(demo),
    }
