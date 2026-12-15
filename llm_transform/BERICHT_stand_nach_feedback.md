# Standbericht: LLM-Transformation (Kategorie 3) – nach Feedback

**Datum:** 15.12.2026  
**Branch:** `feature/llm-transform`  
**Zweck:** Aktueller Stand **nach** Umsetzung von [`feedback_LLM.md`](../feedback_LLM.md). Grundlage für die Präsentation (~2:30).  
**Vergleich:** Archiv vor dem Update: [`BERICHT_stand_vor_feedback.md`](BERICHT_stand_vor_feedback.md).

Verwandte Dateien: [`README.md`](README.md), [`QUELLEN.md`](QUELLEN.md), Spec Mapping: `attribute_classification_and_mapping.md` (Branch `field-mapping`).

---

## 1. Was wir bauen und warum (unverändert)

### Aufgabe
Besondere Fähigkeiten aus D&D 3.5 (z. B. Rend, Regeneration) in eine **strukturierte** PF2e-Darstellung überführen – **nur Kategorie 3**, wo direkte Mappings und feste Formeln nicht reichen.

### Forschungslücke (kurz)
- Franco et al. 2023: Monster-Konversion, Sonderfähigkeiten ausgespart.
- Śliwa & Adamczyk 2026: PF2e-Level, Spezialfähigkeiten als Schwäche.
- Gap: kontrollierte LLM-Evaluation D&D→PF2e für Sonderfähigkeiten.

### Abgrenzung
Verwandtes Werkzeug matadragones (Tabellen + optionale KI) ohne Paper/Evaluation. Wir: messen, Human Review + κ, Hybrid (LLM ohne Balancing-Zahlen), klare Kategorie-Trennung.

---

## 2. Design-Entscheidungen (bewusst beibehalten)

Feedback Punkt 7: **keine Änderung** an den Kernentscheidungen.

| Entscheidung | Kurz warum |
|---|---|
| LLM nur Struktur/Text, **keine Balancing-Zahlen** | 8B unzuverlässig bei PF2e-Werten; Zahlen aus Tabellen |
| Constrained JSON (Schema) | Structured Generation lokal (Ollama) |
| Optional Validate-and-Repair | Feedback-Schleife messbar |
| Anonymisierung `[MONSTER]` | Name-Bias; IDs nicht im Prompt |
| Few-Shot / Regelkarte | Ablation (Beispiele, Regeln) |
| Human Review + Cohens κ | statt LLM-as-Judge |
| Schwellen vorab in YAML | Kriterien ohne Code ändern |
| `llama3.1:8b` (+ Vergleich `llama3:8b`) | lokal, anschlussfähig an Structured-Generation-Literatur |

**Candidates (Ablation):** Mechanismus eingebaut, Variante laut Teamentscheid **B deaktiviert** (`enabled: false`). Baseline nutzt `use_candidates: false`. Demo-Library bleibt liegen, nicht für Berichtsergebnisse.

---

## 3. Feedback → was wir umgesetzt haben

Review: **Request changes**. Annahme-Kriterium: Pipeline konsumiert klassifizierte Komponenten, liefert strukturierte/traceable Transformationen, genug Metadaten für Evaluation.

| Feedback | Umsetzung | Wo |
|---|---|---|
| **1** Nur Kat. 3 ans LLM; keine Reklassifikation | `partition_by_category`; Pipeline filtert auf `mapping_category=3`; System-Prompt: „already category 3 / Do not reclassify“; Kat. 1/2-Filterfälle in `cases.csv` | `run.py`, `system_zero_shot.txt`, `cases.csv` |
| **2** Strukturierte Semantik | Feld `mechanics` (targets, range, area, save_outcomes, conditions, damage_effects, immunities_exceptions, restrictions); `effect` bleibt Prosa | `ability.schema.json`, `validate.py`, Prompt Regel 9 |
| **3** IDs durchreichen | Spalten in `cases.csv`; Extract `META_KEYS`; Log-Felder; **nicht** im Prompt | `extract.py`, `context.py`, `run.py` |
| **4** Platzhalter formalisieren | Slots: `meaning`, `resolution_status`, `required`; Validator (u. a. kein frühzeitiges `resolved` bei Balance-Kinds) | Schema, `validate.py`, Library |
| **5** Feinere Outcomes | Review-Frage `mapping_outcome` (5 Werte); Kennzahl in `criteria.yaml` | `eval/rubric.yaml`, `criteria.yaml`, `review/rubric.md` |
| **6** Provenance | u. a. `schema_hash` ergänzt; Log-Tabelle in README | `run.py`, `README.md` |
| **7** Design behalten | wie Abschnitt 2 | — |

