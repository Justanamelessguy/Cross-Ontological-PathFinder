# Bewertungsrubrik (Kategorie 3)

<!-- Automatisch erzeugt aus eval/rubric.yaml. Nicht von Hand aendern. -->

Bewertet wird der Output des Modells gegen die D&D-3.5-Quelle (Spalte `source_text`).
Unabhaengig bewerten, nicht mit dem anderen Reviewer sprechen. Leere Zelle = nicht bewertbar.
PF2e-Regeln bei Unsicherheit nachschlagen: https://2e.aonprd.com

| Spalte | Frage | Werte |
|---|---|---|
| function_preserved | Tut die PF2e-Faehigkeit am Tisch dasselbe wie die D&D-Faehigkeit? ja = gleiche Funktion; teilweise = Kern erhalten, aber etwas Wichtiges fehlt oder kommt dazu; nein = andere Funktion. Bei result_status=unmappable leer lassen. | ja / teilweise / nein |
| rules_correct | Sind die PF2e-Angaben plausibel: Aktionstyp, Traits, Schadensart, Rettungswurf-Art? | ja / nein |
| no_invention | Steht nichts im Output, was die Quelle nicht hergibt (erfundene Effekte, Bedingungen, Haeufigkeiten)? ja = nichts erfunden. | ja / nein |
| mapping_outcome | Qualitaet der Mapping-Entscheidung (gegen Quelle und PF2e-Sinn). correctly_mapped = status=mapped und die Faehigkeit passt; correctly_rejected = status=unmappable und die Ablehnung ist berechtigt; incorrectly_mapped = gemappt, aber falsch oder erfunden; incorrectly_rejected = unmappable, obwohl eine sinnvolle Entsprechung existiert; partially_mapped = Kern stimmt, aber wichtige Teile fehlen oder sind falsch. Eine der fuenf Antworten; leere Zelle = nicht bewertbar. | correctly_mapped / correctly_rejected / incorrectly_mapped / incorrectly_rejected / partially_mapped |

Zahlen (Schaden, DC) werden NICHT bewertet, die kommen aus den Tabellen.
Platzhalter wie [[DAMAGE_1]] sind gewollt und kein Fehler.
mapping_outcome belohnt nicht pauschal unmappable: incorrectly_rejected zaehlt negativ.
Freitext in `comment`: kurz begruenden, besonders bei "nein", "teilweise" und negativem mapping_outcome.
