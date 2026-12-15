# llm_transform: LLM-gestützte Transformation (Kategorie 3)

D&D-3.5-Spezialfähigkeiten (z. B. Rend, Paralyse, Regeneration) werden mit einem lokalen LLM (Ollama) in eine
strukturierte PF2e-Fähigkeit überführt.

**Wichtigste Idee:** Das LLM liefert nur **Struktur und Text**. Balancing-Zahlen (Schaden, SG, Heilung, Dauer,
Resistenz) lässt es als Platzhalter `[[DC_1]]` stehen und beschreibt sie in `slots`. Die Werte kommen später aus
den Tabellen der Kollegen. Ein Validator prüft, dass keine Zahlen durchrutschen.

**Stand:** Feedback aus [`../feedback_LLM.md`](../feedback_LLM.md) ist umgesetzt (nur Kat. 3, IDs, `mechanics`/Slot-Metadaten,
`mapping_outcome`, Provenance). Baseline läuft Ende zu Ende. Getestet auf 5 LLM-Pilotfällen plus 2 Filter-Fixtures Kat. 1/2
(Funktionstest, keine belastbaren Zahlen). `library/` ist noch `demo`. Variante `candidates` ist deaktiviert (Teamentscheid B).

## Einstiege

| Ich will … | Lies |
|---|---|
| verstehen, wie es läuft / etwas einstellen | diese Datei |
| Beispiele, Regelkarte, Standardfähigkeiten liefern | [`library/README.md`](library/README.md) |
| testen, bewerten, Schwellen/Varianten ändern | [`eval/README.md`](eval/README.md) |
| wissen, welche Quellen wir wofür belegen können | [`QUELLEN.md`](QUELLEN.md) |
| Stand **nach** Feedback (Präsentation) | [`BERICHT_stand_nach_feedback.md`](BERICHT_stand_nach_feedback.md) |
| Stand vor Feedback (Archiv) | [`BERICHT_stand_vor_feedback.md`](BERICHT_stand_vor_feedback.md) |

## Ablauf

```
cases.csv (IDs + mapping_category)
    ──► extract.py ──► data/cases_extracted.jsonl
                              │
                              ▼
              run.py: partition_by_category → nur mapping_category=3 ans LLM
                              │
                              ▼
              context.py  (ohne IDs/Namen; [MONSTER]-Maskierung)
                              │
                              ▼
              prompts.py  (zero_shot | few_shot | few_shot_rules; Candidates optional/aus)
                              │
                              ▼
              model.py    (Ollama, Schema als `format`, Seed 42, Temperatur 0)
                              │
                              ▼
              validate.py / repair.py  (Schema, Slots, mechanics, keine Zahlen)
                              │
                              ▼
              logs/runs.jsonl   (IDs + Hashes + Versuche)
                              │
              review_sheet.py ──► review/*.csv  ──► Mensch (inkl. mapping_outcome)
                              │
              summarize.py · agreement.py · evaluate.py
```

Was jeder Schritt tut:

1. **`extract.py`**: liest `cases.csv` inkl. IDs und `mapping_category`, dazu D&D-Stat-Block und bereinigte Beschreibung.
2. **`run.py` / Partition**: nur Fälle mit `mapping_category=3` gehen ins LLM; Kat. 1/2 werden geloggt und übersprungen.
3. **`context.py`**: baut den Prompt-Kontext. IDs, `mapping_category`, `intended_concept` u. a. gehen **nie** ins Modell. Monstername → `[MONSTER]`.
4. **`prompts.py`**: Systemanweisung (`prompts/system_zero_shot.txt`, inkl. „Do not reclassify“) plus Schema; je nach Strategie Beispiele/Regelkarte; Kandidatenliste nur wenn `use_candidates` an.
5. **`model.py`**: Ollama `/api/chat`, Antwortform über `ability.schema.json`, Digest und Token im Log.
6. **`validate.py`**: Schema, `mapped`/`unmappable`-Regeln, Platzhalter ↔ Slots (auch in `mechanics`), Slot-Metadaten, Zahlen-Lecks.
7. **`repair.py`**: optional (`max_tries`): Fehlerliste zurück ans Modell. Status: `ok`, `validation_failed`, `model_error`.
8. **`run.py`**: hängt je Fall eine Zeile an `logs/runs.jsonl` (IDs, Variante, `prompt_hash`/`schema_hash`/`eval_hash`, Attempts).
9. **Review/Auswertung**: Rubrik inkl. `mapping_outcome`; `evaluate.py` vergleicht Varianten und Schwellen aus `eval/criteria.yaml`.

