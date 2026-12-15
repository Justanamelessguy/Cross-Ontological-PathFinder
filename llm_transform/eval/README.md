# Test und Validierung: was du hier aendern kannst (ohne Code)

Alles in diesem Ordner ist fuer die Person gedacht, die testet und bewertet.

| Datei | Wofuer | Wirkt auf |
|---|---|---|
| `rubric.yaml` | Review-Fragen und erlaubte Antworten (inkl. `mapping_outcome`) | `review_sheet.py`, `agreement.py`, `summarize.py`, `evaluate.py`, `review/rubric.md` (wird erzeugt) |
| `variants.yaml` | Varianten der Ablation (jede aendert nur Strategie, max_tries, anonymize, use_candidates oder Modell) | `run.py --variant X`, `run.py --all-variants` |
| `criteria.yaml` | Kennzahlen, Schwellen, Eskalationsregeln, Mindestanzahl Faelle | `evaluate.py` |

## Ablauf

```
# 1. Varianten laufen lassen (Label im Log = Variantenname)
.\.venv\Scripts\python.exe llm_transform\src\run.py --variant baseline
.\.venv\Scripts\python.exe llm_transform\src\run.py --variant repair      # oder --all-variants

# 2. Review-Vorlage fuer den neuesten Lauf erzeugen, bewerten
.\.venv\Scripts\python.exe llm_transform\src\review_sheet.py --reviewers anna ben

# 3. Auswerten: alle Varianten nebeneinander, Schwellen, Eskalation
.\.venv\Scripts\python.exe llm_transform\src\evaluate.py
.\.venv\Scripts\python.exe llm_transform\src\evaluate.py --split test

# 4. Zuverlaessigkeit des Reviews (zwei Reviewer)
.\.venv\Scripts\python.exe llm_transform\src\agreement.py <review_anna.csv> <review_ben.csv>
```

## Regeln

- **Schwellen vor der Auswertung festlegen, danach nicht mehr aendern.** Jeder Lauf speichert einen Hash von
  `rubric.yaml`, `variants.yaml`, `criteria.yaml`; `evaluate.py` warnt, wenn sich die Dateien seitdem geaendert haben.
- Pro Variante genau eine inhaltliche Aenderung gegenueber der Vorstufe.
- Schwellen gelten erst ab `min_cases` bewerteten Faellen (darunter nur Information).
- Anpassungen nur anhand von `dev`-Faellen; `test`-Faelle einmal am Ende (`--split test`).
- Nach Aenderung der Rubrik: neue Review-Vorlagen erzeugen (bestehende Dateien bleiben unveraendert).
- `mapping_outcome` ersetzt das fruehere ja/nein `mapping_decision_ok`. Alte Review-CSVs mit der alten Spalte sind mit der neuen Kennzahl nicht vergleichbar.

## Weitere Dateien, die ohne Code aenderbar sind

- `prompts/system_zero_shot.txt`: Systemanweisung des Prompts.
- `cases.csv`: Fallliste (danach `extract.py` neu ausfuehren).
- `config.yaml`: Basis-Konfiguration (Modell, Seed, Kontextlaenge).

## Schnittstellen (feste Formate)

- `logs/runs.jsonl`: eine JSON-Zeile je Fall und Lauf (Felder siehe `run.py`, `run_case`).
- `review/review_<run_id>_<name>.csv`: Semikolon, UTF-8 mit BOM, Spalten siehe `review_sheet.py`.
Wer lieber ein eigenes Skript oder Notebook nutzt, kann diese Dateien direkt lesen.
