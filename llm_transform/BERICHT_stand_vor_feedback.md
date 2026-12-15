# Standbericht: LLM-Transformation (Kategorie 3)

**Datum:** 15.12.2026  
**Branch:** `feature/llm-transform`  
**Zweck:** Archiv des Stands **vor** dem Feedback-Update. Nicht als Präsentationstext gedacht – hilft beim Folienbauen und beim späteren Vergleich mit dem Stand nach dem Update.  
**Präsentation:** Auf den Folien den Stand **nach** dem Update zeigen; diesen Bericht nur intern nutzen.

Verwandte Dateien: [`README.md`](README.md), [`QUELLEN.md`](QUELLEN.md), [`../feedback_LLM.md`](../feedback_LLM.md).

---

## 1. Was wir bauen und warum

### Aufgabe
Besondere Fähigkeiten aus D&D 3.5 (z. B. Rend, Paralyse, Regeneration) in eine strukturierte PF2e-Darstellung überführen. Das ist **Kategorie 3** der Projektaufteilung: Stellen, an denen direkte Mappings und feste Formeln nicht reichen.

### Forschungslücke (Begründung)
- [Franco et al. 2023](https://dl.acm.org/doi/fullHtml/10.1145/3631085.3631332) konvertieren Monster, behandeln Sonderfähigkeiten aber ausdrücklich nicht.
- [Śliwa & Adamczyk 2026](https://arxiv.org/abs/2607.09196) sagen PF2e-Level voraus und nennen Spezialfähigkeiten selbst als Schwäche.
- In einer begrenzten Suche fanden wir **keine** begutachtete Arbeit, die D&D→PF2e per LLM gegen offizielle PF2e-Monster evaluiert (Hinweis auf Lücke, kein Beweis; Suchbegriffe noch dokumentieren).

**Gap-Satz (Entwurf):** Bestehende Arbeiten behandeln Kernwerte oder Level; Sonderfähigkeiten und eine kontrollierte LLM-Evaluation bleiben offen – genau unser Teil.

### Abgrenzung zu Werkzeugen
[matadragones](https://github.com/DavidMora/matadragones-character-creator/) macht etwas Ähnliches (Tabellen + optionale KI), aber ohne Paper und ohne Evaluation. Wir nennen es als verwandtes Werk und grenzt uns ab: wir messen, wir haben Review/κ, wir trennen Kat. 3 von Zahlen.

---

## 2. Design-Entscheidungen und Begründung

| Entscheidung | Warum (Besprechung / Quelle) | Wo im Code |
|---|---|---|
| LLM nur Struktur + Text, **keine Balancing-Zahlen** | 8B-Modelle rechnen PF2e-Werte unzuverlässig; im Pilot wurden D&D-Zahlen in Hints kopiert. Zahlen sollen aus Tabellen/Regeln kommen (Hybrid wie matadragones / Neubauer-Idee). | Platzhalter `[[ID]]` + `slots` im Schema |
| Constrained JSON (`format` = Schema) | Structured Generation; lokal mit Ollama. | `model.py`, `ability.schema.json` |
| Optional Validate-and-Repair (`max_tries`) | Fehlerliste zurück ans Modell; misst, ob Feedback hilft. Gestützt u. a. durch Reliability-Aware / Good-Enough Structured Generation (KI nur Abstract). | `validate.py`, `repair.py` |
| Anonymisierung `[MONSTER]` | Name-Bias / Memorisierung prüfen (Epistemic Blinding / SSA). IDs und Namen nicht im Prompt. | `context.py`, Variante `no_name` |
| Few-Shot / Regelkarte / Kandidaten | Ablation: bringen Beispiele, Regeln, Auswahl aus Standardfähigkeiten etwas? Kandidaten inspiriert von Candidate Construction (andere Domäne). | `library/`, Strategien in `prompts.py` |
| Menschliches Review + Cohens κ | LLM-as-Judge unzuverlässig; Menschen + κ (Potential and Perils of LLMs as Judges). | `review_sheet.py`, `agreement.py` |
| Schwellen vorab in YAML | Tester können Kriterien ändern ohne Code; Schwellen vor Auswertung festlegen. | `eval/` |
| Modell `llama3.1:8b`, Vergleich `llama3:8b` | Reliability-Aware nutzt lokales LLaMA3 8B; wir nehmen Nachfolger + Vergleich mit dem Modell der Quelle. | `config.yaml` |
| Dev/Test-Trennung, Leckageschutz bei Beispielen | Beispiele nie vom aktuellen Fall und nie von test-Monstern. | `library.py`, `cases.csv` |

**Bewusst offen gelassen (Team-Frage):** Wer füllt die Platzhalter – Tabelle (empfohlen) oder LLM? Empfehlung: Tabelle (reproduzierbar, testbar).

Quellenstatus und Links: [`QUELLEN.md`](QUELLEN.md). Methodik-Papers oft nur von der KI als Abstract gesehen – vor dem Abschlussbericht im Original prüfen.

---

## 3. Was technisch steht (Ist-Stand)

### Pipeline
```
cases.csv → extract → context → prompts → Ollama → validate[/repair] → logs/runs.jsonl
                                                              ↓
                                              review_sheet → Review → summarize / agreement / evaluate
```

### Fertig nutzbar
- Baseline `zero_shot`, Varianten Repair / Few-Shot / Few-Shot+Rules / Candidates / Name an / zweites Modell.
- Schema mit `mapped`/`unmappable`, Traits, Slots, Platzhalter-Checks.
- Library-Mechanismus mit Demo-Daten + `check_library.py` (Austausch ohne Code).
- Logging mit Prompt-Hash, Modell-Digest, Config, Versuchen, Library-Nutzung.
- Evaluation: Variantenvergleich, Schwellen, Eskalationsregeln (`min_cases` 30).

### Noch nicht belastbar
- Nur **5 Pilotfälle** (Troll, Zelekhut, Zombie) – Funktionstest, 1 Fall = 20 Prozentpunkte.
- Library alles `status: demo` (KI-Entwurf) → `evaluate.py` warnt: nicht für den Bericht.
- `attribute_mapping.md` / Mapping-Branch **nicht** angebunden – LLM bekommt Fälle aus `cases.csv`, nicht aus der Mapping-Klassifikation.
- Keine echten Zahlen-Tabelle zum Auflösen der Platzhalter.
- Sensitivitätsläufe `no_name` / `llama3` und menschliches Review der neuen Läufe fehlen weitgehend.
- Übergabeformat an den Zusammenbau (S11) offen.

### Pilot-Beobachtungen (keine Auswertung)
- `action_type` oft leer oder falsch.
- Modell wählt selten `unmappable`.
- Repair hebt Validator-OK, nicht automatisch inhaltliche Qualität.
- Repair-Pilot (5 Fälle): Validator-ok grob 40 % → 80 % (nur Information).

---

## 4. Feedback (noch nicht umgesetzt)

Review der LLM-Pipeline: **Request changes** ([`feedback_LLM.md`](../feedback_LLM.md)).

**Behalten (explizit):** Anonymisierung, Trennung Transformation/Balancing, Constrained JSON, Validate/Repair, Human Review, `unmappable`.

**Als Nächstes geplant (schnelles Update):**
1. Mapping-Kategorien: LLM nur für Kategorie 3; keine eigene Reklassifikation.
2. IDs durchreichen (`case_id`, Source/Target-Creature, Ability) – nicht vom LLM erzeugen.
3. Platzhalter-Metadaten und feinere Outcomes (korrekt/falsch mapped/rejected).
4. Später: stärker strukturiertes Schema (Trigger, Target, Outcomes …) für automatische Evaluation.

Mapping-Feedback ([`feedback_mapping.md`](../feedback_mapping.md)) betrifft vor allem die Spec der Kollegen; für uns relevant als Schnittstelle (maschinenlesbare Kategorie + Outcome).

---

## 5. Kurz für den Folienbau (Erinnerung)

In der Präsentation (~2:30) den **Stand nach dem Update** zeigen, nicht diesen Changelog. Aus diesem Bericht ableiten:

1. Ziel / Gap (Franco, Śliwa)  
2. Design: Hybrid, nur Kat. 3, Platzhalter, Validierung, Review  
3. Pipeline in einem Satz + was gemessen wird  
4. Ehrlich: Pilot klein, Demo-Library  
5. Nach Review: Anbindung Mapping + Traceability  

Übergabe an die anderen: Mapping liefert klassifizierte Komponenten → LLM nur Kat. 3 → Evaluation misst Form und Inhalt.
