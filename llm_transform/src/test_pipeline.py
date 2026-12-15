"""Tests fuer Extract-Metadaten, Kategorie-Partition, Kontext-Leckage und Provenance.
Kein Ollama noetig.

Aufruf (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\test_pipeline.py
"""
import csv
import json
import sys
from pathlib import Path

from context import build_context, load_config
from evalcfg import load_criteria, questions
from extract import META_KEYS, build_case
from prompts import build_messages, prompt_hash
from run import partition_by_category, run_case, schema_hash

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "ability.schema.json").read_text(encoding="utf-8"))
PROMPT = (ROOT / "prompts" / "system_zero_shot.txt").read_text(encoding="utf-8")

failed = 0
total = 0


def check(name, ok, detail=""):
    global failed, total
    total += 1
    failed += not ok
    print(f"[{'OK' if ok else 'FEHLER'}] {name}" + (f"  -> {detail}" if detail and not ok else ""))


# --- cases.csv: Spalten und Kategorien ---
with open(ROOT / "cases.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
header = set(rows[0].keys()) if rows else set()
needed = {
    "case_id", "monster_id", "source_creature_id", "target_creature_id",
    "source_ability_id", "mapping_category", "source_attribute", "source_value",
    "split", "intended_concept", "status",
}
check("cases.csv hat ID-/Kategorie-Spalten", needed <= header, sorted(needed - header))

cats = {r["mapping_category"] for r in rows}
check("cases.csv enthaelt Kat. 1 (Filter-Fixture)", "1" in cats)
check("cases.csv enthaelt Kat. 2 (Filter-Fixture)", "2" in cats)
check("cases.csv enthaelt Kat. 3 (LLM-Faelle)", "3" in cats)
check("mindestens ein Kat.-3-Fall", sum(r["mapping_category"] == "3" for r in rows) >= 1)

# --- extract: META_KEYS und build_case ---
cfg = load_config()
dnd_dir = (ROOT / cfg["paths"]["dnd_data"]).resolve()
sample = next(r for r in rows if r["case_id"] == "troll-01")
case = build_case(sample, dnd_dir)
for key in META_KEYS:
    check(f"extract liefert {key}", key in case and case[key] == sample.get(key, ""))

check("extract mapping_category=3 fuer troll-01", case["mapping_category"] == "3")
check("extract source_ability_id gesetzt", case["source_ability_id"] == "troll-rend")

# Filter-Faelle aus CSV
row_cat1 = next(r for r in rows if r["mapping_category"] == "1")
row_cat2 = next(r for r in rows if r["mapping_category"] == "2")
c1 = build_case(row_cat1, dnd_dir)
c2 = build_case(row_cat2, dnd_dir)
check("Kat.1 extract ohne monster_file_missing", "monster_file_missing" not in c1["flags"])
check("Kat.2 extract ohne monster_file_missing", "monster_file_missing" not in c2["flags"])
check("Kat.1 ohne source_value_not_in_stat_block", "source_value_not_in_stat_block" not in c1["flags"], c1["flags"])
check("Kat.2 ohne source_value_not_in_stat_block", "source_value_not_in_stat_block" not in c2["flags"], c2["flags"])

# --- partition_by_category ---
fixtures = [
    {"case_id": "a", "mapping_category": "1"},
    {"case_id": "b", "mapping_category": "2"},
    {"case_id": "c", "mapping_category": "3"},
    {"case_id": "d", "mapping_category": "3"},
    {"case_id": "e", "mapping_category": ""},
    {"case_id": "f", "mapping_category": "9"},
    {"case_id": "g", "mapping_category": 3},  # int aus JSON ok
]
buckets = partition_by_category(fixtures)
check("partition Kat.1", [c["case_id"] for c in buckets["1"]] == ["a"])
check("partition Kat.2", [c["case_id"] for c in buckets["2"]] == ["b"])
check("partition Kat.3", [c["case_id"] for c in buckets["3"]] == ["c", "d", "g"])
check("partition other", [c["case_id"] for c in buckets["other"]] == ["e", "f"])

real_cases = [build_case(r, dnd_dir) for r in rows]
real_buckets = partition_by_category(real_cases)
check(
    "echte CSV: Kat.1/2 nicht leer, Kat.3 hat LLM-Faelle",
    bool(real_buckets["1"]) and bool(real_buckets["2"]) and len(real_buckets["3"]) >= 5,
    {k: len(v) for k, v in real_buckets.items()},
)

# --- run_case lehnt Nicht-Kat.-3 ab ---
rejected = False
try:
    run_case(c1, cfg, SCHEMA, "test", "test")
except ValueError as e:
    rejected = "Kategorie 3" in str(e)
check("run_case lehnt Kat.1 ab", rejected)

# --- Kontext: IDs/Kategorie nicht im Prompt ---
ctx, meta = build_context(case, anonymize=True)
ctx_blob = json.dumps(ctx, ensure_ascii=False)
meta_keys = (
    "case_id", "monster_id", "source_creature_id", "target_creature_id",
    "source_ability_id", "mapping_category", "intended_concept", "split", "status", "flags",
)
check("build_context ohne Meta-Keys als Felder", not any(k in ctx for k in meta_keys))
# mapping_category "3" ist zu kurz fuer Substring-Suche; eindeutige Werte pruefen
unique_vals = [
    ("case_id", case["case_id"]),
    ("source_ability_id", case["source_ability_id"]),
    ("intended_concept", case["intended_concept"]),
]
leaked = [k for k, v in unique_vals if v and v in ctx_blob]
check("build_context ohne case_id/ability_id/intended_concept", not leaked, leaked)
check("build_context maskiert Monsternamen", not meta["name_leaked"])

messages = build_messages(ctx, SCHEMA, "zero_shot", exclude_monsters={"troll"}, anonymize=True)
prompt_blob = json.dumps(messages, ensure_ascii=False)
leaked_msg = [k for k, v in unique_vals if v and v in prompt_blob]
check("Prompt ohne case_id/ability_id/intended_concept", not leaked_msg, leaked_msg)
check("Prompt ohne Meta-Key-Namen als JSON-Felder", '"mapping_category"' not in prompt_blob)
check("System-Prompt: keine Reklassifikation", "Do not reclassify" in PROMPT)
check("System-Prompt: category 3", "mapping category 3" in PROMPT)
check("System-Prompt: mechanics", "mechanics" in PROMPT)
check("System-Prompt: resolution_status", "resolution_status" in PROMPT)

# --- schema_hash / prompt_hash stabil ---
h1 = schema_hash(SCHEMA)
h2 = schema_hash(SCHEMA)
check("schema_hash deterministisch", h1 == h2 and len(h1) == 12)
check("schema_hash aendert sich bei Schema-Aenderung", schema_hash({**SCHEMA, "title": "x"}) != h1)
ph1 = prompt_hash(messages)
ph2 = prompt_hash(messages)
check("prompt_hash deterministisch", ph1 == ph2 and len(ph1) == 12)

# --- Rubrik / Criteria: mapping_outcome ---
qs = questions()
check("rubric hat mapping_outcome", "mapping_outcome" in qs)
expected_vals = {
    "correctly_mapped", "correctly_rejected", "incorrectly_mapped",
    "incorrectly_rejected", "partially_mapped",
}
check("mapping_outcome hat 5 Werte", set(qs["mapping_outcome"]) == expected_vals, qs.get("mapping_outcome"))
check("rubric ohne altes mapping_decision_ok", "mapping_decision_ok" not in qs)
crit = load_criteria()
mo = crit["metrics"].get("mapping_outcome", {})
check("criteria.mapping_outcome source=review", mo.get("source") == "review")
check(
    "criteria.mapping_outcome good-Werte in Rubrik",
    set(mo.get("good", [])).issubset(expected_vals),
    mo.get("good"),
)

print(f"\n{total - failed}/{total} Tests bestanden.")
sys.exit(1 if failed else 0)
