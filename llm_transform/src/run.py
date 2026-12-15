"""S7: Pipeline-Runner. Verbindet S1 bis S6 und schreibt pro Fall eine Zeile ins Run-Log.

Ablauf pro Fall: Fall laden -> Kontext (S3) -> Prompt (S4) -> Modell + Validator
(S5/S6, max_tries aus config.yaml bzw. der Variante) -> Zeile an logs/runs.jsonl ANHAENGEN.

Aufruf (Repo-Root):
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\run.py                          # config.yaml, alle Faelle
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\run.py --cases troll-01 zombie-01
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\run.py --variant repair         # Variante aus eval/variants.yaml
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\run.py --all-variants           # alle aktivierten Varianten
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\run.py --model llama3:8b --label vergleich

Varianten (Strategie, max_tries, anonymize, Modell) stehen in eval/variants.yaml, die Basis in
config.yaml, nicht hier. Das Label eines Laufs ist der Variantenname (oder --label).
"""
import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from context import build_context, load_config
from evalcfg import apply_variant, eval_hash, load_variants
from library import (
    apply_candidate, excluded_monsters, library_usage, load_candidates, schema_with_candidates,
)
from prompts import build_messages, prompt_hash
from repair import generate_validated

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/


def load_cases(cfg):
    path = ROOT / cfg["paths"]["cases_extracted"]
    if not path.exists():
        sys.exit(f"{path} fehlt. Zuerst: python llm_transform/src/extract.py")
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def partition_by_category(cases):
    """Faelle nach mapping_category gruppieren (Kat. 1/2/3 getrennte Wege).

    Dieses Modul (LLM) nutzt nur buckets['3']. Spaeter: Kat. 1 deterministisch,
    Kat. 2 Regeln; 'other' = fehlend/ungueltig.
    """
    buckets = {"1": [], "2": [], "3": [], "other": []}
    for c in cases:
        cat = str(c.get("mapping_category", "")).strip()
        if cat in ("1", "2", "3"):
            buckets[cat].append(c)
        else:
            buckets["other"].append(c)
    return buckets


def attempt_record(a):
    """Ein Versuch fuers Log (Rohantwort bleibt erhalten, damit nichts verloren geht)."""
    r = a["result"]
    return {
        "try": a["try"],
        "raw": r["raw"],
        "errors": a["errors"],
        "warnings": a["warnings"],
        "seconds": r["seconds"],
        "prompt_tokens": r["prompt_tokens"],
        "output_tokens": r["output_tokens"],
        "done_reason": r["done_reason"],
        "flags": r["flags"],
    }


