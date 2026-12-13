"""S8: Zusammenfassung eines Laufs: Validator-Statistik + Verteilung der Bewertungen.

Funktioniert mit keinem, einem oder mehreren Reviewer-Dateien (kappa dafuer: agreement.py).

Aufruf (Repo-Root):
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\summarize.py                         # nur Validator, neuester Lauf
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\summarize.py --run-id 2026...Z
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\summarize.py llm_transform\\review\\review_<run>_anna.csv [weitere]
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from agreement import read_ratings
from context import load_config
from review_sheet import QUESTIONS

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/


def error_code(error):
    """'number_leak:slot.DAMAGE_1.hint:dice:2d6+9' -> 'number_leak'."""
    return error.split(":")[0]


def main():
    parser = argparse.ArgumentParser(description="S8: Lauf zusammenfassen")
    parser.add_argument("reviews", nargs="*", help="Reviewer-CSVs (optional)")
    parser.add_argument("--run-id", help="Default: run_id aus den Review-Dateien, sonst neuester Lauf")
    args = parser.parse_args()

    cfg = load_config()
    log = ROOT / cfg["paths"]["runs_log"]
    runs = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not runs:
        sys.exit("Run-Log ist leer.")

    run_id = args.run_id
    if not run_id and args.reviews:
        with Path(args.reviews[0]).open(encoding="utf-8-sig", newline="") as f:
            run_id = next(csv.DictReader(f, delimiter=";"))["run_id"]
    run_id = run_id or max(r["run_id"] for r in runs)

    last = {r["case_id"]: r for r in runs if r["run_id"] == run_id}  # letzter Eintrag je Fall
    if not last:
        sys.exit(f"Kein Eintrag mit run_id={run_id}.")
    first = next(iter(last.values()))

    print(f"Lauf {run_id} (label='{first['label']}'): {len(last)} Faelle")
    print(f"Modell {first['model']} ({(first['digest'] or '?')[:12]}), config={first['config']}")
    print("Validator-Status:", dict(Counter(r["status"] for r in last.values())))
    print("Ergebnis-Status: ", dict(Counter(r["result"]["status"] for r in last.values() if r["result"])))
    codes = Counter(error_code(e) for r in last.values() for e in r["attempts"][-1]["errors"])
    print("Fehlercodes:     ", dict(codes) or "keine")

    for path in args.reviews:
        rows = read_ratings(path)
        print(f"\nReviewer {Path(path).stem.split('_', 2)[-1]} ({len(rows)} Faelle):")
        for q in QUESTIONS:
            values = [row[q].strip().lower() for row in rows.values()]
            rated = [v for v in values if v]
            counts = Counter(rated)
            parts = [f"{label} {counts[label]} ({counts[label] / len(rated):.0%})"
                     for label in QUESTIONS[q] if rated]
            print(f"  {q:<22} {' | '.join(parts) or 'keine Bewertungen'}"
                  f"  [leer: {len(values) - len(rated)}]")


if __name__ == "__main__":
    main()
