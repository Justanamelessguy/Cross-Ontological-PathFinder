"""Dataset inventory and schema reporting (generated from the full corpus)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .loader import RawRecord


def describe_record(raw: RawRecord) -> dict[str, Any]:
    payload = raw.payload
    return {
        "record_id": raw.record_id,
        "path": str(raw.path.name),
        "role": raw.source_system,
        "adapter": raw.adapter,
        "schema_variant": raw.schema_variant,
        "name": raw.name,
        "top_level_fields": sorted(raw.data),
        "stat_block_fields": sorted(
            (raw.data.get("stat_block") or {})
            if isinstance(raw.data.get("stat_block"), dict)
            else {}
        ),
    }


def summarise_role(records: list[RawRecord], role: str) -> dict[str, Any]:
    names = Counter(record.name for record in records)
    variants = Counter(record.schema_variant for record in records)  # type: ignore[arg-type]
    adapters = Counter(record.adapter for record in records)  # type: ignore[arg-type]
    field_sets: Counter[tuple[str, ...]] = Counter()
    stat_fields: Counter[str] = Counter()
    missing_or_empty = 0
    conflicts = 0
    for record in records:
        field_sets[tuple(sorted(record.data))] += 1
        block = record.data.get("stat_block")
        if not block:
            missing_or_empty += 1
        elif isinstance(block, dict):
            for key in block:
                stat_fields[str(key)] += 1
            values = [value for value in block.values() if isinstance(value, list)]
            if any(len(value) > 1 for value in values):
                conflicts += 1
        identity = record.identity
        candidate_names = {
            str(value)
            for key, value in identity.items()
            if key.endswith("_name") and value not in (None, "")
        }
        if len(candidate_names) > 1:
            conflicts += 1
    return {
        "role": role,
        "records": len(records),
        "unique_names": len(names),
        "duplicated_names": {name: count for name, count in names.items() if count > 1},
        "unique_record_ids": len({record.record_id for record in records}),
        "schema_variants": dict(variants),
        "adapters": dict(adapters),
        "top_level_field_signatures": [
            {"count": count, "fields": list(fields)}
            for fields, count in sorted(
                field_sets.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        "stat_block_field_coverage": dict(stat_fields.most_common()),
        "empty_or_missing_stat_blocks": missing_or_empty,
        "records_with_conflicting_or_multicolumn_data": conflicts,
    }


def build_inventory(
    load_results: dict[str, Any], mapping_source: str | None = None
) -> dict[str, Any]:
    roles = {
        role: summarise_role(result.records, role)
        for role, result in sorted(load_results.items())
    }
    inventory: dict[str, Any] = {
        "inventory_version": "1.0.0",
        "roles": roles,
        "total_records": sum(item["records"] for item in roles.values()),
        "generated_outputs_present": bool(
            load_results.get("generated") and load_results["generated"].records
        ),
        "mapping_source": mapping_source,
        "load_errors": {
            role: [issue.__dict__ for issue in result.issues]
            for role, result in sorted(load_results.items())
        },
    }
    return inventory


def build_schema_report(load_results: dict[str, Any]) -> dict[str, Any]:
    report: dict[str, Any] = {"schema_report_version": "1.0.0", "roles": {}}
    for role, result in sorted(load_results.items()):
        records = result.records
        structured: set[str] = set()
        freeform: set[str] = set()
        for record in records:
            payload = record.payload
            for key in payload.get("typed", {}):
                structured.add(key)
            for key in payload.get("text_blocks", {}):
                freeform.add(key)
            for key in payload.get("list_fields", {}):
                freeform.add(key)
        report["roles"][role] = {
            "adapter": sorted({record.adapter for record in records}),
            "schema_variants": sorted({record.schema_variant for record in records}),
            "structured_fields": sorted(structured),
            "free_form_or_semi_structured_fields": sorted(freeform),
            "notes": [
                "PF2e nested stat_block is a flat label->text map; labels include both "
                "statistic sections and ability names.",
                "D&D stat_block values are lists of free-form strings; multi-column "
                "records carry one string per variant column.",
                "Free-form text is never treated as reliably parsed JSON.",
            ],
        }
    return report