### Ergebnisformat (kurz)

`status` = `mapped` oder `unmappable`. Bei `mapped` enthält `ability`: Name, Aktionstyp, Traits, Häufigkeit,
Voraussetzung, Auslöser, Effekt (Prosa mit `[[ID]]`), Rettungswurf, `slots` (id, kind, damage_type, hint,
**meaning**, **resolution_status**, **required**) und **`mechanics`** (targets, range, area, save_outcomes,
conditions, damage_effects, immunities_exceptions, restrictions). Dazu `preserved_function` und
`unmappable_reason`. Details: `schema/ability.schema.json`.
## Schnellstart (PowerShell, Repo-Root)

```powershell
# einmalig
python -m venv .venv
.\.venv\Scripts\pip install -r llm_transform\requirements.txt
ollama pull llama3.1:8b            # Ollama muss laufen

# prüfen, dass alles verbunden ist
.\.venv\Scripts\python.exe llm_transform\src\smoke_test.py

# Daten erzeugen (monster_data/ liegt nicht im Git; data/ wird neu erzeugt)
.\.venv\Scripts\python.exe llm_transform\src\extract.py

# Lauf
.\.venv\Scripts\python.exe llm_transform\src\run.py --variant baseline
.\.venv\Scripts\python.exe llm_transform\src\summarize.py
```

Weitere Befehle (Reviews, Auswertung): `eval/README.md`.

### Tests (ohne Modell, laufen in Sekunden)

```powershell
.\.venv\Scripts\python.exe llm_transform\src\test_schema.py
.\.venv\Scripts\python.exe llm_transform\src\test_validate.py
.\.venv\Scripts\python.exe llm_transform\src\test_pipeline.py     # Partition, IDs, Leckage, Outcomes
.\.venv\Scripts\python.exe llm_transform\src\test_agreement.py
.\.venv\Scripts\python.exe llm_transform\src\test_library.py
.\.venv\Scripts\python.exe llm_transform\src\check_library.py     # prüft library/
```

## Wo kann ich was ändern? (Stellschrauben)

**Grundregel:** Pro Experiment genau **eine** Änderung, und zwar als Variante in `eval/variants.yaml`, nicht in der
Baseline. Optimiert wird nur anhand von `dev`-Fällen; `test`-Fälle erst am Ende einmal.

