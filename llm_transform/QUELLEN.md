# Quellen für den Teil „LLM-gestützte Transformation“ (Kategorie 3)

Hier steht, welche Quellen wir für welche Entscheidung belegen können und welche für uns nicht zutreffen.
Die PDFs liegen nicht im Repo (Urheberrecht); die Links führen zu den Originalen.

## Status der Quellen

Die Vorprüfung hat die **KI** gemacht (Cursor-Assistent), noch kein Mensch aus dem Team.

- **KI: Volltext gelesen**: Die KI hat das PDF gelesen. Ein Mensch im Team hat es noch nicht bestätigt.
- **KI: nur Abstract/Snippet**: Die KI hat nur die Zusammenfassung oder Suchausschnitte gesehen, nicht den Volltext. Vor dem Zitieren im Original prüfen.
- **Mensch geprüft**: Jemand aus dem Team hat die Aussage im Original nachgesehen (Name und Datum in die letzte Spalte eintragen).

Bisher ist **keine** Quelle als „Mensch geprüft“ markiert. Auch Zahlen aus „Volltext gelesen“ (z. B. 6007 Monster, 89 % Genauigkeit)
bitte im Original gegenprüfen, bevor sie in der Arbeit stehen.

## 1. Forschungslücke (Related Work)

| Quelle | Was sie stützt | Status (KI) | Mensch geprüft |
|---|---|---|---|
| [Franco et al. 2023 (SBGames), D&D 3.5 → 3D&T](https://dl.acm.org/doi/fullHtml/10.1145/3631085.3631332) | Einzige direkte Vorarbeit zur Monster-Konversion. Sonderfähigkeiten werden ausdrücklich nicht konvertiert. Zielsystem ist viel einfacher, kein LLM. | KI: Volltext gelesen | offen |
| [Śliwa & Adamczyk 2026 (arXiv), PF2e-Level-Vorhersage](https://arxiv.org/abs/2607.09196) | Datensatz mit 6007 PF2e-Monstern. Spezialfähigkeiten werden als Schwäche genannt. Kann bei Teil 3 (Level) helfen. | KI: Volltext gelesen | offen |

**Gap-Satz (Entwurf):** Bestehende Arbeiten konvertieren nur Kernwerte oder sagen nur das Level vorher. Sonderfähigkeiten bleiben unbehandelt,
und für LLMs gibt es keine kontrollierte Evaluation gegen offizielle PF2e-Monster. Das Letzte ist ein Suchergebnis (4 Anfragen), kein Beweis.
Bitte noch in Google Scholar, ACL Anthology und arXiv nachsehen und die Suchbegriffe dokumentieren.

## 2. Verwandte Werkzeuge (abgrenzen, nicht als Beleg)

| Fund | Warum relevant |
|---|---|
| [matadragones-character-creator](https://github.com/DavidMora/matadragones-character-creator/) | Foundry-Modul, 5e → PF2e. Berechnet Zahlen aus den Building-Creatures-Tabellen, KI nur optional (Parsing, Umschreiben). Fast unsere Architektur, aber ohne Paper und ohne Evaluation. Wir müssen uns abgrenzen. Offen: wie genau es Fähigkeiten behandelt (nur umschreiben oder neu bauen). |
| [Prompt zur Stat-Block-Konversion](https://www.promptcrastination.com/prompt/slot-11991-convert-a-tabletop-stat-block-to-a-different-rules-system) | Reine Prompt-Baseline, markiert Fähigkeiten ohne Entsprechung. Passt zu unserem `unmappable`. |
| [Volundarhus: Matching Monsters Across Editions](https://www.volundarhus.com/posts/monster_matching/) | Blog. Warnt vor Zirkelschluss: Zahlen dürfen nicht zur Paarbildung dienen. Relevant für den Gold Standard. |

## 3. Methodik: was wir damit belegen können

| Unsere Entscheidung (im Code) | Quelle | Status (KI) | Mensch geprüft |
|---|---|---|---|
| LLM liefert Struktur und Platzhalter `[[ID]]`, Regeln und Tabellen füllen die Zahlen | [Neubauer et al. 2025, AI-assisted JSON Schema Creation and Mapping](https://arxiv.org/abs/2508.05192) (nur 5 Seiten, belegt die Idee, nicht die Wirksamkeit) | KI: nur Abstract/Snippet | offen |
| Schema erzwingen (`format`) plus Repair (`max_tries`) | [Reliability-Aware Structured Generation](https://doi.org/10.1145/3814574.3816747) (lokales LLaMA3-8B, passt zu Ollama). Alternativ [Good-Enough Structured Generation](https://ivanyeelee.com/assets/pdf/good-enough-struct.pdf) (vermutlich Preprint). Eines davon reicht. | KI: nur Abstract/Snippet | offen |
| Modellwahl `llama3.1:8b`, Vergleich `llama3:8b` | [Reliability-Aware Structured Generation](https://doi.org/10.1145/3814574.3816747) (nutzt `llama3:8b`) | KI: nur Abstract/Snippet | offen |
| Auswahl aus Standardfähigkeiten (`candidates`) | [Executable Candidate Construction (2026)](https://doi.org/10.1145/3856389.3856470) (andere Domäne, nur als Anregung zitieren) | KI: nur Abstract/Snippet | offen |
| Name an/aus (`anonymize`, Variante `no_name`) | [Epistemic Blinding](https://arxiv.org/html/2604.06013) oder [SSA, EMNLP 2025](https://aclanthology.org/2025.emnlp-main.744.pdf) (eines reicht; Anonymisierung entfernt strukturelle Hinweise wie Fähigkeitsnamen nicht ganz) | KI: nur Abstract/Snippet | offen |
| Menschliches Review und Cohens κ statt LLM-Judge | [Potential and Perils of LLMs as Judges](https://arxiv.org/html/2501.08167v2) | KI: nur Abstract/Snippet | offen |
| Trennung dev/test, keine Beispiele von test-Monstern | [Random Splitting … NER](https://doi.org/10.18653/v1/2025.findings-acl.504) (andere Domäne, schwacher Beleg) | KI: nur Abstract/Snippet | offen |

## 4. Was für uns nicht zutrifft

- **Ontology-Matching-Quellen** (Thiéblin et al. 2019, Survey on Complex Ontology Matching; WIREs-Review von Maria Senthamizh Selvi; `NLP (3).pdf` als Referenzliste):
  gehören zum Stand der Forschung für den Matching-Teil, nicht zu unserer LLM-Transformation.
- **Nicht eingeplant:** [Schema-Grounded LLM Extraction (FHIR)](https://arxiv.org/html/2601.05847v2), [MT-Bench](https://arxiv.org/html/2306.05685v4),
  [What is in a name?](https://arxiv.org/html/2502.02903). Nur aufnehmen, wenn wir wirklich so vorgehen.
- **Klassiker aus dem Gedächtnis der KI, nicht geprüft:** Brown et al. 2020 (Few-Shot), Willard & Louf 2023 (Outlines), Cohen 1960 und Landis & Koch 1977 (κ).

## 5. Regeln

1. Nur zitieren, was wir gelesen haben. Zahlen und Aussagen im Original prüfen.
2. Nicht mehr behaupten als das Paper. Schreibt „inspiriert von“ statt „bewiesen durch“.
3. Wenn wir einen Baustein weglassen (z. B. Repair), das passende Paper streichen.
4. Zitierstil und Referenzliste mit dem Team abstimmen, damit nichts doppelt oder widersprüchlich steht.
5. Stand heute: Schema, Repair, Kandidaten, Name-Test und Review sind umgesetzt, aber Few-Shot, Kandidaten und Name-Test noch nicht mit echten Daten gemessen.
   Erst nach den Läufen kann man schreiben, dass sie etwas bringen.