**Spec:** Mapping-Kategorien an `attribute_classification_and_mapping.md` (field-mapping) ausgerichtet. Volle Live-Anbindung an den Mapping-Branch der Kollegen bleibt Schnittstelle (Fälle kommen weiter über `cases.csv` mit gesetzter Kategorie).

---

## 4. Pipeline (Ist-Stand)

```
cases.csv (inkl. IDs + mapping_category)
    → extract → partition (nur Kat. 3)
    → context (ohne IDs/Namen) → prompts → Ollama + Schema
    → validate[/repair] → logs/runs.jsonl
                              ↓
              review_sheet → Human Review (mapping_outcome) → summarize / agreement / evaluate
```

### Fertig nutzbar
- Kategorie-Filter + ID-Passthrough + anonymisierter Prompt.
- Schema: `mapped`/`unmappable`, Slots mit Metadaten, `mechanics`.
- Validator: Schema, Platzhalter↔Slots, Zahlen-Leaks, Slot-/Mechanics-Regeln.
- Logging: IDs, `prompt_hash`, `schema_hash`, `eval_hash`, Modell-Digest, Attempts, Library-Meta.
- Evaluation: Varianten, Schwellen, Eskalation; Rubrik mit `mapping_outcome`.
- Tests: Schema, Validate, Pipeline (Partition/Leckage/Hashes/Outcomes), Library, Agreement; Smoke Ollama OK.
- Filter-Testdaten: je 1 Fall Kat. 1 und Kat. 2 (werden nicht ans LLM geschickt).

### Noch nicht belastbar / offen
- Weiterhin **5 LLM-Pilotfälle** (plus 2 Filter-Fixtures) – für Aussagen `min_cases: 30`.
- Library weiterhin `status: demo` → nicht für Berichtszahlen.
- Keine Zahlen-Tabelle zum Auflösen der Platzhalter (`resolution_status: pending`).
- `target_creature_id` in den Pilotfällen oft leer – sobald Mapping/PF2e-Referenz da ist, nachziehen.
- Sensitivitätsläufe / volles Human Review der neuen Struktur stehen aus.
- Übergabeformat an den Zusammenbau (S11) offen.

---

## 5. Tests (Kurz)

Ohne Ollama: `test_schema`, `test_validate`, `test_pipeline`, `test_library`, `test_agreement`, `check_library` – grün.  
Mit Ollama: `smoke_test` – Modell erreichbar, JSON nach Schema.

---

## 6. Folienbau (~2:30) – empfohlene Story

1. **Ziel / Gap** – Sonderfähigkeiten (Kat. 3); Franco / Śliwa; wir messen.  
2. **Design** – Hybrid ohne Zahlen; Anonymisierung; Constrained JSON; Review + κ.  
3. **Nach Feedback** – nur Kat. 3; IDs im Log; `mechanics` + Slot-Metadaten; `mapping_outcome`; Provenance.  
4. **Pipeline** – ein Satz: klassifiziert rein → LLM rekonstruiert → validieren → Review.  
5. **Ehrlich** – Pilot klein, Demo-Library, Candidates deaktiviert (Team B); nächste Schritte: echte Fälle/Library, Platzhalter-Tabelle, Review.

**Eine Kernbotschaft:** Die Pipeline ist an die Forschungsfrage und das Mapping-Schnittstellenmodell angepasst: LLM nur dort, wo Semantik nötig ist – strukturiert, nachvollziehbar, bewertbar.
