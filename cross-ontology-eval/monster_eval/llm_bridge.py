"""Bridge to the existing llm_transform pipeline.

This module keeps the LLM isolated: it passes only anonymized context to the
model and reattaches IDs/provenance outside the prompt.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from .contracts import MappingOutcome
from .ids import ability_id, stable_case_id
from .transform_contract import (
    Classification,
    PresenceStatus,
    SourceComponent,
    TargetValue,
    TransformationResult,
    TransformStatus,
    result_id,
    target_component_id,
)
from .util import canonical_json, sha256_text


def _llm_transform_root() -> Path:
    return Path(__file__).resolve().parents[2] / "llm_transform" / "src"


def _import_llm_modules(*, include_repair: bool = True) -> dict[str, Any]:
    import sys
    import types

    root = _llm_transform_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        import yaml  # noqa: F401  # llm_transform/src/context.py imports it eagerly
    except ImportError:
        # Keep the bridge usable in environments without PyYAML. The bridge
        # loads llm_transform config/schema itself; context.build_context only
        # needs json/re, so a tiny stub is sufficient for module import.
        yaml_stub = types.ModuleType("yaml")
        yaml_stub.safe_load = lambda text: {}
        sys.modules.setdefault("yaml", yaml_stub)
    import context as llm_context  # type: ignore
    import prompts as llm_prompts  # type: ignore
    import validate as llm_validate  # type: ignore

    result: dict[str, Any] = {
        "context": llm_context,
        "prompts": llm_prompts,
        "validate": llm_validate,
    }
    if include_repair:
        # repair imports the live model/Ollama adapter; avoid it for injected
        # model functions (tests) so the bridge stays offline-friendly.
        import repair as llm_repair  # type: ignore

        result["repair"] = llm_repair
    return result


def _masking_name(source_creature_id: str) -> str:
    """Human-readable name token used by the existing name masker.

    The existing ``context.mask_name`` masks a space-separated monster_id. Passing
    the full stable ID (``dnd35_troll``) would not mask the creature name ``Troll``.
    """
    value = str(source_creature_id or "").removeprefix("dnd35:").removeprefix("dnd35_")
    value = value.replace("_", " ").strip()
    return value or "monster"


def build_llm_case(source: dict[str, Any], *, run_id: str) -> dict[str, Any]:
    cls = source.get("classification") or {}
    source_creature_id = source["source_creature_id"]
    src_name = str(source.get("source_value") or source.get("source_component_name") or "ability")
    source_text = str(source.get("source_text") or "")
    source_ability = ability_id(source_creature_id, src_name, source_text)
    case_id = stable_case_id("cat3", {
        "run": run_id,
        "source_creature_id": source_creature_id,
        "source_component_id": source.get("source_component_id"),
        "source_ability_id": source_ability,
    })
    stat_block_fields = source.get("stat_block_context") or {}
    description = str(source.get("description") or source_text)
    return {
        "case_id": case_id,
        "monster_id": source_creature_id,
        "source_creature_id": source_creature_id,
        "target_creature_id": source.get("target_creature_id") or "",
        "source_ability_id": source_ability,
        "mapping_category": "3",
        "source_attribute": source.get("source_attribute"),
        "source_value": src_name,
        "split": "dev",
        "status": "proposed",
        "description": description,
        "stat_block_fields": stat_block_fields,
        # IDs above are for logs/trace only; context.build_context ignores them.
        "_spec_component_id": cls.get("mapping_spec_component_id"),
        "_source_component_id": source.get("source_component_id"),
    }


def run_cat3_case(
    source: dict[str, Any],
    *,
    run_id: str,
    target_creature_id: str | None,
    llm_cfg: dict[str, Any],
    schema: dict[str, Any],
    model: str | None = None,
    call_model_fn: Callable[..., dict[str, Any]] | None = None,
) -> TransformationResult:
    mods = _import_llm_modules(include_repair=call_model_fn is None)
    llm_context = mods["context"]
    llm_prompts = mods["prompts"]
    llm_repair = mods.get("repair")

    # Never put raw descriptive prose in the bridge case: lore text can reveal
    # the creature even after name masking. Only structural stat-block context
    # and the ability text are needed for reconstruction.
    source = dict(source)
    source["description"] = ""
    case = build_llm_case(source, run_id=run_id)
    # The LLM case carries identity fields only for outer-loop bookkeeping.
    # Build the context from a copy with those fields removed so even a future
    # change to context.build_context cannot leak IDs into the prompt.
    prompt_case = {
        "case_id": case["case_id"],
        # Only the human-readable name token is used for masking; stable IDs stay
        # in `case` for logs and provenance outside the prompt.
        "monster_id": _masking_name(str(source.get("source_creature_id", ""))),
        "source_attribute": case["source_attribute"],
        "source_value": case["source_value"],
        "stat_block_fields": case["stat_block_fields"],
        "description": case["description"],
    }
    ctx, ctx_meta = llm_context.build_context(prompt_case, anonymize=True)
    # Hard safety check: no raw IDs/target IDs/name tokens in prompt context.
    if ctx_meta.get("name_leaked"):
        raise ValueError("name leakage detected in anonymized prompt context")
    ctx_json = canonical_json(ctx).lower()
    for forbidden in [
        str(source.get("source_creature_id", "")).lower(),
        _masking_name(str(source.get("source_creature_id", ""))).lower(),
        str(source.get("target_creature_id") or target_creature_id or "").lower(),
        str(source.get("description", "")).lower(),
    ]:
        if forbidden and len(forbidden) > 3 and forbidden in ctx_json:
            raise ValueError(f"reference/id leakage detected in prompt context: {forbidden}")

    messages = llm_prompts.build_messages(ctx, schema, llm_cfg.get("pipeline", {}).get("strategy", "zero_shot"),
                                          exclude_monsters=set(), anonymize=True, candidates=None)

    if call_model_fn is None:
        out = llm_repair.generate_validated(messages, schema, llm_cfg, max_tries=int(llm_cfg.get("pipeline", {}).get("max_tries", 0)), model=model)
    else:
        # test hook: returns same shape as generate_validated
        out = call_model_fn(messages=messages, schema=schema, cfg=llm_cfg, model=model)

    base = {
        "result_id": result_id(run_id, source["source_component_id"], (source.get("classification") or {}).get("mapping_spec_component_id")),
        "transformation_run_id": run_id,
        "transformation_case_id": case["case_id"],
        "source": SourceComponent(**{k: source[k] for k in SourceComponent.model_fields if k in source}).model_dump(),
        "classification": Classification(**(source.get("classification") or {})).model_dump(),
        "transformation_method": "llm_transform",
        "rule_id": None,
        "original_source_value": source.get("source_value"),
        "provenance": {
            "source_file": source.get("source_file"),
            "source_field_path": source.get("source_field_path"),
            "prompt_hash": sha256_text(canonical_json(messages))[:12],
            "schema_hash": sha256_text(canonical_json(schema))[:12],
            "context_meta": ctx_meta,
            "source_ability_id": case["source_ability_id"],
        },
    }

    parsed = out.get("parsed")
    attempts = out.get("attempts") or []
    model_ref = None
    if attempts:
        last = attempts[-1].get("result") or {}
        model_ref = {
            "model": last.get("model"),
            "digest": last.get("digest"),
            "ollama_version": last.get("ollama_version"),
            "options": last.get("options"),
        }
    validation = {
        "status": out.get("status"),
        "attempts": len(attempts),
        "errors": (attempts[-1].get("errors") if attempts else []),
        "warnings": (attempts[-1].get("warnings") if attempts else []),
        "attempt_summaries": [
            {
                "try": a.get("try"),
                "errors": a.get("errors"),
                "warnings": a.get("warnings"),
                "seconds": (a.get("result") or {}).get("seconds"),
                "prompt_tokens": (a.get("result") or {}).get("prompt_tokens"),
                "output_tokens": (a.get("result") or {}).get("output_tokens"),
                "done_reason": (a.get("result") or {}).get("done_reason"),
            }
            for a in attempts
        ],
    }

    if out.get("status") != "ok" or not isinstance(parsed, dict):
        return TransformationResult(
            **base,
            outcome=MappingOutcome.INSUFFICIENT_SOURCE_INFORMATION,
            decision=None,
            status=TransformStatus.VALIDATION_FAILED if out.get("status") == "validation_failed" else TransformStatus.ERROR,
            model_ref=model_ref,
            targets=[],
            unresolved_reason=f"llm_{out.get('status')}",
            validation=validation,
            diagnostics={"raw_present": bool(attempts and (attempts[-1].get('result') or {}).get('raw'))},
        )

    ability = parsed.get("ability") or {}
    llm_status = parsed.get("status")
    if llm_status == "unmappable":
        return TransformationResult(
            **base,
            outcome=MappingOutcome.UNMAPPABLE,
            decision="unmappable",
            status=TransformStatus.UNMAPPABLE,
            model_ref=model_ref,
            targets=[],
            unmappable_reason=parsed.get("unmappable_reason") or "unmappable",
            validation=validation,
            diagnostics={"preserved_function": parsed.get("preserved_function")},
        )

    # mapped
    placeholders = {}
    for slot in ability.get("slots") or []:
        sid = slot.get("id")
        if not sid:
            continue
        st = slot.get("resolution_status")
        placeholders[sid] = "pending_balancing" if st == "pending" else (st or "pending_balancing")

    target = TargetValue(
        target_creature_id=target_creature_id,
        target_component_id=target_component_id(source["source_component_id"], f"abilities.{case['source_ability_id']}"),
        target_field_path=f"abilities.{case['source_ability_id']}",
        target_node_type="Ability",
        target_attribute=ability.get("name") or str(source.get("source_value") or "ability"),
        value={
            "llm_ability": ability,
            "preserved_function": parsed.get("preserved_function"),
            "unmappable_reason": parsed.get("unmappable_reason"),
            "source_ability_id": case["source_ability_id"],
        },
        value_status=PresenceStatus.PRESENT,
        placeholders=placeholders,
        provenance_note="llm_reconstructed_no_balancing_numbers",
    )
    return TransformationResult(
        **base,
        outcome=MappingOutcome.RECONSTRUCTED,
        decision="reconstructed",
        status=TransformStatus.OK,
        model_ref=model_ref,
        targets=[target],
        validation=validation,
        diagnostics={"preserved_function": parsed.get("preserved_function")},
    )
