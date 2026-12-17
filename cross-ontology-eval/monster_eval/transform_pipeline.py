"""End-to-end transformation orchestration for one source creature.

Stages:
  source JSON -> extract components -> classify -> Cat1/Cat2/Cat3 transform -> merge IR
  -> graph -> (optional) compare to gold PF2e reference graph

The PF2e reference is used only for evaluation, never for generation.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import ir
from .classify import classify_components, partition_components
from .config import RunConfig
from .graph import build_graph, graph_to_dict
from .loader import adapt_pf2e, load_json
from .normalize import build_ir
from .ontology import OntologyValidator
from .rules import load_rules, validate_graph_rules
from .similarity import evaluate_pair
from .source_extract import extract_components
from .transform_cat1 import transform_cat1
from .transform_cat2 import transform_cat2
from .transform_contract import deterministic_id
from .transform_merge import merge_to_ir
from .util import canonical_json, canonical_term, sha256_text, write_json


def _read_dnd_record(path: Path) -> dict[str, Any]:
    data = load_json(path)
    stat_block = data.get("stat_block") or {}
    # Both shapes occur in the dataset: newer records use stat_block.list_fields,
    # while the d35-expanded files keep list-valued fields directly under stat_block.
    source_fields = stat_block.get("list_fields") or stat_block
    list_fields = {}
    for k, v in source_fields.items():
        if k == "search_document":
            continue
        list_fields[str(k)] = v if isinstance(v, list) else [v]
    return {
        "name": data.get("name"),
        "list_fields": list_fields,
        "description": data.get("description") or "",
        "metadata": data.get("metadata") or {},
        "source": data.get("source"),
        "_source_file": str(path),
        "_raw": data,
    }


def _load_llm_config_and_schema() -> tuple[dict[str, Any], dict[str, Any]]:
    """Load llm_transform configuration without adding a hard PyYAML dependency.

    The config is a small flat/nested mapping of scalars, lists and booleans; this
    minimal reader covers it deterministically. If PyYAML is installed in the
    runtime environment, prefer it for full YAML compatibility.
    """
    repo = Path(__file__).resolve().parents[2]
    text = (repo / "llm_transform" / "config.yaml").read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        cfg = yaml.safe_load(text)
    except ImportError:
        cfg = _parse_simple_yaml(text)
    schema = json.loads((repo / "llm_transform" / "schema" / "ability.schema.json").read_text(encoding="utf-8"))
    return cfg, schema


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse the limited YAML subset used by llm_transform/config.yaml."""
    root: dict[str, Any] = {}
    # Stack entries use a neutral container type: mappings are dicts, sequences lists.
    stack: list[tuple[int, Any]] = [(-1, root)]
    key_pending: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.split(" #", 1)[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if stripped.startswith("- "):
            # New sequence under the current mapping key, or an item of it.
            item = stripped[2:].strip().strip("'\"")
            if isinstance(parent, dict) and key_pending is not None:
                parent[key_pending] = [item]
                stack[-1] = (stack[-1][0], parent[key_pending])
                key_pending = None
            elif isinstance(parent, list):
                parent.append(item)
            continue
        key, _, value = stripped.partition(":")
        value = value.strip()
        if not value:
            # Default to a mapping; a following "- item" converts it to a list.
            child: dict[str, Any] = {}
            parent[key] = child
            stack.append((indent, child))
            key_pending = key
            continue
        if value.startswith("[") and value.endswith("]"):
            parent[key] = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
            continue
        if value.lower() in {"true", "false"}:
            parent[key] = value.lower() == "true"
            continue
        try:
            parent[key] = int(value)
        except ValueError:
            try:
                parent[key] = float(value)
            except ValueError:
                parent[key] = value.strip("'\"")
    return root


def run_transform_for_creature(
    *,
    source_path: Path,
    target_path: Path | None,
    source_creature_id: str,
    target_creature_id: str | None,
    config: RunConfig,
    run_id: str,
    llm_mode: str = "off",  # off|live|mock
    llm_call_fn: Any = None,
) -> dict[str, Any]:
    source = _read_dnd_record(source_path)
    components, extraction_failures = extract_components(source, source_creature_id=source_creature_id, source_file=str(source_path))
    classified = classify_components(components, config)
    partitions = partition_components(classified)

    results: list[dict[str, Any]] = []
    # Cat1
    for comp in partitions["category_1"]:
        results.append(transform_cat1(comp, run_id=run_id, target_creature_id=target_creature_id).model_dump(mode="json"))
    # Cat2
    for comp in partitions["category_2"]:
        results.append(transform_cat2(comp, run_id=run_id, target_creature_id=target_creature_id).model_dump(mode="json"))
    # Cat3
    # Some spec rows are Category 3 but explicitly do not expect an LLM call
    # (e.g. ambient text with no PF2e field). Process them deterministically as
    # unresolved/unmappable instead of sending them to the model.
    cat3_llm = []
    cat3_non_llm = []
    for comp in partitions["category_3"]:
        (cat3_llm if (comp.get("classification") or {}).get("expects_llm") else cat3_non_llm).append(comp)

    if cat3_non_llm:
        from .transform_contract import Classification, SourceComponent, TransformationResult, TransformStatus, result_id
        from .contracts import MappingOutcome
        from .ids import stable_case_id
        for comp in cat3_non_llm:
            cls = comp.get("classification") or {}
            results.append(TransformationResult(
                result_id=result_id(run_id, comp["source_component_id"], cls.get("mapping_spec_component_id")),
                transformation_run_id=run_id,
                transformation_case_id=stable_case_id("cat3nonllm", {"run": run_id, "source_component_id": comp["source_component_id"]}),
                source=SourceComponent(**{k: comp[k] for k in SourceComponent.model_fields if k in comp}).model_dump(),
                classification=Classification(**cls).model_dump(),
                outcome=MappingOutcome.NOT_APPLICABLE,
                decision=None,
                status=TransformStatus.UNMAPPABLE,
                transformation_method="none",
                original_source_value=comp.get("source_value"),
                targets=[],
                unmappable_reason="spec_expects_llm_false_no_pf2e_field",
                validation={"status":"unmappable"},
                provenance={"source_file": comp.get("source_file")},
            ).model_dump(mode="json"))

    if cat3_llm:
        if llm_mode == "off":
            from .transform_contract import Classification, SourceComponent, TransformationResult, TransformStatus, result_id
            from .contracts import MappingOutcome
            from .ids import stable_case_id
            for comp in cat3_llm:
                cls = comp.get("classification") or {}
                results.append(TransformationResult(
                    result_id=result_id(run_id, comp["source_component_id"], cls.get("mapping_spec_component_id")),
                    transformation_run_id=run_id,
                    transformation_case_id=stable_case_id("cat3skipped", {"run": run_id, "source_component_id": comp["source_component_id"]}),
                    source=SourceComponent(**{k: comp[k] for k in SourceComponent.model_fields if k in comp}).model_dump(),
                    classification=Classification(**cls).model_dump(),
                    outcome=MappingOutcome.INSUFFICIENT_SOURCE_INFORMATION,
                    decision=None,
                    status=TransformStatus.SKIPPED,
                    transformation_method="llm_transform",
                    original_source_value=comp.get("source_value"),
                    targets=[],
                    unresolved_reason="llm_disabled",
                    validation={"status":"skipped"},
                    provenance={"source_file": comp.get("source_file")},
                ).model_dump(mode="json"))
        else:
            from .llm_bridge import run_cat3_case
            llm_cfg, schema = _load_llm_config_and_schema()
            for comp in cat3_llm:
                comp2 = dict(comp)
                # Only non-sensitive structural context should reach the prompt.
                # Explicit source/target identity and the gold PF2e record stay outside.
                comp2["stat_block_context"] = {
                    k: v for k, v in (source.get("list_fields") or {}).items()
                    if k in {"Size/Type", "Hit Dice", "Armor Class", "Saves", "Abilities",
                             "Speed", "Space/Reach", "Challenge Rating"}
                }
                comp2["description"] = ""  # full prose can contain lore identity leaks
                comp2["target_creature_id"] = target_creature_id
                results.append(run_cat3_case(comp2, run_id=run_id, target_creature_id=target_creature_id, llm_cfg=llm_cfg, schema=schema, call_model_fn=llm_call_fn).model_dump(mode="json"))
    # Unclassified
    for comp in partitions["unclassified"]:
        from .transform_contract import Classification, SourceComponent, TransformationResult, TransformStatus, result_id
        from .contracts import MappingOutcome
        from .ids import stable_case_id
        cls = comp.get("classification") or {}
        results.append(TransformationResult(
            result_id=result_id(run_id, comp["source_component_id"], cls.get("mapping_spec_component_id")),
            transformation_run_id=run_id,
            transformation_case_id=stable_case_id("unclassified", {"run": run_id, "source_component_id": comp["source_component_id"]}),
            source=SourceComponent(**{k: comp[k] for k in SourceComponent.model_fields if k in comp}).model_dump(),
            classification=Classification(**cls).model_dump(),
            outcome=MappingOutcome.INSUFFICIENT_SOURCE_INFORMATION,
            decision=None,
            status=TransformStatus.UNRESOLVED,
            transformation_method="none",
            original_source_value=comp.get("source_value"),
            targets=[],
            unresolved_reason="unclassified_component",
            validation={"status":"unresolved"},
            provenance={"source_file": comp.get("source_file")},
        ).model_dump(mode="json"))

    generated_ir = merge_to_ir(source_record=source, source_creature_id=source_creature_id, target_creature_id=target_creature_id, transformation_run_id=run_id, results=results)
    generated_graph = build_graph(generated_ir)
    ontology = OntologyValidator(config).validate(generated_graph, generated_ir.record_id)
    rules = load_rules(config)
    rules_result = validate_graph_rules(generated_graph, rules["document"])

    reference_eval = None
    if target_path and target_creature_id:
        ref_raw = adapt_pf2e(target_path, load_json(target_path), role="pf2e_reference")
        ref_ir = build_ir(ref_raw, str(config.get("ir_schema_version")))
        ref_graph = build_graph(ref_ir)
        ref_ontology = OntologyValidator(config).validate(ref_graph, ref_ir.record_id)
        ref_rules = validate_graph_rules(ref_graph, rules["document"])
        evaluation = evaluate_pair(config, {"pair_id": f"{source_creature_id}__{target_creature_id}", "status": "evaluable", "reference_id": target_creature_id, "dnd_name": source_creature_id, "reference_name": ref_ir.creature.name.value}, ref_graph, generated_graph, reference_ir=ref_ir, output_ir=generated_ir, reference_validation=ref_ontology, output_validation=ontology)
        reference_eval = {
            "target_creature_id": target_creature_id,
            "target_path": str(target_path),
            "reference_ir": ref_ir.canonical_dict(),
            "reference_graph": graph_to_dict(ref_graph),
            "reference_ontology": ref_ontology,
            "reference_rules": ref_rules,
            "comparison": evaluation,
        }

    partition_report = {
        "category_1_count": len(partitions["category_1"]),
        "category_2_count": len(partitions["category_2"]),
        "category_3_count": len(partitions["category_3"]),
        "unclassified_count": len(partitions["unclassified"]),
        "extraction_failures": extraction_failures,
        "category_1": [c["source_component_id"] for c in partitions["category_1"]],
        "category_2": [c["source_component_id"] for c in partitions["category_2"]],
        "category_3": [c["source_component_id"] for c in partitions["category_3"]],
        "unclassified": [c["source_component_id"] for c in partitions["unclassified"]],
    }
    by_category = {"1": [], "2": [], "3": [], "unclassified": []}
    for r in results:
        cat = str((r.get("classification") or {}).get("mapping_category") or "unclassified")
        by_category.setdefault(cat, []).append(r)

    manifest = {
        "transform_run_id": run_id,
        "source_creature_id": source_creature_id,
        "target_creature_id": target_creature_id,
        "dataset_version": str(config.get("dataset_version", config.version_hashes.get("eval_config_sha256", "unknown"))),
        "source_path": str(source_path),
        "target_path": str(target_path) if target_path else None,
        "config_versions": config.versions,
        "config_hashes": config.version_hashes,
        "llm_mode": llm_mode,
        "component_count": len(components),
        "result_count": len(results),
        "partition_report": partition_report,
        "result_status_counts": _count(results, "status"),
        "result_outcome_counts": _count(results, "outcome"),
        "category_status_counts": {k: _count(v, "status") for k, v in by_category.items()},
        "generated_ir_hash": sha256_text(canonical_json(generated_ir.canonical_dict())),
        "generated_graph_hash": sha256_text(canonical_json(graph_to_dict(generated_graph))),
    }

    return {
        "manifest": manifest,
        "partition_report": partition_report,
        "components": components,
        "classified_components": classified,
        "results": results,
        "generated_ir": generated_ir.canonical_dict(),
        "generated_graph": graph_to_dict(generated_graph),
        "generated_ontology": ontology,
        "generated_rules": rules_result,
        "reference_eval": reference_eval,
    }


def resolve_single_pair(
    config: RunConfig,
    *,
    source_id: str,
    target_id: str | None = None,
) -> tuple[Path, str, str]:
    """Resolve an explicit source/target pair from the reviewed equivalence list.

    Identity is never inferred from names when an explicit target id is supplied.
    The source id may be a dnd35 record id (``dnd35:troll``) or a file stem.
    """
    from .integrity import check_dataset
    from .loader import load_dataset
    from .pairing import build_pairs

    loads = load_dataset(config)
    integrity = check_dataset(loads)
    pairs = build_pairs(config, loads, {"quarantined_reference_ids": []})["pairs"]
    quarantined = set(integrity.get("quarantined_reference_ids", []))
    source_key = canonical_term(str(source_id).removeprefix("dnd35:").removeprefix("dnd35_"))
    matches = [
        p for p in pairs
        if canonical_term(str(p.get("dnd_record_id") or "").removeprefix("dnd35:")) == source_key
        or canonical_term(str(p.get("dnd_name") or "")) == source_key
        or canonical_term(str(p.get("dnd_name") or "")).replace(" ", "_") == source_key
    ]
    if target_id:
        matches = [p for p in matches if str(p.get("reference_id")) == str(target_id)]
    if not matches:
        raise ValueError(f"no reviewed equivalence pair for source={source_id!r} target={target_id!r}")
    if len(matches) > 1:
        raise ValueError(f"ambiguous equivalence pairs for source={source_id!r}: {len(matches)}")
    pair = dict(matches[0])
    if pair.get("reference_id") in quarantined:
        pair["status"] = "evaluable_with_warning"
        pair["reason"] = "reference_record_quarantined_integrity_warning"
    # Find source JSON path deterministically from record id/name.
    source_key = canonical_term(str(pair.get("dnd_name") or source_key))
    file_stem = source_key.replace(" ", "_")
    dnd_roots = {
        role: config.resolve(str(config.get("paths", {}).get(role, f"monster_data/{role}")))
        for role in ("dnd35_expanded", "dnd35")
    }
    preferred_role = str(pair.get("dnd_record_id") or "").split(":", 1)[0]
    root_order = [dnd_roots[preferred_role]] if preferred_role in dnd_roots else []
    root_order += [root for role, root in dnd_roots.items() if root not in root_order]
    file_stem = canonical_term(source_key).replace(" ", "_")
    candidates: list[Path] = []
    for root in root_order:
        matches = sorted(
            {*root.glob(f"*{file_stem}*.json"), *root.glob(f"*{source_key}*.json")}
        )
        if matches:
            candidates = matches
            break
    if not candidates:
        raise ValueError(f"no source JSON found for {source_id!r}")
    source_path = candidates[0]
    target_path = config.resolve(str(pair["reference_path"]))
    return source_path, target_path, str(pair["reference_id"])


def resolve_batch_pairs(config: RunConfig) -> list[dict[str, str]]:
    """Return reviewed, evaluable pairs with resolved source/target paths."""
    from .integrity import check_dataset
    from .loader import load_dataset
    from .pairing import build_pairs

    loads = load_dataset(config)
    integrity = check_dataset(loads)
    pairs = build_pairs(config, loads, integrity)["pairs"]
    dnd_roots = {
        role: config.resolve(str(config.get("paths", {}).get(role, f"monster_data/{role}")))
        for role in ("dnd35_expanded", "dnd35")
    }
    out = []
    for pair in pairs:
        if str(pair.get("status")) not in {"evaluable", "evaluable_with_warning"}:
            continue
        source_key = canonical_term(str(pair.get("dnd_name") or ""))
        file_stem = source_key.replace(" ", "_")
        preferred_role = str(pair.get("dnd_record_id") or "").split(":", 1)[0]
        root_order = [dnd_roots[preferred_role]] if preferred_role in dnd_roots else []
        root_order += [root for role, root in dnd_roots.items() if root not in root_order]
        candidates: list[Path] = []
        for root in root_order:
            matches = sorted(
                {*root.glob(f"*{file_stem}*.json"), *root.glob(f"*{source_key}*.json")}
            )
            if matches:
                candidates = matches
                break
        if not candidates or not pair.get("reference_path"):
            continue
        out.append({
            "source_path": str(sorted(candidates)[0]),
            "target_path": str(config.resolve(str(pair["reference_path"]))),
            "source_creature_id": str(pair.get("dnd_record_id") or f"dnd35:{canonical_term(source_key)}".replace(" ", "_")),
            "target_creature_id": str(pair["reference_id"]),
        })
    return out


def _count(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for it in items:
        v = str(it.get(key))
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))


