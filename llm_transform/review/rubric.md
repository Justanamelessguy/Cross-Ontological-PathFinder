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
| mapping_decision_ok | Ist die Entscheidung mapped bzw. unmappable angemessen? Bei unmappable: Ist der Grund richtig? | ja / nein |

Zahlen (Schaden, DC) werden NICHT bewertet, die kommen aus den Tabellen.
Platzhalter wie [[DAMAGE_1]] sind gewollt und kein Fehler.
Freitext in `comment`: kurz begruenden, besonders bei "nein" und "teilweise".
