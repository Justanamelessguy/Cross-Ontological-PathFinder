"""Versioned, platform-independent canonical intermediate representation.

Semantic concepts are separated from presentation.  Every value carries an
explicit presence state and provenance; missing / unknown / unparsed / inferred
values are never interchangeable with present values.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .util import canonical_json, sha256_text


class PresenceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    UNKNOWN = "unknown"
    UNPARSED = "unparsed"
    INFERRED = "inferred"


def present(value: Any, provenance: "Provenance | None" = None) -> "FieldValue":
    return FieldValue(value=value, status=PresenceStatus.PRESENT, provenance=provenance)


def absent(provenance: "Provenance | None" = None) -> "FieldValue":
    return FieldValue(value=None, status=PresenceStatus.ABSENT, provenance=provenance)


def unknown(provenance: "Provenance | None" = None, reason: str = "") -> "FieldValue":
    return FieldValue(
        value=None, status=PresenceStatus.UNKNOWN, provenance=provenance, reason=reason
    )


def unparsed(
    source_text: str | None,
    provenance: "Provenance | None" = None,
    reason: str = "",
) -> "FieldValue":
    return FieldValue(
        value=None,
        status=PresenceStatus.UNPARSED,
        provenance=provenance,
        source_text=source_text,
        reason=reason,
    )


def inferred(value: Any, provenance: "Provenance | None" = None) -> "FieldValue":
    return FieldValue(
        value=value, status=PresenceStatus.INFERRED, provenance=provenance
    )


class Provenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str
    record_id: str
    field: str
    source_text: str | None = None
    parser: str | None = None
    parser_version: str | None = None
    adapter: str | None = None

    @classmethod
    def make(
        cls,
        file: str,
        record_id: str,
        field: str,
        source_text: Any = None,
        parser: str | None = None,
        parser_version: str | None = None,
        adapter: str | None = None,
    ) -> "Provenance":
        text = None
        if source_text is not None:
            text = str(source_text)
            if len(text) > 4000:
                text = text[:4000] + "...[truncated]"
        return cls(
            file=file,
            record_id=record_id,
            field=field,
            source_text=text,
            parser=parser,
            parser_version=parser_version,
            adapter=adapter,
        )


class FieldValue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: Any = None
    status: PresenceStatus
    provenance: Provenance | None = None
    reason: str = ""
    source_text: str | None = None


class NamedValue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    value: FieldValue
    traits: list[str] = Field(default_factory=list)
    provenance: Provenance | None = None
    parse_status: PresenceStatus = PresenceStatus.PRESENT


class Creature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_id: str
    name: FieldValue
    aliases: list[str] = Field(default_factory=list)
    level: FieldValue
    size: FieldValue
    rarity: FieldValue
    traits: list[NamedValue] = Field(default_factory=list)
    source_system: str
    source_url: FieldValue
    source_file: str
    category: FieldValue | None = None
    alignment: FieldValue | None = None


class Statistics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    armor_class: FieldValue
    hit_points: FieldValue
    fortitude: FieldValue
    reflex: FieldValue
    will: FieldValue
    perception: FieldValue
    strength: FieldValue
    dexterity: FieldValue
    constitution: FieldValue
    intelligence: FieldValue
    wisdom: FieldValue
    charisma: FieldValue
    skills: list[NamedValue] = Field(default_factory=list)
    speeds: list[NamedValue] = Field(default_factory=list)
    senses: list[NamedValue] = Field(default_factory=list)
    languages: list[NamedValue] = Field(default_factory=list)
    immunities: list[NamedValue] = Field(default_factory=list)
    resistances: list[NamedValue] = Field(default_factory=list)
    weaknesses: list[NamedValue] = Field(default_factory=list)
    items: list[NamedValue] = Field(default_factory=list)


class Damage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    formula: FieldValue
    damage_type: FieldValue
    source_text: str
    provenance: Provenance | None = None


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    value: FieldValue
    duration: FieldValue
    source_text: str
    provenance: Provenance | None = None


class Effect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    category: FieldValue
    conditions: list[Condition] = Field(default_factory=list)
    damage: list[Damage] = Field(default_factory=list)
    healing: FieldValue | None = None
    forced_movement: FieldValue | None = None
    duration: FieldValue | None = None
    stacking_rule: FieldValue | None = None
    termination: FieldValue | None = None
    restrictions: list[str] = Field(default_factory=list)
    traits: list[str] = Field(default_factory=list)
    text: FieldValue | None = None
    provenance: Provenance | None = None
    parse_status: PresenceStatus = PresenceStatus.PRESENT


class Ability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    category: FieldValue
    action_cost: FieldValue
    frequency: FieldValue
    requirements: FieldValue
    triggers: FieldValue
    range: FieldValue
    targets: FieldValue
    duration: FieldValue
    effects: list[Effect] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    traits: list[str] = Field(default_factory=list)
    text: FieldValue
    dependencies: list[str] = Field(default_factory=list)
    provenance: Provenance | None = None
    parse_status: PresenceStatus = PresenceStatus.PRESENT


class Attack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    attack_type: FieldValue
    attack_bonus: FieldValue
    damage: list[Damage] = Field(default_factory=list)
    reach_or_range: FieldValue
    effects: list[Effect] = Field(default_factory=list)
    traits: list[str] = Field(default_factory=list)
    action_cost: FieldValue
    text: FieldValue
    provenance: Provenance | None = None
    parse_status: PresenceStatus = PresenceStatus.PRESENT


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    description: FieldValue
    source_ability: str | None = None
    target_ability: str | None = None
    provenance: Provenance | None = None


class UnresolvedText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    text: str
    reason: str
    provenance: Provenance | None = None


class ExtractionMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adapters: list[str] = Field(default_factory=list)
    parsers: list[str] = Field(default_factory=list)
    parser_version: str = "unknown"
    unresolved_count: int = 0
    unparsed_field_count: int = 0
    identity_status: str = "ok"
    identity_notes: list[str] = Field(default_factory=list)


class IRRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ir_schema_version: str
    record_id: str
    source_system: str
    creature: Creature
    statistics: Statistics
    abilities: list[Ability] = Field(default_factory=list)
    attacks: list[Attack] = Field(default_factory=list)
    effects: list[Effect] = Field(default_factory=list)
    conditions: list[Condition] = Field(default_factory=list)
    rules: list[Rule] = Field(default_factory=list)
    unresolved_text: list[UnresolvedText] = Field(default_factory=list)
    provenance: Provenance
    extraction: ExtractionMeta

    def canonical_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    def content_hash(self) -> str:
        return sha256_text(canonical_json(self.canonical_dict()))


def count_unparsed(value: Any) -> int:
    """Count fields explicitly marked unknown/unparsed in an IR record."""
    if isinstance(value, FieldValue):
        return 1 if value.status in (PresenceStatus.UNKNOWN, PresenceStatus.UNPARSED) else 0
    if isinstance(value, BaseModel):
        return sum(count_unparsed(getattr(value, name)) for name in type(value).model_fields)
    if isinstance(value, (list, tuple)):
        return sum(count_unparsed(item) for item in value)
    if isinstance(value, dict):
        return sum(count_unparsed(item) for item in value.values())
    return 0
