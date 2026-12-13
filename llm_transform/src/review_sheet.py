"""S8: Erzeugt aus dem Run-Log eine Bewertungsvorlage (eine CSV je Reviewer).

Aufruf (Repo-Root):
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\review_sheet.py --reviewers anna ben
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\review_sheet.py --reviewers anna ben --run-id 20261213T203617Z

Default: der neueste Lauf im Log. Bestehende Dateien werden NIE ueberschrieben
(sonst gehen Bewertungen verloren). CSV: Semikolon, UTF-8 mit BOM (oeffnet in Excel DE).

source_text ist der UNMASKIERTE Beschreibungstext: Reviewer brauchen ihn zum
Vergleich und muessen nicht anonymisiert arbeiten.

ERWEITERUNG (S10): Outputs mehrerer Varianten gemischt und ohne Variantennamen in
ein Sheet, Schluessel in separater Datei (verdecktes Review).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from context import load_config
from evalcfg import questions, render_rubric_md

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/

# Fragen und erlaubte Werte kommen aus eval/rubric.yaml. Leer = nicht bewertbar.
QUESTIONS = questions()
INFO_COLUMNS = [
    "source_attribute", "source_value", "source_text", "validator_status",
    "result_status", "ability_name", "action_type", "traits", "trigger", "effect",
    "preserved_function", "unmappable_reason",
]
COLUMNS = ["run_id", "case_id", "reviewer"] + INFO_COLUMNS + list(QUESTIONS) + ["comment"]


def read_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main():
    parser = argparse.ArgumentParser(description="S8: Bewertungsvorlage erzeugen")
    parser.add_argument("--reviewers", nargs="+", required=True, help="Namen, z. B. anna ben")
    parser.add_argument("--run-id", help="Default: neuester Lauf im Log")
    args = parser.parse_args()

    cfg = load_config()
    runs = read_jsonl(ROOT / cfg["paths"]["runs_log"])
    if not runs:
        sys.exit("Run-Log ist leer. Zuerst run.py ausfuehren.")
    run_id = args.run_id or max(r["run_id"] for r in runs)
    # Pro Fall der letzte Eintrag dieses Laufs.
    last = {r["case_id"]: r for r in runs if r["run_id"] == run_id}
    if not last:
        sys.exit(f"Kein Eintrag mit run_id={run_id}.")
    cases = {c["case_id"]: c for c in read_jsonl(ROOT / cfg["paths"]["cases_extracted"])}

    out_dir = ROOT / cfg["paths"]["review_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rubric.md").write_text(render_rubric_md(), encoding="utf-8")  # aktuelle Rubrik fuer die Reviewer

    for reviewer in args.reviewers:
        path = out_dir / f"review_{run_id}_{reviewer}.csv"
        if path.exists():
            sys.exit(f"{path} existiert schon, wird nicht ueberschrieben.")
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, delimiter=";")
            w.writeheader()
            for case_id, rec in last.items():
                res = rec["result"] or {}
                ab = res.get("ability", {})
                case = cases[case_id]
                w.writerow({
                    "run_id": run_id, "case_id": case_id, "reviewer": reviewer,
                    "source_attribute": case["source_attribute"],
                    "source_value": case["source_value"],
                    "source_text": case["description"],
                    "validator_status": rec["status"],
                    "result_status": res.get("status", ""),
                    "ability_name": ab.get("name", ""),
                    "action_type": ab.get("action_type", ""),
                    "traits": ", ".join(ab.get("traits", [])),
                    "trigger": ab.get("trigger", ""),
                    "effect": ab.get("effect", ""),
                    "preserved_function": res.get("preserved_function", ""),
                    "unmappable_reason": res.get("unmappable_reason", ""),
                })
        print(f"geschrieben: {path} ({len(last)} Faelle)")


if __name__ == "__main__":
    main()
