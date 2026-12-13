"""Tests fuer library.py, prompts.py (Strategien) und check_library.py - ohne Modell.

Aufruf (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\test_library.py
"""
import json
from pathlib import Path

from check_library import check
from library import (
    apply_candidate, excluded_monsters, library_usage, load_candidates, load_examples,
    schema_with_candidates, select_examples,
)
from prompts import build_messages
from validate import validate

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "ability.schema.json").read_text(encoding="utf-8"))
CTX = {
    "source_attribute": "Special Attack",
    "source_value": "Rend 2d6+9",
    "stat_block": {"size": "Large"},
    "description": "[MONSTER] rends.",
}
CASE_MONSTER = "troll"
EXCL = {CASE_MONSTER}

checks = []


def t(name, ok):
    checks.append(ok)
    print(("OK   " if ok else "FAIL ") + name)


# Leckageschutz
t("aktueller Fall wird ausgeschlossen", "ghoul" not in {e["monster"] for e in select_examples({"ghoul"})})
t("test-Monster werden ausgeschlossen",
  excluded_monsters("troll", {"troll": {"dev"}, "orc": {"test"}}) == {"troll", "orc"})

# Prompts
base = build_messages(CTX, SCHEMA, "zero_shot", EXCL)
fs = build_messages(CTX, SCHEMA, "few_shot", EXCL)
fsr = build_messages(CTX, SCHEMA, "few_shot_rules", EXCL)
n_ex = len(select_examples(EXCL))
t("zero_shot: system + user", len(base) == 2)
t("few_shot: system + 2 Nachrichten je Beispiel + user", len(fs) == 2 + 2 * n_ex)
t("few_shot: letzte Nachricht ist der Fall", fs[-1]["role"] == "user" and "Rend" in fs[-1]["content"])
t("few_shot_rules: Regeln im System-Prompt", len(fsr[0]["content"]) > len(fs[0]["content"]) and "<!--" not in fsr[0]["content"])
t("few_shot: Beispielantworten sind gueltiges JSON", all(json.loads(m["content"]) for m in fs if m["role"] == "assistant"))
t("Beispielmonster im Beispieltext maskiert",
  all(e["monster"].lower() not in m["content"].lower()
      for e in select_examples(EXCL) for m in fs[1:-1] if m["role"] == "user"))

# Kandidaten
cands = load_candidates()
cschema = schema_with_candidates(SCHEMA, cands)
t("Schema mit candidate_id", "candidate_id" in cschema["required"] and "none" in cschema["properties"]["candidate_id"]["enum"])
t("Original-Schema unveraendert", "candidate_id" not in SCHEMA["properties"])
cmsgs = build_messages(CTX, cschema, "zero_shot", EXCL, candidates=cands)
t("Kandidatenliste im System-Prompt", all(c["id"] in cmsgs[0]["content"] for c in cands))
cfs = build_messages(CTX, cschema, "few_shot", EXCL, candidates=cands)
t("few_shot + candidates: Beispielantworten haben candidate_id none",
  all(json.loads(m["content"])["candidate_id"] == "none" for m in cfs if m["role"] == "assistant"))

pick = cands[0]
model_out = {"status": "unmappable", "ability": {}, "preserved_function": "", "unmappable_reason": "x", "candidate_id": pick["id"]}
applied = apply_candidate(model_out, cands)
t("apply_candidate ersetzt Faehigkeit", applied["status"] == "mapped" and applied["ability"]["name"] == pick["ability"]["name"])
t("apply_candidate: none laesst Output unveraendert", apply_candidate({**model_out, "candidate_id": "none"}, cands)["status"] == "unmappable")

# Bibliothek
errors, _warn, _s = check(SCHEMA)
t("check_library: ausgelieferte Daten ohne Fehler", not errors)
u = library_usage("few_shot_rules", True, EXCL)
t("library_usage zaehlt Demo-Eintraege", u["demo_entries"] > 0 and u["rules"] and u["candidates"])
t("library_usage zero_shot ohne Bibliothek", library_usage("zero_shot", False, EXCL)["demo_entries"] == 0)

print(f"\n{sum(checks)}/{len(checks)} bestanden")
raise SystemExit(0 if all(checks) else 1)
