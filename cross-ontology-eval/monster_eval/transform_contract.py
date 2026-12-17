"""Contracts for the end-to-end D&D 3.5 -> PF2e transformation pipeline.

This module is additive. It reuses existing evaluation enums and ID helpers and
provides a unified per-component transformation record that can be merged into
canonical IR and audited independently.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .contracts import DecisionOutcome, MappingOutcome, PlaceholderState
from .util import canonical_json, sha256_text


class TransformStatus(str, Enum):
    OK = "ok"
    UNRESOLVED = "unresolved"
    UNMAPPABLE = "unmappable"
    VALIDATION_FAILED = "validation_failed"
    ERROR = "error"
    SKIPPED = "skipped"


class PresenceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    UNKNOWN = "unknown"
    UNPARSED = "unparsed"
    INFERRED = "inferred"
    PENDING_BALANCING = "pending_balancing"


class SourceComponent(BaseModel):
    model_config = ConfigDict(extra="allow")

    source_creature_id: str
    source_component_id: str
    source_field_path: str
    source_attribute: str
    source_component_name: str
    source_value: Any = None
    source_text: str | None = None
    source_file: str | None = None


class Classification(BaseModel):
    model_config = ConfigDict(extra="allow")

    mapping_spec_component_id: str | None = None
    mapping_category: int | None = None
    target_attribute: str | None = None
    transform_rule_id: str | None = None
    expects_llm: bool = False
    classification_status: Literal["classified", "unclassified", "ambiguous"] = "classified"
    confidence: str = "spec_exact"  # spec_exact|heuristic|manual|unknown
    notes: list[str] = Field(default_factory=list)


class TargetValue(BaseModel):
    model_config = ConfigDict(extra="allow")

    target_creature_id: str | None = None
    target_component_id: str
    target_field_path: str
    target_node_type: str
    target_attribute: str
    value: Any = None
    value_status: PresenceStatus = PresenceStatus.PRESENT
    placeholders: dict[str, PlaceholderState | str] = Field(default_factory=dict)
    provenance_note: str = ""


class TransformationResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    result_id: str
    transformation_run_id: str
    transformation_case_id: str
    source: SourceComponent
    classification: Classification
    outcome: MappingOutcome | str
    decision: DecisionOutcome | str | None = None
    status: TransformStatus
    transformation_method: Literal["direct_mapping", "rule_based", "llm_transform", "none"]
    rule_id: str | None = None
    model_ref: dict[str, Any] | None = None
    original_source_value: Any = None
    targets: list[TargetValue] = Field(default_factory=list)
    unresolved_reason: str | None = None
    unmappable_reason: str | None = None
    validation: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)
    diagnostics: dict[str, Any] = Field(default_factory=dict)


def deterministic_id(prefix: str, payload: dict[str, Any]) -> str:
    return f"{prefix}:{sha256_text(canonical_json(payload))[:16]}"


def target_component_id(source_component_id: str, target_field_path: str, ordinal: int = 0) -> str:
    return deterministic_id(
        "tgt",
        {
            "source_component_id": source_component_id,
            "target_field_path": target_field_path,
            "ordinal": ordinal,
        },
    )


def result_id(transformation_run_id: str, source_component_id: str, mapping_spec_component_id: str | None) -> str:
    return deterministic_id(
        "tr",
        {
            "transformation_run_id": transformation_run_id,
            "source_component_id": source_component_id,
            "mapping_spec_component_id": mapping_spec_component_id,
        },
    )
