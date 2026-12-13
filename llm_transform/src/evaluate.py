"""Auswertung: vergleicht alle Varianten nebeneinander und wendet die Kriterien aus
eval/criteria.yaml an (Schwellen, Eskalationsregeln). Aendern der Kriterien = YAML aendern, nicht diesen Code.

Datenquellen: logs/runs.jsonl (Validator) und review/review_<run_id>_<name>.csv (menschliches Review).
Pro Variante wird der NEUESTE Lauf mit dem Label = Variantenname verwendet.

Aufruf (Repo-Root):
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\evaluate.py
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\evaluate.py --split test
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\evaluate.py --reviewers anna ben
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\evaluate.py --alias baseline=baseline_pilot_v2
"""
import argparse
import json
import sys
from pathlib import Path

from agreement import read_ratings
from context import load_config
from evalcfg import eval_hash, load_criteria, load_variants

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/


def read_runs(path):
    if not path.exists():
        sys.exit(f"{path} fehlt. Zuerst run.py ausfuehren.")
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def last_run(runs, label):
    """(run_id, {case_id: letzter Eintrag}) des neuesten Laufs mit diesem Label."""
    ids = sorted({r["run_id"] for r in runs if r["label"] == label})
    if not ids:
        return None, {}
    run_id = ids[-1]
    recs = {}
    for r in runs:
        if r["run_id"] == run_id:
            recs[r["case_id"]] = r  # spaetere Zeilen ueberschreiben fruehere
    return run_id, recs


def load_reviews(run_id, review_dir, only):
    out = {}
    for p in sorted(review_dir.glob(f"review_{run_id}_*.csv")):
        reviewer = p.stem.split("_", 2)[-1]
        if only and reviewer not in only:
            continue
        out[reviewer] = read_ratings(p)
    return out


def compute(recs, reviews, criteria, split):
    cases = {c: r for c, r in recs.items() if split == "all" or r["split"] == split}
    n_cases = len(cases)
    metrics = {}
    for name, spec in criteria["metrics"].items():
        if spec["source"] == "validator":
            value = sum(r["status"] == "ok" for r in cases.values()) / n_cases if n_cases else None
            metrics[name] = {"value": value, "n": n_cases, "per": {}}
            continue
        q, good = spec.get("question", name), [g.lower() for g in spec["good"]]
        per = {}
        for reviewer, rows in reviews.items():
            rated = [rows[c][q].strip().lower() for c in cases if c in rows and rows[c][q].strip()]
            if rated:
                per[reviewer] = (sum(v in good for v in rated) / len(rated), len(rated))
        value = sum(v for v, _ in per.values()) / len(per) if per else None
        metrics[name] = {"value": value, "n": max((n for _, n in per.values()), default=0), "per": per}
    return n_cases, metrics


def fmt(m, threshold, enough):
    if m is None or m["value"] is None:
        return "-"
    s = f"{m['value']:.0%}"
    if threshold is not None and enough:
        s += " ok" if m["value"] >= threshold else " UNTER"
    return s


