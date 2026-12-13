"""S8: Uebereinstimmung zweier Reviewer (Cohens kappa je Frage).

Aufruf (Repo-Root):
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\agreement.py llm_transform\\review\\review_<run>_anna.csv llm_transform\\review\\review_<run>_ben.csv

BASIS:       ungewichtetes kappa (eigene Berechnung, keine zusaetzliche Bibliothek).
ERWEITERUNG: gewichtetes kappa fuer function_preserved (ja/teilweise/nein ist geordnet).
Hinweis: Bei wenigen Faellen (< ca. 30) ist kappa sehr unsicher; auch %-Uebereinstimmung nennen.
"""
import csv
import sys
from collections import Counter
from pathlib import Path

from review_sheet import QUESTIONS


def read_ratings(path):
    """CSV eines Reviewers -> {case_id: Zeile}. Prueft die erlaubten Werte."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = {row["case_id"]: row for row in csv.DictReader(f, delimiter=";")}
    for case_id, row in rows.items():
        for q, allowed in QUESTIONS.items():
            v = row[q].strip().lower()
            if v and v not in allowed:
                sys.exit(f"Ungueltiger Wert '{v}' in {Path(path).name}, Fall {case_id}, Frage {q}. Erlaubt: {allowed}")
    return rows


def cohen_kappa(a, b):
    """a, b: gleich lange Listen von Labels.
    Rueckgabe (kappa, uebereinstimmung); kappa ist None, wenn nicht definiert."""
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[label] * cb[label] for label in set(a) | set(b)) / (n * n)
    if pe == 1:  # beide haben immer dasselbe Label -> kappa nicht definiert
        return None, po
    return (po - pe) / (1 - pe), po


def main():
    if len(sys.argv) != 3:
        sys.exit("Aufruf: agreement.py <review_reviewer1.csv> <review_reviewer2.csv>")
    r1, r2 = read_ratings(sys.argv[1]), read_ratings(sys.argv[2])
    common = [c for c in r1 if c in r2]
    print(f"Gemeinsame Faelle: {len(common)}\n")

    disagreements = []
    for q in QUESTIONS:
        pairs = []
        for c in common:
            x, y = r1[c][q].strip().lower(), r2[c][q].strip().lower()
            if x and y:  # nur wenn beide bewertet haben
                pairs.append((c, x, y))
        if not pairs:
            print(f"{q:<22} keine gemeinsamen Bewertungen")
            continue
        kappa, po = cohen_kappa([p[1] for p in pairs], [p[2] for p in pairs])
        k = "nicht definiert (alle gleich)" if kappa is None else f"{kappa:.2f}"
        print(f"{q:<22} n={len(pairs):<3} Uebereinstimmung={po:.0%}  kappa={k}")
        disagreements += [(q, c, x, y) for c, x, y in pairs if x != y]

    if disagreements:
        print("\nUneinigkeiten (gemeinsam klaeren):")
        for q, c, x, y in disagreements:
            print(f"  {c:<14} {q:<22} {x} vs. {y}")


if __name__ == "__main__":
    main()