def write_transform_outputs(out: dict[str, Any], out_dir: Path) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "manifest": out_dir / "manifest.json",
        "partition_report": out_dir / "partition_report.json",
        "results": out_dir / "transformation_results.json",
        "generated_ir": out_dir / "generated_ir.json",
        "generated_graph": out_dir / "generated_graph.json",
        "generated_ontology": out_dir / "generated_ontology.json",
        "generated_rules": out_dir / "generated_rules.json",
    }
    write_json(paths["manifest"], out["manifest"])
    write_json(paths["partition_report"], out["partition_report"])
    write_json(paths["results"], out["results"])
    write_json(paths["generated_ir"], out["generated_ir"])
    write_json(paths["generated_graph"], out["generated_graph"])
    write_json(paths["generated_ontology"], out["generated_ontology"])
    write_json(paths["generated_rules"], out["generated_rules"])
    if out.get("reference_eval"):
        paths["reference_eval"] = out_dir / "reference_eval.json"
        write_json(paths["reference_eval"], out["reference_eval"])
        paths["reference_ir"] = out_dir / "reference_ir.json"
        write_json(paths["reference_ir"], out["reference_eval"]["reference_ir"])
        paths["reference_graph"] = out_dir / "reference_graph.json"
        write_json(paths["reference_graph"], out["reference_eval"]["reference_graph"])
    return {k: str(v) for k, v in paths.items()}