def main():
    parser = argparse.ArgumentParser(description="Varianten auswerten (Kriterien aus eval/criteria.yaml)")
    parser.add_argument("--split", default="all", choices=["all", "dev", "test"])
    parser.add_argument("--reviewers", nargs="*", help="nur diese Reviewer (Default: alle Dateien des Laufs)")
    parser.add_argument("--alias", action="append", default=[], metavar="VARIANTE=LABEL",
                        help="Variante auf ein anderes Log-Label abbilden, z. B. baseline=baseline_pilot_v2")
    args = parser.parse_args()

    cfg = load_config()
    criteria = load_criteria()
    variants = load_variants()
    runs = read_runs(ROOT / cfg["paths"]["runs_log"])
    review_dir = ROOT / cfg["paths"]["review_dir"]
    aliases = dict(a.split("=", 1) for a in args.alias)
    min_cases = criteria.get("min_cases", 0)

    results, n_by_variant, run_ids = {}, {}, {}
    for v in variants:
        label = aliases.get(v, v)
        run_id, recs = last_run(runs, label)
        if not recs:
            continue
        reviews = load_reviews(run_id, review_dir, args.reviewers)
        n, results[v] = compute(recs, reviews, criteria, args.split)
        n_by_variant[v], run_ids[v] = n, run_id
        if any(r.get("eval_hash") != eval_hash() for r in recs.values()):
            print(f"WARNUNG: Lauf {run_id} ({v}) wurde mit einem anderen Stand von eval/*.yaml erzeugt.")
        demo = max((r.get("library", {}).get("demo_entries", 0) for r in recs.values()), default=0)
        if demo:
            print(f"WARNUNG: Variante {v} nutzte {demo} Demo-Eintraege aus library/ -> Zahlen NICHT fuer den Bericht.")

    if not results:
        sys.exit("Keine Laeufe gefunden. Labels muessen den Variantennamen entsprechen (oder --alias).")

    names = list(results)
    print(f"Split: {args.split} | min_cases: {min_cases}")
    print(f"{'Kennzahl':<22}{'Schwelle':<10}" + "".join(f"{n:<18}" for n in names))
    print(f"{'Faelle':<32}" + "".join(f"{n_by_variant[n]:<18}" for n in names))
    for m, spec in criteria["metrics"].items():
        thr = spec.get("threshold")
        cells = []
        for n in names:
            enough = n_by_variant[n] >= min_cases
            cells.append(f"{fmt(results[n][m], thr, enough):<18}")
        print(f"{m:<22}{(f'{thr:.0%}' if thr is not None else '-'):<10}" + "".join(cells))
    if any(n_by_variant[n] < min_cases for n in names):
        print(f"\nHinweis: Varianten mit weniger als {min_cases} Faellen: Schwellen werden nicht bewertet (nur Information).")

    print("\nEskalation:")
    for rule in criteria["escalation"]:
        v, after = rule["variant"], rule["after"]
        if after not in results:
            print(f"- {v}: noch nicht pruefbar (keine Ergebnisse fuer '{after}')")
            continue
        enough = n_by_variant[after] >= min_cases
        triggered = []
        for m in rule["trigger_any"]:
            thr, val = criteria["metrics"][m].get("threshold"), results[after][m]["value"]
            if thr is not None and val is not None and val < thr:
                triggered.append(f"{m} {val:.0%} < {thr:.0%}")
        note = "" if enough else f" (nur Information, unter {min_cases} Faellen)"
        print(f"- {v}: " + (f"AUSGELOEST durch {', '.join(triggered)}" if triggered else "nicht ausgeloest") + note)
        if v in results:
            succ = rule["success"]
            measured = rule["trigger_any"] if succ["measure"] == "trigger" else succ["measure"]
            parts, ok = [], True
            for m in measured:
                a, b = results[after][m]["value"], results[v][m]["value"]
                if a is None or b is None:
                    parts.append(f"{m}: keine Daten")
                    ok = False
                    continue
                parts.append(f"{m} {a:.0%} -> {b:.0%}")
                ok &= (b - a) >= succ["min_gain"]
            for m in succ.get("no_drop", []):
                a, b = results[after][m]["value"], results[v][m]["value"]
                if a is not None and b is not None:
                    parts.append(f"{m} {a:.0%} -> {b:.0%} (kein Rueckgang erlaubt)")
                    ok &= (a - b) <= succ.get("tolerance", 0)
            print(f"    Ergebnis: {'ERFOLG' if ok else 'kein Erfolg'} (min_gain {succ['min_gain']:.0%}): " + "; ".join(parts))
    print("\nSensitivitaet (immer): " + ", ".join(criteria.get("sensitivity", [])))


if __name__ == "__main__":
    main()
