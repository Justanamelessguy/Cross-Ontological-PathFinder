# library/ – Daten für die Erweiterungen

Hier liegen **nur Daten**, kein Code. Aktuell sind alle Einträge `demo`: ein Entwurf der KI,
**nicht geprüft** gegen die offiziellen Regeln. Ergebnisse mit Demo-Daten gehören **nicht** in den Bericht
(`evaluate.py` und `check_library.py` warnen).

| Datei | Wird benutzt von | Was ist das | Wer liefert es |
|---|---|---|---|
| `examples_dev.json` | `few_shot`, `few_shot_rules` | gelöste Beispiele (D&D-Text → fertige Antwort) | Kollegen mit PF2e-Kenntnis |
| `pf2e_rules.md` | `few_shot_rules` | kurze Regelkarte (Aktionstypen, Schadensarten, Traits) | Kollegen mit PF2e-Kenntnis |
| `candidates.json` | `candidates` | Liste häufiger PF2e-Standardfähigkeiten (z. B. Rend, Improved Grab) | Kollegen, Texte aus Archives of Nethys |

## Status-Feld (jede Datei)

- `"status": "demo"` – Entwurf, nicht geprüft.
- `"status": "reviewed"` – von einem Menschen gegen die offizielle Quelle geprüft. **Dann muss `reviewed_by` ausgefüllt sein** (Name/Kürzel).
- `pf2e_rules.md`: erste Zeile `<!-- status: demo -->` bzw. `<!-- status: reviewed -->`.

## Ablauf beim Ersetzen

1. Eintrag ändern oder ergänzen (Formate unten).
2. Prüfen (Repo-Root):  
   `.\.venv\Scripts\python.exe llm_transform\src\check_library.py`  
   Es muss `Ergebnis: OK` stehen. Es prüft Format, Schema, Platzhalter/Zahlen, doppelte IDs, Status und Leckage.
3. Danach `status` auf `reviewed` setzen, `reviewed_by` eintragen, Check nochmal laufen lassen.
4. Dem Tester Bescheid geben: Läufe, die mit den alten Daten gemacht wurden, sind veraltet (jeder Lauf speichert `library.hash`).

## Wichtige Regeln

- **Keine Balancing-Zahlen** in `effect`, `trigger`, `requirements`, `frequency` und `hint`: keine Würfel, keine SG, keine Dauern, keine Mengen.
  Stattdessen Platzhalter `[[DC_1]]` im Text und ein Eintrag in `slots`. Der Check meldet Verstöße.
- **Leckage:** Beispiele dürfen **nicht** von Monstern stammen, die in `cases.csv` stehen (weder dev noch test). Der Check meldet das als Fehler.
  Nimm andere Monster aus dem SRD (z. B. Ghoul, Wolf, Bralani).
- Texte auf **Englisch** (wie die Modellantworten).
- Erlaubte Werte (`action_type`, `traits`, `damage_type`, `kind`, `saving_throw`) stehen in `schema/ability.schema.json`.
  Ein Trait, der dort fehlt (z. B. `aura`), ist ein Fehler. Entweder anderen Trait nehmen oder das Schema im Team erweitern.

## `examples_dev.json`

Ein Eintrag pro Beispiel in der Liste `examples`:

```json
{
  "id": "ex-ghoul-paralysis",
  "status": "demo",
  "reviewed_by": "",
  "monster": "ghoul",
  "source": {
    "attribute": "Special Attacks",
    "value": "paralysis",
    "stat_block": {"Size/Type": "Medium Undead", "Special Attacks": "Ghoul fever, paralysis"},
    "text": "Paralysis (Ex) Those hit by a ghoul's bite or claw ... must succeed on a DC 12 Fortitude save ..."
  },
  "answer": { "... komplette Antwort im Format von schema/ability.schema.json ..." }
}
```

- `monster`: Monster-ID, wie in `monster_data` / `cases.csv` (wird im Beispieltext automatisch durch `[MONSTER]` ersetzt).
- `source.text`: Originaltext aus dem SRD (kurz halten, 1–3 Sätze; der Prompt hat nur 8192 Token).
- `answer`: dieselbe Struktur wie die Modellausgabe (siehe die 3 Demo-Beispiele).
- 2–3 Beispiele reichen. Mehr Beispiele machen den Prompt länger, nicht unbedingt besser.

## `pf2e_rules.md`

Freier Text in kurzen Stichpunkten, wird komplett in den System-Prompt eingefügt (HTML-Kommentare werden entfernt).
Kurz halten (Richtwert unter 40 Zeilen). Nur Regelwissen, **keine Zahlen für Balancing**.

## `candidates.json`

Ein Eintrag pro Standardfähigkeit in der Liste `candidates`:

```json
{
  "id": "rend",
  "status": "demo",
  "reviewed_by": "",
  "name": "Rend",
  "aliases": ["rend"],
  "summary": "Extra automatic damage when two Strikes of the same kind hit the same enemy in a round.",
  "source_url": "https://2e.aonprd.com/MonsterAbilities.aspx?ID=30",
  "ability": { "... gleiche Felder wie answer.ability ..." },
  "preserved_function": "Bonus damage after two successful claw-type hits on one enemy."
}
```

- `id`: eindeutig, klein geschrieben mit Bindestrich. Das Modell wählt diese ID oder `none`.
- `summary` + `aliases` sieht das Modell; `ability` wird bei einer Wahl 1:1 übernommen (das Modell schreibt dann nichts selbst).
- `source_url`: Link auf die offizielle Seite, damit man Text und Eintrag vergleichen kann.

## Was die Strategien tun

- `few_shot`: alle Beispiele (außer vom aktuellen Fall und von test-Monstern) als Frage/Antwort-Paare vor dem Fall.
- `few_shot_rules`: wie `few_shot`, plus `pf2e_rules.md` im System-Prompt.
- `candidates` (`use_candidates: true`): Kandidatenliste im System-Prompt, das Modell gibt zusätzlich `candidate_id` zurück.

Aufruf einer Variante: `.\.venv\Scripts\python.exe llm_transform\src\run.py --variant few_shot` (siehe `eval/README.md`).
