"""Tolerant input contract for LLM ability transformation evaluation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .contracts import DecisionOutcome, PlaceholderState


class SourceAbility(BaseModel):
    model_config = ConfigDict(extra="allow")

    source_ability_id: str | None = None
    name: str | None = None
    original_text: str = ""
    extracted_context: dict[str, Any] = Field(default_factory=dict)


class LLMOutput(BaseModel):
    model_config = ConfigDict(extra="allow")

    decision: DecisionOutcome | str | None = None
    mapped: bool | None = None
    unmappable: bool | None = None
    target_name: str | None = None
    target_text: str | None = None
    structured: dict[str, Any] = Field(default_factory=dict)
    placeholders: dict[str, PlaceholderState | str] = Field(default_factory=dict)
    rationale: str | None = None


class AbilityEvalCase(BaseModel):
    model_config = ConfigDict(extra="allow")

    case_id: str | None = None
    source_creature_id: str
    target_pf2e_reference_id: str | None = None
    source_ability: SourceAbility
    llm_output: LLMOutput = Field(default_factory=LLMOutput)
    metadata: dict[str, Any] = Field(default_factory=dict)
    transformation_run_id: str | None = None
    # Optional reviewed reference for semantic equivalence / decision
    reviewed_reference: dict[str, Any] | None = None
