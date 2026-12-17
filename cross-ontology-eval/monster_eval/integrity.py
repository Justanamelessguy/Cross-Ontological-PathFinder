"""Creature-identity integrity checks and quarantine decisions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .loader import RawRecord
from .util import canonical_term, rel_path


@dataclass(slots=True)
class IntegrityIssue:
    record_id: str
    role: str
    path: str
    code: str
    severity: str
    message: str
    values: dict[str, Any]


def _as_dict(issue: IntegrityIssue) -> dict[str, Any]:
    return {
        "record_id": issue.record_id,
        "role": issue.role,
        "path": issue.path,
        "code": issue.code,
        "severity": issue.severity,
        "message": issue.message,
        "values": issue.values,
    }


def check_record(raw: RawRecord) -> list[IntegrityIssue]:
    issues: list[IntegrityIssue] = []
    identity = raw.identity
    names = {
        "top_level": identity.get("top_name"),
        "search_document": identity.get("search_document_name"),
        "nested_statblock": identity.get("nested_name"),
    }
    present_names = {
        key: value for key, value in names.items() if value not in (None, "")
    }
    if len({canonical_term(value) for value in present_names.values()}) > 1:
        issues.append(
            IntegrityIssue(
                record_id=raw.record_id,
                role=raw.source_system,
                path=rel_path(raw.path),
                code="identity.name_disagreement",
                severity="error",
                message="Creature name disagrees between identity fields; record is quarantined.",
                values=present_names,
            )
        )
    levels = {
        "search_document": identity.get("search_document_level"),
        "nested_statblock": identity.get("nested_level"),
    }
    present_levels = {
        key: value for key, value in levels.items() if value not in (None, "")
    }
    if len({str(value) for value in present_levels.values()}) > 1:
        issues.append(
            IntegrityIssue(
                record_id=raw.record_id,
                role=raw.source_system,
                path=rel_path(raw.path),
                code="identity.level_disagreement",
                severity="error",
                message="Creature level disagrees between identity fields; record is quarantined.",
                values=present_levels,
            )
        )
    if raw.source_system in ("dnd35", "dnd35_expanded"):
        if raw.schema_variant == "empty_stat_block":
            issues.append(
                IntegrityIssue(
                    record_id=raw.record_id,
                    role=raw.source_system,
                    path=rel_path(raw.path),
                    code="source.empty_stat_block",
                    severity="warning",
                    message="D&D record has no structured stat block (group/template record).",
                    values={"description_length": len(str(raw.payload.get("description", "")))},
                )
            )
        if raw.schema_variant == "type_only":
            issues.append(
                IntegrityIssue(
                    record_id=raw.record_id,
                    role=raw.source_system,
                    path=rel_path(raw.path),
                    code="schema.type_only_variant",
                    severity="warning",
                    message="D&D record uses the alternate Type-only stat block schema.",
                    values={"fields": list(raw.payload.get("list_fields", {}))},
                )
            )
        if int(raw.payload.get("table_columns", 0) or 0) > 1:
            issues.append(
                IntegrityIssue(
                    record_id=raw.record_id,
                    role=raw.source_system,
                    path=rel_path(raw.path),
                    code="source.multi_column",
                    severity="warning",
                    message="D&D record contains multiple stat block columns; variant 0 is primary.",
                    values={"columns": raw.payload.get("table_columns")},
                )
            )
    return issues


def check_dataset(load_results: dict[str, Any]) -> dict[str, Any]:
    issues: list[IntegrityIssue] = []
    for role, result in sorted(load_results.items()):
        for record in result.records:
            issues.extend(check_record(record))
    quarantined: dict[str, list[str]] = {}
    for issue in issues:
        if issue.severity == "error":
            quarantined.setdefault(issue.role, []).append(issue.record_id)
    for role in quarantined:
        quarantined[role] = sorted(set(quarantined[role]))
    return {
        "integrity_version": "1.0.0",
        "issues": [_as_dict(issue) for issue in issues],
        "quarantined_by_role": quarantined,
        "quarantined_reference_ids": sorted(set(quarantined.get("pf2e_reference", []))),
        "error_count": sum(1 for issue in issues if issue.severity == "error"),
        "warning_count": sum(1 for issue in issues if issue.severity == "warning"),
    }
