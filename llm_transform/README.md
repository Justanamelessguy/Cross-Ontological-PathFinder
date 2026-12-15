# llm_transform: LLM-gestützte Transformation (Kategorie 3)

D&D-3.5-Spezialfähigkeiten (z. B. Rend, Paralyse, Regeneration) werden mit einem lokalen LLM (Ollama) in eine
strukturierte PF2e-Fähigkeit überführt.

**Wichtigste Idee:** Das LLM liefert nur **Struktur und Text**. Balancing-Zahlen (Schaden, SG, Heilung, Dauer,
Resistenz) lässt es als Platzhalter `[[DC_1]]` stehen und beschreibt sie in `slots`. Die Werte kommen später aus
den Tabellen der Kollegen. Ein Validator prüft, dass keine Zahlen durchrutschen.

**Stand:** Die Baseline läuft Ende zu Ende. Getestet wurde nur auf 5 handverlesenen Pilotfällen (reiner Funktionstest,
keine belastbaren Zahlen). Alle Daten in `library/` sind noch `demo` (KI-Entwurf, nicht geprüft).

## Drei Einstiege

| Ich will … | Lies |
|---|---|
| verstehen, wie es läuft / etwas einstellen | diese Datei |
| Beispiele, Regelkarte, Standardfähigkeiten liefern | [`library/README.md`](library/README.md) |
| testen, bewerten, Schwellen/Varianten ändern | [`eval/README.md`](eval/README.md) |
| wissen, welche Quellen wir wofür belegen können | [`QUELLEN.md`](QUELLEN.md) |
| Stand vor Feedback-Update (Archiv für Präsentation) | [`BERICHT_stand_vor_feedback.md`](BERICHT_stand_vor_feedback.md) |

## Ablauf

```
cases.csv ──► extract.py ──► data/cases_extracted.jsonl
                                   │
                                   ▼
                       context.py  (Kontext ohne Monstername/ID, [MONSTER]-Maskierung)
                                   │
                                   ▼
                       prompts.py  (zero_shot | few_shot | few_shot_rules, + Kandidatenliste)
                                   │
                                   ▼
                       model.py    (Ollama, Schema als `format`, Seed 42, Temperatur 0)
                                   │
                                   ▼
              validate.py / repair.py  (Schema, Platzhalter ↔ Slots, keine Zahlen)
                                   │
                                   ▼
                       run.py ──► logs/runs.jsonl   (eine Zeile je Fall und Lauf)
                                   │
              review_sheet.py ──► review/*.csv  ──► Mensch bewertet (Rubrik)
                                   │
              summarize.py · agreement.py (Kappa) · evaluate.py (Varianten + Schwellen)
```

Was jeder Schritt tut:

1. **`extract.py`**: liest für jeden Fall in `cases.csv` den D&D-Stat-Block und den kompletten bereinigten Beschreibungstext.
2. **`context.py`**: baut den Kontext. `monster_id`, `case_id` und `intended_concept` gehen **nie** ins Modell. Der Monstername wird durch `[MONSTER]` ersetzt (Schutz vor Name-Bias).
3. **`prompts.py`**: Systemanweisung (`prompts/system_zero_shot.txt`) plus Schema; je nach Strategie Beispiele und Regelkarte aus `library/`; optional Kandidatenliste.
4. **`model.py`**: ruft Ollama `/api/chat` auf, erzwingt die Antwortform über `ability.schema.json`, protokolliert Modell-Digest und Token.
5. **`validate.py`**: prüft Schema, bedingte Regeln (`mapped` braucht Inhalt, `unmappable` braucht Grund), Platzhalter ↔ Slots und Zahlen-Lecks (Würfel, SG, Einheiten; jede Ziffer in `hint` ist ein Fehler).
6. **`repair.py`**: optional (`max_tries`): Fehlerliste geht zurück ans Modell. Status: `ok`, `validation_failed`, `model_error`.
7. **`run.py`**: verbindet alles, hängt je Fall eine Zeile an `logs/runs.jsonl` (Variante, Hashes, Config, alle Versuche mit Rohantwort).
8. **Review/Auswertung**: Menschen bewerten mit der Rubrik (`eval/rubric.yaml`); `evaluate.py` vergleicht Varianten und wendet die Schwellen aus `eval/criteria.yaml` an.

### Ergebnisformat (kurz)

`status` = `mapped` oder `unmappable`. Bei `mapped` steht in `ability`: Name, Aktionstyp, Traits, Häufigkeit,
Voraussetzung, Auslöser, Effekt (mit `[[ID]]`), Rettungswurf und `slots` (ID, Art, Schadensart, Hinweis).
Dazu `preserved_function` (erhaltene Funktion) und `unmappable_reason`. Genaue Definition: `schema/ability.schema.json`.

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
| Kandidatenauswahl | `pipeline.use_candidates` oder Variante `candidates` | Standardfähigkeiten aus `library/candidates.json` |
| Name im Prompt | `pipeline.anonymize` oder Variante `no_name` | `false` = Sensitivitätstest |
| Anweisung ans Modell | `prompts/system_zero_shot.txt` | 8 Regeln; Text immer Englisch |
| Kandidaten-Anweisung | `prompts/candidates_addon.txt` | |
| Beispiele, Regelkarte, Kandidaten | `library/*` | siehe `library/README.md` |
| Erlaubte Werte (Aktionstyp, Traits …) | `schema/ability.schema.json` | nur mit dem Team abstimmen; danach `check_library.py` |
| Strenge des Validators | `src/validate.py` | Muster für Würfel, SG, Einheiten |
| Fälle (dev/test) | `cases.csv`, danach `extract.py` | mind. 30 Fälle für belastbare Aussagen |
| Review-Fragen | `eval/rubric.yaml` | danach neue Review-Vorlagen erzeugen |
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

- Nur Kategorie 3 (Spezialfähigkeiten). Zahlen und Level-Anpassung gehören zu anderen Teilen.
- Pilot auf 5 Fällen: `action_type` oft leer oder falsch; das Modell wählt fast nie `unmappable`; D&D-Zahlen rutschen in `hint`; Repair hebt die Validator-Quote, aber nicht automatisch die inhaltliche Qualität.
- Das PF2e-Original aus dem Scrape enthält bei Standardfähigkeiten oft nur einen Link ohne Text.
- Die KI-Vorschau-Bewertung (`review/..._ai_preview.csv`) ist **kein** menschliches Review.
- Offen: echte Library-Daten, Fallliste, menschliches Review, Sensitivitätsläufe (`no_name`, `llama3`), Übergabeformat an den Zusammenbau (S11).
