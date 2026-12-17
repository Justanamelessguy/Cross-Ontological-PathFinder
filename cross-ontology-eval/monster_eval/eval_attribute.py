"""Evaluate attribute/component classification and mapping decisions (Module A)."""

from __future__ import annotations

from typing import Any

from . import CODE_VERSION
from .attribute_mapping import deterministic_rule, load_mapping_spec, spec_index
from .config import RunConfig
from .contracts import EvaluationStatus, Issue, ProvenanceBundle, EvaluationEnvelope, IdentifierBundle, MappingOutcome, metric
from .ids import component_id, require_id, stable_case_id
from .util import canonical_term


def _norm(v: Any) -> Any:
    if isinstance(v, str):
        return canonical_term(v)
    return v


def evaluate_attribute_case(case: dict[str, Any], config: RunConfig | None = None) -> dict[str, Any]:
    config = config or RunConfig.load()
    spec = load_mapping_spec(config)
    index = spec_index(spec["document"])

    try:
        source_creature_id = require_id(case.get("source_creature_id"), field="source_creature_id")
    except ValueError as e:
        return EvaluationEnvelope(
            status=EvaluationStatus.INVALID_INPUT,
            module="attribute",
            identifiers=IdentifierBundle(case_id=case.get("case_id")),
            evaluator_version=CODE_VERSION,
            violations=[Issue(code="input.missing_source_creature_id", message=str(e)).model_dump()],
            provenance=ProvenanceBundle(evaluator_version=CODE_VERSION, mapping_spec_version=spec["document"].get("spec_version"), config_version=config.document.get("config_version"), config_sha256=config.version_hashes.get("eval_config_sha256")),
        ).model_dump(mode="json")

    source_component = case.get("source_component") or {}
    comp_name = source_component.get("component") or source_component.get("name") or "component"
    field_path = source_component.get("field_path") or source_component.get("source_attribute") or comp_name
    source_component_id = case.get("source_component_id") or component_id(source_creature_id, str(field_path), source_component.get("value"))
    case_id = case.get("case_id") or stable_case_id("attr", {"source_creature_id": source_creature_id, "source_component_id": source_component_id, "field_path": field_path})

    spec_id = case.get("mapping_spec_component_id") or case.get("spec_component_id")
    spec_entry = index.get(spec_id) if spec_id else None
    predicted = case.get("prediction") or {}
    actual = case.get("actual") or case.get("observed") or {}

    issues: list[Issue] = []
    unresolved: list[dict[str, Any]] = []
    component_results: list[dict[str, Any]] = []

    if spec_id and not spec_entry:
        issues.append(Issue(code="spec.unknown_component", message=f"Unknown mapping spec component id: {spec_id}", severity="error", path="mapping_spec_component_id"))
    if not source_component:
        issues.append(Issue(code="input.missing_source_component", message="source_component is required", severity="error"))
    if not predicted:
        issues.append(Issue(code="input.missing_prediction", message="prediction is required", severity="error"))

    # Category evaluation
    expected_category = spec_entry.get("category") if spec_entry else case.get("expected_category")
    predicted_category = predicted.get("category")
    category_correct = None
    if expected_category is None:
        unresolved.append({"kind": "category", "reason": "no_expected_category_available", "spec_component_id": spec_id})
    elif predicted_category is None:
        issues.append(Issue(code="prediction.missing_category", message="Predicted category missing", path="prediction.category"))
        category_correct = False
    else:
        category_correct = int(predicted_category) == int(expected_category)
        if not category_correct:
            issues.append(Issue(code="category.mismatch", message="Predicted category does not match mapping spec", path="prediction.category", expected=expected_category, actual=predicted_category))

    # Target evaluation
    expected_target = spec_entry.get("target_attribute") if spec_entry else case.get("expected_target_attribute")
    predicted_target = predicted.get("target_attribute")
    target_correct = None
    if expected_target is None:
        unresolved.append({"kind": "target", "reason": "no_expected_target_available", "spec_component_id": spec_id})
    elif predicted_target is None:
        # unmappable may have no target
        pred_outcome = predicted.get("outcome")
        if pred_outcome in (MappingOutcome.UNMAPPABLE.value, MappingOutcome.NOT_APPLICABLE.value):
            target_correct = True
        else:
            issues.append(Issue(code="prediction.missing_target", message="Predicted target attribute missing", path="prediction.target_attribute"))
            target_correct = False
    else:
        target_correct = _norm(predicted_target) == _norm(expected_target) or _norm(expected_target) in _norm(predicted_target)
        if not target_correct:
            issues.append(Issue(code="target.mismatch", message="Predicted target attribute does not match spec", path="prediction.target_attribute", expected=expected_target, actual=predicted_target))

    # Outcome evaluation
    expected_outcome = case.get("expected_outcome")
    predicted_outcome = predicted.get("outcome")
    outcome_correct = None
    if expected_outcome is None:
        # derive weak expectation from category when possible
        if expected_category == 1:
            expected_outcome = MappingOutcome.TRANSFERRED.value
        elif expected_category == 2:
            expected_outcome = MappingOutcome.TRANSFORMED.value
        elif expected_category == 3:
            expected_outcome = None
    if expected_outcome is None:
        unresolved.append({"kind": "outcome", "reason": "no_expected_outcome_available"})
    elif predicted_outcome is None:
        issues.append(Issue(code="prediction.missing_outcome", message="Predicted mapping outcome missing", path="prediction.outcome"))
        outcome_correct = False
    else:
        outcome_correct = _norm(predicted_outcome) == _norm(expected_outcome)
        if not outcome_correct:
            issues.append(Issue(code="outcome.mismatch", message="Predicted outcome does not match expected outcome", path="prediction.outcome", expected=expected_outcome, actual=predicted_outcome))

    # Category-specific checks
    rule_result = None
    if spec_entry and spec_entry.get("category") == 1:
        # direct correspondence: no invented target when unmapped source, and no extra mechanics can only be checked if provided
        if predicted.get("invented_target_component"):
            issues.append(Issue(code="cat1.invented_target", message="Category 1 mapping invented unsupported target component", path="prediction.invented_target_component", actual=predicted.get("invented_target_component")))
        if actual.get("extra_mechanics_transferred"):
            issues.append(Issue(code="cat1.extra_mechanics", message="Category 1 transfer added mechanics not present in named component", path="actual.extra_mechanics_transferred", actual=actual.get("extra_mechanics_transferred")))
    elif spec_entry and spec_entry.get("category") == 2:
        rule_id = spec_entry.get("transform_rule_id")
        source_payload = case.get("source_component", {})
        rule_result = deterministic_rule(rule_id, source_payload) if rule_id else {"status": "unresolved", "reason": "missing_rule_id"}
        if rule_result.get("status") == "ok":
            expected_value = rule_result.get("value")
            predicted_value = predicted.get("value")
            if predicted_value is None:
                unresolved.append({"kind": "value", "reason": "predicted_value_missing_for_rule_evaluation", "rule_id": rule_id})
            elif _norm(predicted_value) != _norm(expected_value):
                issues.append(Issue(code="cat2.value_mismatch", message="Rule-based transformed value does not match deterministic recalculation", path="prediction.value", expected=expected_value, actual=predicted_value, rule_id=rule_id))
        else:
            unresolved.append({"kind": "rule", "reason": rule_result.get("reason"), "rule_id": rule_id})
        # boundary/rounding checks when both present
        if case.get("expected_boundary_behavior") and predicted.get("boundary_behavior") != case.get("expected_boundary_behavior"):
            issues.append(Issue(code="cat2.boundary_mismatch", message="Boundary/rounding behavior mismatch", path="prediction.boundary_behavior", expected=case.get("expected_boundary_behavior"), actual=predicted.get("boundary_behavior"), rule_id=rule_id))
    elif spec_entry and spec_entry.get("category") == 3:
        if predicted_outcome == MappingOutcome.UNMAPPABLE.value:
            if not predicted.get("unmappability_justification"):
                issues.append(Issue(code="cat3.unmappability_unjustified", message="Unmappable Category 3 outcome lacks justification", path="prediction.unmappability_justification"))
        else:
            # semantic preservation requires reviewed reference or explicit unresolved
            if not case.get("reviewed_reference"):
                unresolved.append({"kind": "semantic_preservation", "reason": "category3_requires_reviewed_reference_or_explicit_annotation", "spec_component_id": spec_id})
            if predicted.get("unsupported_invention"):
                issues.append(Issue(code="cat3.unsupported_invention", message="Semantic reconstruction contains unsupported invented mechanics", path="prediction.unsupported_invention", actual=predicted.get("unsupported_invention")))

    status = EvaluationStatus.EVALUATED
    if any(i.severity == "error" and i.code.startswith("input.") for i in issues):
        status = EvaluationStatus.INVALID_INPUT
    elif unresolved and not issues:
        status = EvaluationStatus.UNRESOLVED
    elif unresolved:
        status = EvaluationStatus.EVALUATED  # partial: issues + unresolved both reported

    component_results.append({
        "source_component_id": source_component_id,
        "field_path": field_path,
        "spec_component_id": spec_id,
        "expected_category": expected_category,
        "predicted_category": predicted_category,
        "category_correct": category_correct,
        "expected_target": expected_target,
        "predicted_target": predicted_target,
        "target_correct": target_correct,
        "expected_outcome": expected_outcome,
        "predicted_outcome": predicted_outcome,
        "outcome_correct": outcome_correct,
        "rule_result": rule_result,
        "unresolved": unresolved,
    })

    metrics = {}
    def add_bool_metric(name: str, value: bool | None):
        if value is None:
            metrics[name] = metric(name, 0, 0, notes="no_deterministic_reference").model_dump()
        else:
            metrics[name] = metric(name, 1 if value else 0, 1).model_dump()
    add_bool_metric("category_accuracy", category_correct)
    add_bool_metric("target_accuracy", target_correct)
    add_bool_metric("outcome_accuracy", outcome_correct)

    return EvaluationEnvelope(
        status=status,
        module="attribute",
        identifiers=IdentifierBundle(case_id=case_id, source_creature_id=source_creature_id, source_component_id=source_component_id, transformation_run_id=case.get("transformation_run_id")),
        reference_identifiers={"spec_component_id": spec_id, "target_reference_id": case.get("target_reference_id")},
        evaluator_version=CODE_VERSION,
        metrics=metrics,
        component_results=component_results,
        violations=[i.model_dump() for i in issues],
        unresolved_cases=unresolved,
        diagnostics={"category": expected_category, "predicted_category": predicted_category},
        provenance=ProvenanceBundle(
            evaluator_version=CODE_VERSION,
            mapping_spec_version=spec["document"].get("spec_version"),
            config_version=config.document.get("config_version"),
            config_sha256=config.version_hashes.get("eval_config_sha256"),
            transformation_system_version=case.get("transformation_system_version"),
            prompt_version=(case.get("metadata") or {}).get("prompt_version"),
            model=(case.get("metadata") or {}).get("model"),
        ),
    ).model_dump(mode="json")
