"""Evaluate LLM ability transformations (Module B)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import CODE_VERSION
from .ability_contract import AbilityEvalCase
from .ability_semantics import compare_components, extract_components
from .config import RunConfig
from .contracts import EvaluationStatus, Issue, ProvenanceBundle, EvaluationEnvelope, IdentifierBundle, metric
from .ids import ability_id, require_id, stable_case_id
from .rules import load_rules, validate_graph_rules
from .graph import build_graph
from . import ir
from .util import canonical_term, load_json, sha256_file


def _decision(output: dict[str, Any]) -> str | None:
    d = output.get("decision")
    if isinstance(d, str) and d:
        return d.lower()
    if output.get("unmappable") is True:
        return "unmappable"
    if output.get("mapped") is True:
        return "mapped"
    return None


def _load_semantic_references(config: RunConfig) -> dict[str, Any]:
    rel = config.get("semantic_references", "config/ability_semantic_references_v1.json")
    path = config.resolve(str(rel))
    if not path.exists():
        return {"path": path, "document": {"annotations": []}, "sha256": None}
    return {"path": path, "document": load_json(path), "sha256": sha256_file(path)}


def _find_reference(ref_doc: dict[str, Any], *, case_id: str | None, source_creature_id: str, source_ability_id: str) -> dict[str, Any] | None:
    for ann in (ref_doc.get("annotations") or []):
        if case_id and ann.get("case_id") == case_id:
            return ann
        if ann.get("source_creature_id") == source_creature_id and ann.get("source_ability_id") == source_ability_id:
            return ann
    return None


def _build_pf2e_ability_graph(ability_name: str, text: str, structured: dict[str, Any]) -> Any:
    # Minimal synthetic record for deterministic rule validation of generated ability text.
    name = ability_name or "Generated Ability"
    record = ir.IRRecord(
        ir_schema_version="1.0.0",
        record_id="generated:ability",
        source_system="generated",
        creature=ir.Creature(
            canonical_id="generated:ability:creature",
            name=ir.present(name),
            level=ir.present(1),
            size=ir.present("Medium"),
            rarity=ir.present("common"),
            source_system="generated",
            source_url=ir.unknown(),
            source_file="<generated>",
        ),
        statistics=ir.Statistics(
            armor_class=ir.present(10), hit_points=ir.present(10),
            fortitude=ir.present(0), reflex=ir.present(0), will=ir.present(0), perception=ir.present(0),
            strength=ir.present(0), dexterity=ir.present(0), constitution=ir.present(0), intelligence=ir.present(0), wisdom=ir.present(0), charisma=ir.present(0),
        ),
        abilities=[ir.Ability(
            name=name,
            category=ir.present("ability"),
            action_cost=ir.present(structured.get("action_cost")) if structured.get("action_cost") else ir.unknown(),
            frequency=ir.present(structured.get("frequency")) if structured.get("frequency") else ir.unknown(),
            requirements=ir.present(structured.get("requirements")) if structured.get("requirements") else ir.unknown(),
            triggers=ir.present(structured.get("trigger")) if structured.get("trigger") else ir.unknown(),
            range=ir.present(structured.get("range")) if structured.get("range") else ir.unknown(),
            targets=ir.present(structured.get("target") or structured.get("targets")) if (structured.get("target") or structured.get("targets")) else ir.unknown(),
            duration=ir.present(structured.get("duration")) if structured.get("duration") else ir.unknown(),
            effects=[ir.Effect(name=name, category=ir.present("effect"), text=ir.present(text))] if text else [],
            text=ir.present(text),
            parse_status=ir.PresenceStatus.PRESENT,
        )],
        provenance=ir.Provenance.make(file="<generated>", record_id="generated:ability", field="$"),
        extraction=ir.ExtractionMeta(adapters=["ability_eval_synthetic"], parsers=["none"], parser_version="1.0.0"),
    )
    return build_graph(record)


def evaluate_ability_case(case_input: dict[str, Any], config: RunConfig | None = None) -> dict[str, Any]:
    config = config or RunConfig.load()
    rules = load_rules(config)
    semref = _load_semantic_references(config)
    try:
        case = AbilityEvalCase.model_validate(case_input)
    except Exception as e:
        return EvaluationEnvelope(
            status=EvaluationStatus.INVALID_INPUT,
            module="ability",
            identifiers=IdentifierBundle(case_id=(case_input or {}).get("case_id") if isinstance(case_input, dict) else None),
            evaluator_version=CODE_VERSION,
            violations=[Issue(code="input.invalid_schema", message=str(e)).model_dump()],
            provenance=ProvenanceBundle(evaluator_version=CODE_VERSION, pf2e_rules_version=rules["document"].get("rules_version")),
        ).model_dump(mode="json")

    issues: list[Issue] = []
    unresolved: list[dict[str, Any]] = []
    try:
        source_creature_id = require_id(case.source_creature_id, field="source_creature_id")
    except ValueError as e:
        return EvaluationEnvelope(status=EvaluationStatus.INVALID_INPUT, module="ability", identifiers=IdentifierBundle(case_id=case.case_id), evaluator_version=CODE_VERSION, violations=[Issue(code="input.missing_source_creature_id", message=str(e)).model_dump()], provenance=ProvenanceBundle(evaluator_version=CODE_VERSION, pf2e_rules_version=rules["document"].get("rules_version"))).model_dump(mode="json")

    src = case.source_ability
    source_ability_id = src.source_ability_id or ability_id(source_creature_id, src.name or "ability", src.original_text)
    case_id = case.case_id or stable_case_id("abl", {"source_creature_id": source_creature_id, "source_ability_id": source_ability_id, "run": case.transformation_run_id})

    out = case.llm_output.model_dump(mode="json")
    decision = _decision(out)
    target_text = out.get("target_text") or out.get("structured", {}).get("text") or ""
    structured = out.get("structured") or {}

    # Reviewed references (separate sources): in-case reviewed_reference and versioned semantic references.
    reviewed = case.reviewed_reference or {}
    sem_ann = _find_reference(semref["document"], case_id=case_id, source_creature_id=source_creature_id, source_ability_id=source_ability_id)
    reference_for_components = sem_ann if sem_ann and sem_ann.get("component_correspondences") else None

    source_sem = extract_components(src.original_text, structured=src.extracted_context)
    target_sem = extract_components(target_text, structured=structured)
    comp = compare_components(source_sem, target_sem, reference=reference_for_components)

    # Mapping decision quality (SEPARATE from reconstruction correctness).
    expected_decision = reviewed.get("expected_decision") or (sem_ann or {}).get("expected_decision")
    decision_correct = None
    if expected_decision is None:
        unresolved.append({"kind": "decision_reference", "reason": "no_reviewed_expected_decision"})
    elif decision is None:
        issues.append(Issue(code="decision.missing", message="LLM output does not specify a mapping decision", path="llm_output.decision"))
        decision_correct = False
    else:
        # normalize: reconstructed counts as mapped-family for decision comparison
        def norm_dec(x):
            x = canonical_term(x)
            return "mapped" if x in ("mapped", "reconstructed", "partially_mapped") else x
        decision_correct = norm_dec(decision) == norm_dec(expected_decision)
        if not decision_correct:
            issues.append(Issue(code="decision.mismatch", message="Mapping decision differs from reviewed reference", expected=expected_decision, actual=decision, path="llm_output.decision"))

    # Functional preservation (reconstruction dimension; independent of decision correctness).
    if decision == "unmappable":
        if expected_decision and canonical_term(expected_decision) != "unmappable":
            issues.append(Issue(code="decision.unmappable_incorrect", message="Output marked unmappable but reviewed reference expects mapping/reconstruction", expected=expected_decision, actual=decision))
        preservation_status = "not_applicable_unmappable"
    else:
        preservation_status = "evaluated"
        if not src.original_text.strip():
            issues.append(Issue(code="input.missing_source_text", message="Original D&D ability text is required for functional preservation evaluation", path="source_ability.original_text"))

    # PF2e encoded rule validity (scoped, independent; NOT proof of complete PF2e correctness).
    pf2e_issues: list[dict[str, Any]] = []
    if decision == "unmappable":
        rules_result = {"status": "not_applicable", "issue_count": 0, "hard_issue_count": 0, "soft_issue_count": 0, "issues": []}
    else:
        graph = _build_pf2e_ability_graph(out.get("target_name") or src.name or "ability", target_text, structured)
        rules_result = validate_graph_rules(graph, rules["document"])
        pf2e_issues = rules_result.get("issues", [])
        for it in pf2e_issues:
            issues.append(Issue(**{k: v for k, v in it.items() if k in Issue.model_fields}))

    # Placeholder handling (pending_balancing is intentional, not a penalty).
    placeholders = out.get("placeholders") or {}
    placeholder_counts = {"pending_balancing": 0, "resolved": 0, "missing_required": 0, "unsupported_invented": 0, "unparsed_source": 0, "not_applicable": 0, "unknown_state": 0}
    for k, v in placeholders.items():
        vv = str(v)
        if vv in placeholder_counts:
            placeholder_counts[vv] += 1
            if vv in ("missing_required", "unsupported_invented"):
                issues.append(Issue(code=f"placeholder.{vv}", message=f"Placeholder {k} has state {vv}", path=f"llm_output.placeholders.{k}", severity="error" if vv == "unsupported_invented" else "warning"))
        else:
            placeholder_counts["unknown_state"] += 1
            unresolved.append({"kind": "placeholder_state", "field": k, "value": v, "reason": "unknown_placeholder_state"})

    # Schema validity (contract-level)
    schema_valid = bool(source_creature_id and (src.original_text.strip() or src.name))
    if not schema_valid:
        issues.append(Issue(code="schema.invalid", message="Ability case missing required source content", path="source_ability"))

    # Unsupported invention heuristic: target-only mechanical claims when source has no corresponding component (reported, not final truth)
    unsupported_inventions = [i for i in comp["items"] if i["status"] in ("target_only", "target_only_unconfirmed") and i["component"] in ("save", "damage", "conditions", "duration", "frequency", "action_cost")]
    for inv in unsupported_inventions:
        unresolved.append({"kind": "possible_unsupported_invention", "component": inv["component"], "reason": "target_has_component_not_found_in_source_extraction;_requires_review"})

    # Metrics (separate dimensions; no blended score)
    preservation_n = comp["recall_denominator"]
    preservation_num = comp["preserved"]
    precision_n = comp["precision_denominator"]
    precision_num = comp["preserved"]
    validity_n = 1 if decision != "unmappable" else 0
    validity_num = 1 if (decision != "unmappable" and rules_result.get("hard_issue_count", 0) == 0 and schema_valid) else 0
    decision_n = 1 if expected_decision is not None else 0
    decision_num = 1 if decision_correct else 0
    unresolved_n = comp["unresolved"] + len([u for u in unresolved if u.get("kind") not in ("possible_unsupported_invention",)])
    total_components = len(comp["items"])
    metrics = {
        "schema_validity": metric("schema_validity", 1 if schema_valid else 0, 1, notes="structural/contract validity of the evaluation case and output").model_dump(),
        "functional_preservation_diagnostic": metric("functional_preservation_diagnostic", preservation_num, preservation_n, notes="DIAGNOSTIC ONLY (unvalidated extractor). Component recall over deterministically comparable components; unresolved/ambiguous excluded; not proof of functional preservation.").model_dump(),
        "semantic_component_recall_diagnostic": metric("semantic_component_recall_diagnostic", preservation_num, preservation_n, notes="DIAGNOSTIC ONLY until extractor calibrated against expert annotations.").model_dump(),
        "semantic_component_precision_diagnostic": metric("semantic_component_precision_diagnostic", precision_num, precision_n, notes="DIAGNOSTIC ONLY until extractor calibrated against expert annotations.").model_dump(),
        "semantic_completeness_diagnostic": metric("semantic_completeness_diagnostic", preservation_num, preservation_n, notes="DIAGNOSTIC ONLY; same numerator/denom as recall; unresolved components excluded.").model_dump(),
        "encoded_pf2e_rule_validity_scoped": metric("encoded_pf2e_rule_validity_scoped", validity_num, validity_n, notes="Scoped encoded-rule check only (see rules scope). Passing is NOT proof of complete PF2e correctness. unmappable => n/a.").model_dump(),
        "mapping_decision_accuracy": metric("mapping_decision_accuracy", decision_num, decision_n, notes="Decision only (mapped/reconstructed vs unmappable); independent of reconstruction correctness. Requires reviewed expected decision.").model_dump(),
        "unsupported_invention_rate_heuristic": metric("unsupported_invention_rate_heuristic", len(unsupported_inventions), max(1, len(unsupported_inventions) + preservation_num), notes="Heuristic only; target-only mechanical claims require review/confirmation.").model_dump(),
        "unresolved_component_rate": metric("unresolved_component_rate", unresolved_n, max(1, total_components), notes="Includes components not deterministically extractable and missing references.").model_dump(),
        "pending_balancing_slot_rate": metric("pending_balancing_slot_rate", placeholder_counts["pending_balancing"], max(1, sum(placeholder_counts.values())), notes="Intentional pending balancing values; NOT missing semantic info and NOT penalized.").model_dump(),
    }

    # Reviewed semantic preservation (only when expert component correspondences exist)
    if reference_for_components:
        ref_items = [i for i in comp["items"] if i.get("reference_relation") is not None and not i.get("reference_relation") in ("ambiguous", "unresolved", None)]
        ref_den = len(ref_items)
        ref_num = sum(1 for i in ref_items if i.get("status") == "preserved")
        metrics["reviewed_semantic_preservation"] = metric("reviewed_semantic_preservation", ref_num, ref_den, notes="Based on expert component correspondences; only components with explicit reference relation counted.").model_dump()
    else:
        metrics["reviewed_semantic_preservation"] = metric("reviewed_semantic_preservation", 0, 0, notes="No expert component correspondences provided; unresolved.").model_dump()
        unresolved.append({"kind": "semantic_reference", "reason": "no_expert_component_correspondences"})

    status = EvaluationStatus.EVALUATED
    if not schema_valid:
        status = EvaluationStatus.INVALID_INPUT
    elif decision is None and not target_text and not structured:
        status = EvaluationStatus.UNRESOLVED

    return EvaluationEnvelope(
        status=status,
        module="ability",
        identifiers=IdentifierBundle(case_id=case_id, source_creature_id=source_creature_id, target_reference_id=case.target_pf2e_reference_id, source_ability_id=source_ability_id, transformation_run_id=case.transformation_run_id),
        reference_identifiers={"target_pf2e_reference_id": case.target_pf2e_reference_id, "expected_decision": expected_decision, "semantic_reference_case_id": (sem_ann or {}).get("case_id")},
        evaluator_version=CODE_VERSION,
        metrics=metrics,
        component_results=[{"source_components": source_sem, "target_components": target_sem, "comparison": comp, "preservation_status": preservation_status, "decision": decision, "decision_correct": decision_correct, "dimensions": {"decision": "mapping_decision_accuracy", "reconstruction_semantics": "semantic_component_*_diagnostic/reviewed_semantic_preservation", "encoded_rules": "encoded_pf2e_rule_validity_scoped", "structural": "schema_validity"}}],
        violations=[i.model_dump() for i in issues],
        unresolved_cases=unresolved,
        diagnostics={"decision": decision, "decision_correct": decision_correct, "rules_issue_count": rules_result.get("issue_count", 0), "hard_rule_issue_count": rules_result.get("hard_issue_count", 0), "soft_rule_issue_count": rules_result.get("soft_issue_count", 0), "placeholder_counts": placeholder_counts, "pf2e_rules_scope": rules["document"].get("scope"), "extractor_mode": comp.get("mode"), "extractor_calibrated": False},
        provenance=ProvenanceBundle(
            evaluator_version=CODE_VERSION,
            pf2e_rules_version=rules["document"].get("rules_version"),
            pf2e_ruleset_version=rules["sha256"],
            config_version=config.document.get("config_version"),
            config_sha256=config.version_hashes.get("eval_config_sha256"),
            transformation_system_version=case.metadata.get("transformation_system_version"),
            prompt_version=case.metadata.get("prompt_version"),
            model=case.metadata.get("model"),
        ),
    ).model_dump(mode="json")