| Ziel | Wo | Wert / Hinweis |
|---|---|---|
| Modell wechseln | `config.yaml` → `model.name` oder `run.py --model X` | z. B. `llama3:8b` (vorher `ollama pull`) |
| Reproduzierbarkeit | `config.yaml` → `model.options.temperature`, `seed` | Basis 0 und 42, nicht ändern |
| Mehr Kontext | `config.yaml` → `model.options.num_ctx` | Basis 8192; mehr braucht mehr VRAM (8 GB GPU) |
| Antwort abgeschnitten | `num_predict` in `src/model.py` | derzeit 1024; im Log erscheint `done_reason` |
| Reparaturversuche | `pipeline.max_tries` oder Variante `repair` | 0 = aus, 2 = Rückmeldung an das Modell |
| Strategie | `pipeline.strategy` oder Variante | `zero_shot`, `few_shot`, `few_shot_rules` |
| Kandidatenauswahl | `pipeline.use_candidates` / Variante `candidates` | **derzeit aus** (`enabled: false` in `variants.yaml`); Code/JSON bleiben |
| Name im Prompt | `pipeline.anonymize` oder Variante `no_name` | `false` = Sensitivitätstest |
| Anweisung ans Modell | `prompts/system_zero_shot.txt` | 9 Regeln; Text Englisch; keine Reklassifikation |
| Kandidaten-Anweisung | `prompts/candidates_addon.txt` | nur relevant wenn Candidates an |
| Beispiele, Regelkarte, Kandidaten | `library/*` | siehe `library/README.md` (Demo) |
| Erlaubte Werte / `mechanics` | `schema/ability.schema.json` | mit Team abstimmen; danach `check_library.py` |
| Strenge des Validators | `src/validate.py` | Würfel, SG, Einheiten, Slot-/Mechanics-Regeln |
| Fälle (dev/test) | `cases.csv` + `mapping_category`, danach `extract.py` | mind. 30 Kat.-3-Fälle für belastbare Aussagen |
| Review-Fragen | `eval/rubric.yaml` | inkl. `mapping_outcome`; danach Review-Vorlagen neu erzeugen |
| Schwellen, Eskalationsregeln | `eval/criteria.yaml` | vor der Auswertung festlegen |

Nach jeder Änderung an Prompt, Schema oder Library: neuen Lauf starten. Alte Läufe bleiben im Log (nur anhängen)
und sind über `prompt_hash`, `schema_hash`, `library.hash` und `eval_hash` zuordenbar.

## Reproduzierbarkeit und Log

Jede Zeile in `logs/runs.jsonl` ist ein Fall eines Laufs (Provenance für Evaluation und Bericht):

| Feld | Inhalt |
|---|---|
| `run_id`, `label`, `variant`, `timestamp` | welcher Lauf |
| `case_id`, `source_creature_id`, `target_creature_id`, `source_ability_id`, `mapping_category`, `split` | Identifiers (nicht im Prompt) |
| `model`, `digest`, `ollama_version` | welches Modell |
| `config` | Strategie, max_tries, anonymize, use_candidates, Ollama-options |
| `prompt_hash`, `schema_hash`, `eval_hash` | Stand von Prompt, Schema (ggf. mit Kandidaten), eval/*.yaml |
| `library` | Hash, Beispiele, demo_entries |
| `status`, `result` | Validator-Ergebnis und finales JSON |
| `attempts` | je Versuch: raw, errors, warnings, tokens, seconds |
| `context_meta`, `extract_flags` | Maskierung / Extraktionshinweise |

`logs/` und `data/` sind nicht im Git (`.gitignore`). Wer die Läufe teilen will, schickt die Datei separat.
Läufe mit Demo-Daten (`library.demo_entries > 0`) warnt `evaluate.py`: nicht für den Bericht.

## Bekannte Grenzen

- Nur Kategorie 3 geht ans LLM; Kat. 1/2 sind Filter-Fixtures bzw. andere Module. Zahlen/Level gehören zu anderen Teilen.
- Pilot: 5 LLM-Fälle (+ 2 Filter); `action_type` oft leer/falsch; selten `unmappable`; Zahlen in `hint`; Repair ≠ inhaltliche Qualität.
- `target_creature_id` in den Pilotfällen oft noch leer (sobald Mapping/PF2e-Referenz da ist, nachziehen).
- Library weiter `demo`; Candidates-Variante absichtlich deaktiviert.
- KI-Vorschau-Review (`review/..._ai_preview.csv`) ist **kein** menschliches Review.
- Offen: echte Library, ≥30 Kat.-3-Fälle, Human Review der neuen Struktur, Sensitivität (`no_name`, `llama3`), Platzhalter-Tabelle, Übergabe S11.
