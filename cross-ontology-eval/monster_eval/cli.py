"""Command-line entry points for every pipeline stage."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from .config import RunConfig
from .pipeline import Pipeline

LOGGER = logging.getLogger("monster_eval")


def canonical_file_stem(value: str) -> str:
    """Filesystem-safe deterministic stem for artifact directories."""
    import re

    slug = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    return slug or "record"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="monster-eval",
        description="Deterministic PF2e statblock graph evaluation infrastructure",
    )
    parser.add_argument("--config", default=None, help="Path to eval config JSON")
    parser.add_argument("--run-id", default=None, help="Reuse/create a named run directory")
    parser.add_argument("--force", action="store_true", help="Recompute cached stages")
    parser.add_argument("--record-id", default=None, help="Restrict to one record (debugging)")
    parser.add_argument("--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("inventory", help="Dataset inventory and schema report")
    sub.add_parser("integrity", help="Identity consistency checks")
    sub.add_parser("ir", help="Build canonical IR artifacts")
    sub.add_parser("graph", help="Build typed graph artifacts")
    sub.add_parser("validate", help="PF2e ontology conformance validation")
    sub.add_parser("pair", help="Build best_guess reference pairings")

    evaluate = sub.add_parser("evaluate", help="Align and score reference vs generated graphs")
    evaluate.add_argument("--generated-dir", default=None)
    evaluate.add_argument("--self-test", action="store_true")

    sub.add_parser("report", help="Aggregate per-creature reports")
    sub.add_parser("selftest", help="Full run using each reference as its own output")

    run = sub.add_parser("run", help="Execute the complete pipeline")
    run.add_argument("--generated-dir", default=None)
    run.add_argument("--self-test", action="store_true")

    attr = sub.add_parser("eval-attribute", help="Evaluate attribute classification/mapping case(s)")
    attr.add_argument("--input", required=True, help="JSON file: case object or list of cases")
    attr.add_argument("--output", default=None, help="Write JSON report to this path")

    abil = sub.add_parser("eval-ability", help="Evaluate LLM ability transformation case(s)")
    abil.add_argument("--input", required=True, help="JSON file: case object or list of cases")
    abil.add_argument("--output", default=None, help="Write JSON report to this path")

    rules = sub.add_parser("validate-rules", help="Validate PF2e graphs against versioned ruleset")
    rules.add_argument("--role", default="pf2e_reference")
    rules.add_argument("--output", default=None)

    show = sub.add_parser("show", help="Print one IR/graph summary")
    show.add_argument("--role", default="pf2e_reference")
    show.add_argument("--record-id", required=True)

    tx = sub.add_parser(
        "transform-and-evaluate",
        help="Transform a D&D 3.5 creature and compare its graph to the paired PF2e reference",
    )
    tx.add_argument("--source-id", default=None, help="Source creature id/file stem (single mode)")
    tx.add_argument("--target-id", default=None, help="Explicit PF2e reference creature id")
    tx.add_argument("--input", default=None, help="Source creature JSON path (single mode)")
    tx.add_argument("--run-id", dest="tx_run_id", default=None, help="Transformation run id")
    tx.add_argument("--output", default=None, help="Output directory for artifacts")
    tx.add_argument("--batch", action="store_true", help="Process reviewed equivalence list")
    tx.add_argument("--limit", type=int, default=None, help="Maximum batch items")
    tx.add_argument("--llm-mode", choices=["off", "live"], default="off", help="Category 3 mode")
    tx.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing artifacts (default: fail if output exists)",
    )
    return parser


def _pipeline(args: argparse.Namespace, config: RunConfig) -> Pipeline:
    return Pipeline(
        config,
        run_id=args.run_id,
        generated_dir=getattr(args, "generated_dir", None),
        force=args.force,
        record_id=getattr(args, "record_id", None),
    )


def _print_summary(value: dict[str, Any]) -> None:
    import json

    print(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    config = RunConfig.load(args.config)
    pipeline = _pipeline(args, config)
    command = args.command

    if command == "inventory":
        _print_summary(pipeline.inventory())
    elif command == "integrity":
        _print_summary(pipeline.integrity())
    elif command == "ir":
        records = pipeline.ir()
        _print_summary({role: len(values) for role, values in records.items()})
    elif command == "graph":
        graphs = pipeline.graph()
        _print_summary(
            {
                role: {
                    record_id: [graph.number_of_nodes(), graph.number_of_edges()]
                    for record_id, graph in sorted(values.items())
                }
                for role, values in graphs.items()
            }
        )
    elif command == "validate":
        _print_summary(pipeline.validate())
    elif command == "pair":
        _print_summary(pipeline.pair())
    elif command == "evaluate":
        evaluations = pipeline.evaluate(self_test=args.self_test)
        _print_summary([item["scores"] for item in evaluations[:5]])
    elif command == "report":
        _print_summary(pipeline.report())
    elif command in ("run", "selftest"):
        report = pipeline.run_all(self_test=(command == "selftest" or args.self_test))
        print(f"run_id={pipeline.run_id}")
        _print_summary(report["aggregate_scores"])
        _print_summary(report["processing"])
    elif command == "show":
        irs = pipeline.read_ir(args.role)
        graphs = pipeline.read_graphs(args.role)
        record = irs.get(args.role, {}).get(args.record_id)
        graph = graphs.get(args.role, {}).get(args.record_id)
        if record is None or graph is None:
            print(f"record {args.record_id!r} not found in role {args.role!r}", file=sys.stderr)
            return 1
        _print_summary(
            {
                "record_id": record.record_id,
                "creature": record.creature.model_dump(mode="json"),
                "abilities": [item.name for item in record.abilities],
                "attacks": [item.name for item in record.attacks],
                "graph_nodes": graph.number_of_nodes(),
                "graph_edges": graph.number_of_edges(),
                "unresolved": len(record.unresolved_text),
            }
        )
    elif command == "transform-and-evaluate":
        from .transform_pipeline import (
            resolve_batch_pairs,
            resolve_single_pair,
            run_transform_for_creature,
            write_transform_outputs,
        )
        from .util import write_json

        run_id = args.tx_run_id or args.run_id or config.run_id()
        output_root = Path(args.output) if args.output else config.artifacts_dir(run_id) / "transform_and_evaluate"
        if output_root.exists() and any(output_root.iterdir()) and not args.force:
            print(f"output directory is not empty: {output_root} (use --force)", file=sys.stderr)
            return 2
        output_root.mkdir(parents=True, exist_ok=True)

        if args.batch:
            pairs = resolve_batch_pairs(config)
            if args.limit is not None:
                pairs = pairs[: args.limit]
            batch_manifest = {
                "manifest_version": "1.0.0",
                "transform_run_id": run_id,
                "pair_count": len(pairs),
                "llm_mode": args.llm_mode,
                "config_versions": config.versions,
                "config_hashes": config.version_hashes,
                "items": [],
            }
            for item in pairs:
                try:
                    out = run_transform_for_creature(
                        source_path=Path(item["source_path"]),
                        target_path=Path(item["target_path"]),
                        source_creature_id=item["source_creature_id"],
                        target_creature_id=item["target_creature_id"],
                        config=config,
                        run_id=run_id,
                        llm_mode=args.llm_mode,
                    )
                    creature_dir = output_root / f"{canonical_file_stem(item['source_creature_id'])}__{canonical_file_stem(item['target_creature_id'])}"
                    paths = write_transform_outputs(out, creature_dir)
                    batch_manifest["items"].append({
                        "source_creature_id": item["source_creature_id"],
                        "target_creature_id": item["target_creature_id"],
                        "status": "ok",
                        "artifacts": paths,
                        "scores": (out.get("reference_eval") or {}).get("comparison", {}).get("scores"),
                    })
                except Exception as exc:  # keep batch alive; report failure explicitly
                    batch_manifest["items"].append({
                        "source_creature_id": item["source_creature_id"],
                        "target_creature_id": item["target_creature_id"],
                        "status": "error",
                        "error": f"{type(exc).__name__}: {exc}",
                    })
            write_json(output_root / "batch_manifest.json", batch_manifest)
            _print_summary({
                "transform_run_id": run_id,
                "pair_count": len(pairs),
                "ok": sum(1 for i in batch_manifest["items"] if i["status"] == "ok"),
                "errors": sum(1 for i in batch_manifest["items"] if i["status"] == "error"),
                "output": str(output_root),
            })
            return 0

        if not args.source_id and not args.input:
            parser.error("--source-id/--input is required unless --batch is used")
        if args.input:
            source_path = Path(args.input)
            source_id = args.source_id or f"dnd35:{canonical_file_stem(source_path.stem)}"
            if args.target_id:
                target_path = config.resolve(
                    str(config.get("paths", {}).get("pf2e", "monster_data/pf2e"))
                ) / f"pf2e_{canonical_file_stem(args.target_id)}.json"
                if not target_path.exists():
                    matches = sorted(target_path.parent.glob(f"*_{canonical_file_stem(args.target_id)}.json"))
                    if not matches:
                        parser.error(f"no PF2e reference file for target id {args.target_id!r}")
                    target_path = matches[0]
                target_id = args.target_id
            else:
                source_path, target_path, target_id = resolve_single_pair(config, source_id=source_id)
        else:
            source_path, target_path, target_id = resolve_single_pair(
                config, source_id=args.source_id, target_id=args.target_id
            )

        out = run_transform_for_creature(
            source_path=source_path,
            target_path=target_path,
            source_creature_id=args.source_id or f"dnd35:{canonical_file_stem(source_path.stem)}",
            target_creature_id=target_id,
            config=config,
            run_id=run_id,
            llm_mode=args.llm_mode,
        )
        paths = write_transform_outputs(out, output_root)
        _print_summary({"transform_run_id": run_id, "artifacts": paths, "manifest": out["manifest"]})
    elif command == "eval-attribute":
        from .eval_attribute import evaluate_attribute_case
        from .util import load_json, write_json
        payload = load_json(args.input)
        cases = payload if isinstance(payload, list) else payload.get("cases", [payload])
        results = [evaluate_attribute_case(case, config) for case in cases]
        out = results if isinstance(payload, list) else (results[0] if len(results) == 1 and "cases" not in payload else {"results": results})
        if args.output:
            write_json(args.output, out)
        _print_summary(out)
    elif command == "eval-ability":
        from .eval_ability import evaluate_ability_case
        from .util import load_json, write_json
        payload = load_json(args.input)
        cases = payload if isinstance(payload, list) else payload.get("cases", [payload])
        results = [evaluate_ability_case(case, config) for case in cases]
        out = results if isinstance(payload, list) else (results[0] if len(results) == 1 and "cases" not in payload else {"results": results})
        if args.output:
            write_json(args.output, out)
        _print_summary(out)
    elif command == "validate-rules":
        graphs = pipeline.read_graphs()
        role_graphs = graphs.get(args.role, {})
        from .rules import load_rules, validate_graphs_rules
        rules = load_rules(config)
        report = validate_graphs_rules(role_graphs, rules["document"])
        report["rules_sha256"] = rules["sha256"]
        if args.output:
            from .util import write_json
            write_json(args.output, report)
        _print_summary({k:v for k,v in report.items() if k != "results"})
    else:  # pragma: no cover - argparse enforces choices
        parser.error(f"unknown command: {command}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
