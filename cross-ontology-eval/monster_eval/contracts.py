"""Shared evaluation contracts for attribute, ability, and creature modules.

These contracts keep evaluation dimensions separate and make unresolved/missing
information explicit. They do not score transformations by themselves.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EvaluationStatus(str, Enum):
    EVALUATED = "evaluated"
    UNRESOLVED = "unresolved"
    INVALID_INPUT = "invalid_input"
    MISSING_REFERENCE = "missing_reference"
    UNSUPPORTED_FORMAT = "unsupported_format"
    EVALUATION_FAILED = "evaluation_failed"


class MappingOutcome(str, Enum):
    TRANSFERRED = "transferred"
    TRANSFORMED = "transformed"
    RECONSTRUCTED = "reconstructed"
    UNMAPPABLE = "unmappable"
    INSUFFICIENT_SOURCE_INFORMATION = "insufficient_source_information"
    NOT_APPLICABLE = "not_applicable"


class DecisionOutcome(str, Enum):
    MAPPED = "mapped"
    RECONSTRUCTED = "reconstructed"
    PARTIALLY_MAPPED = "partially_mapped"
    UNMAPPABLE = "unmappable"


class PlaceholderState(str, Enum):
    PENDING_BALANCING = "pending_balancing"
    RESOLVED = "resolved"
    MISSING_REQUIRED = "missing_required"
    UNSUPPORTED_INVENTED = "unsupported_invented"
    UNPARSED_SOURCE = "unparsed_source"


class Metric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    numerator: float | int
    denominator: float | int
    value: float | None
    unit: str = "ratio"
    averaging: Literal["micro", "macro", "n/a"] = "micro"
    missing_treatment: str = "excluded_from_denominator_and_reported_separately"
    unresolved_treatment: str = "excluded_from_denominator_and_reported_separately"
    notes: str = ""


class IdentifierBundle(BaseModel):
    model_config = ConfigDict(extra="allow")

    case_id: str | None = None
    source_creature_id: str | None = None
    target_reference_id: str | None = None
    source_component_id: str | None = None
    source_ability_id: str | None = None
    transformation_run_id: str | None = None


class ProvenanceBundle(BaseModel):
    model_config = ConfigDict(extra="allow")

    evaluator_version: str
    mapping_spec_version: str | None = None
    pf2e_rules_version: str | None = None
    pf2e_ruleset_version: str | None = None
    config_version: str | None = None
    config_sha256: str | None = None
    transformation_system_version: str | None = None
    prompt_version: str | None = None
    model: str | None = None
    generated_at_for_reference_only: str | None = None


class Issue(BaseModel):
    model_config = ConfigDict(extra="allow")

    code: str
    message: str
    severity: Literal["error", "warning", "info"] = "error"
    path: str | None = None
    rule_id: str | None = None
    expected: Any = None
    actual: Any = None


class EvaluationEnvelope(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: EvaluationStatus
    module: Literal["attribute", "ability", "creature", "rules"]
    identifiers: IdentifierBundle
    reference_identifiers: dict[str, Any] = Field(default_factory=dict)
    evaluator_version: str
    metrics: dict[str, Metric | dict[str, Any]] = Field(default_factory=dict)
    component_results: list[dict[str, Any]] = Field(default_factory=list)
    violations: list[Issue] = Field(default_factory=list)
    unresolved_cases: list[dict[str, Any]] = Field(default_factory=list)
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    provenance: ProvenanceBundle
    notes: list[str] = Field(default_factory=list)


def metric(
    name: str,
    numerator: float | int,
    denominator: float | int,
    *,
    unit: str = "ratio",
    averaging: Literal["micro", "macro", "n/a"] = "micro",
    missing_treatment: str = "excluded_from_denominator_and_reported_separately",
    unresolved_treatment: str = "excluded_from_denominator_and_reported_separately",
    notes: str = "",
) -> Metric:
    value = None if denominator == 0 else round(float(numerator) / float(denominator), 6)
    return Metric(
        name=name,
        numerator=numerator,
        denominator=denominator,
        value=value,
        unit=unit,
        averaging=averaging,
        missing_treatment=missing_treatment,
        unresolved_treatment=unresolved_treatment,
        notes=notes,
    )