def schema_hash(schema_obj):
    """Kurzer Hash des Schemas, das dem Modell tatsaechlich uebergeben wurde (inkl. Kandidaten-Erweiterung)."""
    raw = json.dumps(schema_obj, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def run_case(case, cfg, schema, run_id, label, model=None, variant=None):
    if str(case.get("mapping_category", "")).strip() != "3":
        raise ValueError(
            f"{case.get('case_id')}: mapping_category={case.get('mapping_category')!r}, "
            "LLM-Pipeline nur fuer Kategorie 3"
        )
    pipeline = cfg["pipeline"]
    ctx, ctx_meta = build_context(case, anonymize=pipeline["anonymize"])

    # Leckageschutz: Beispiele nie vom aktuellen Monster und nie von test-Monstern.
    exclude = excluded_monsters(case["monster_id"])
    candidates = load_candidates() if pipeline["use_candidates"] else None
    run_schema = schema_with_candidates(schema, candidates) if candidates else schema
    post = (lambda parsed: apply_candidate(parsed, candidates)) if candidates else None

    messages = build_messages(
        ctx, run_schema, pipeline["strategy"],
        exclude_monsters=exclude, anonymize=pipeline["anonymize"], candidates=candidates,
    )
    out = generate_validated(
        messages, run_schema, cfg, max_tries=pipeline["max_tries"], model=model, post=post
    )

    first = out["attempts"][0]["result"]  # Modell-Infos sind in allen Versuchen gleich
    return {
        "run_id": run_id,
        "label": label,
        "variant": variant,
        "eval_hash": eval_hash(),  # Stand von eval/*.yaml zum Zeitpunkt des Laufs
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "case_id": case["case_id"],
        "source_creature_id": case.get("source_creature_id", ""),
        "target_creature_id": case.get("target_creature_id", ""),
        "source_ability_id": case.get("source_ability_id", ""),
        "mapping_category": case.get("mapping_category", ""),
        "split": case["split"],
        "status": out["status"],  # ok | validation_failed | model_error
        "result": out["parsed"],  # geparstes JSON (auch bei validation_failed)
        "model": first["model"],
        "digest": first["digest"],
        "ollama_version": first["ollama_version"],
        "config": {
            "strategy": pipeline["strategy"],
            "max_tries": pipeline["max_tries"],
            "anonymize": pipeline["anonymize"],
            "use_candidates": pipeline["use_candidates"],
            "options": first["options"],
        },
        "prompt_hash": prompt_hash(messages),
        "schema_hash": schema_hash(run_schema),
        "library": library_usage(pipeline["strategy"], pipeline["use_candidates"], exclude),
        "context_meta": ctx_meta,  # u. a. name_replacements, name_leaked
        "extract_flags": case["flags"],  # z. B. term_not_in_description
        "attempts": [attempt_record(a) for a in out["attempts"]],
    }


def run_all(cases, cfg, schema, label, model, variant, log_path):
    """Ein Lauf ueber alle Faelle mit einer (ggf. variierten) Config."""
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    statuses, ability_status = Counter(), Counter()
    print(f"\n=== Lauf {run_id} | variante={variant or '-'} | label='{label}' ===")
    for case in cases:
        rec = run_case(case, cfg, schema, run_id, label, model=model, variant=variant)
        # Sofort anhaengen: bei Abbruch bleiben bereits fertige Faelle erhalten.
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        statuses[rec["status"]] += 1
        if rec["status"] == "ok":
            ability_status[rec["result"]["status"]] += 1
        n_err = len(rec["attempts"][-1]["errors"])
        secs = sum(a["seconds"] or 0 for a in rec["attempts"])
        print(
            f"{case['case_id']:<14} {rec['status']:<18} versuche={len(rec['attempts'])} "
            f"fehler={n_err} {secs:.1f}s"
        )
    print(f"{len(cases)} Faelle -> {log_path}")
    print("Status:", dict(statuses))
    if ability_status:
        print("Bei status=ok:", dict(ability_status))


def main():
    parser = argparse.ArgumentParser(description="S7: Pipeline ueber Faelle laufen lassen")
    parser.add_argument("--cases", nargs="*", help="case_ids (Default: alle)")
    parser.add_argument("--model", help="Modell ueberschreiben (Default: config.yaml)")
    parser.add_argument("--label", default="", help="Markierung des Laufs (Default: Variantenname)")
    parser.add_argument("--variant", help="Variante aus eval/variants.yaml")
    parser.add_argument("--all-variants", action="store_true", help="alle aktivierten Varianten nacheinander")
    args = parser.parse_args()

    cfg = load_config()
    schema = json.loads((ROOT / cfg["paths"]["schema"]).read_text(encoding="utf-8"))
    cases = load_cases(cfg)

    if args.cases:
        by_id = {c["case_id"]: c for c in cases}
        unknown = [c for c in args.cases if c not in by_id]
        if unknown:
            sys.exit(f"Unbekannte Faelle: {', '.join(unknown)}. Verfuegbar: {', '.join(by_id)}")
        cases = [by_id[c] for c in args.cases]

    by_cat = partition_by_category(cases)
    for cat in ("1", "2", "other"):
        if by_cat[cat]:
            label_cat = "ungueltig/leer" if cat == "other" else cat
            print(
                f"Nicht an LLM (Kat. {label_cat}):",
                ", ".join(c["case_id"] for c in by_cat[cat]),
            )
    cases = by_cat["3"]
    if not cases:
        sys.exit("Keine Faelle mit mapping_category=3.")

    if args.all_variants:
        variants = load_variants()
        names = [n for n, v in variants.items() if v.get("enabled", True)]
        skipped = [n for n in variants if n not in names]
        if skipped:
            print("Uebersprungen (enabled: false):", ", ".join(skipped))
    elif args.variant:
        names = [args.variant]
    else:
        names = [None]

    log_path = ROOT / cfg["paths"]["runs_log"]
    log_path.parent.mkdir(parents=True, exist_ok=True)

    for i, name in enumerate(names):
        vcfg = apply_variant(cfg, name) if name else cfg
        label = args.label or (name or "")
        run_all(cases, vcfg, schema, label, args.model, name, log_path)
        if i < len(names) - 1:
            time.sleep(1.1)  # eindeutige run_id (Zeitstempel in Sekunden)


if __name__ == "__main__":
    main()
