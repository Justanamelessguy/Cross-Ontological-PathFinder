"""Dataset loading, schema adapters, and error capture.

Raw files are read only.  Every adapter records the exact source file and
schema variant it used so provenance survives the whole pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .util import classify_exception, load_json, normalize_ws, rel_path, to_int


@dataclass(slots=True)
class LoadIssue:
    path: str
    code: str
    message: str


@dataclass(slots=True)
class RawRecord:
    path: Path
    source_system: str
    adapter: str
    schema_variant: str
    record_id: str
    name: str
    payload: dict[str, Any]
    data: dict[str, Any]
    identity: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LoadResult:
    records: list[RawRecord] = field(default_factory=list)
    issues: list[LoadIssue] = field(default_factory=list)

    @property
    def invalid(self) -> int:
        return len(self.issues)


PF2E_TYPED_FIELDS = (
    "ac",
    "fortitude_save",
    "reflex_save",
    "will_save",
    "perception",
    "strength",
    "dexterity",
    "constitution",
    "intelligence",
    "wisdom",
    "charisma",
    "hp",
    "hp_raw",
    "level",
    "name",
    "id",
    "rarity",
    "size",
    "trait",
    "category",
    "alignment",
    "url",
    "primary_source",
    "npc",
)


def _record_id_from_pf2e(data: dict[str, Any], path: Path) -> str:
    stat_block = data.get("stat_block") or {}
    metadata = data.get("metadata") or {}
    search = stat_block.get("search_document") or {}
    candidate = metadata.get("aon_id") or search.get("id") or search.get("url")
    if candidate:
        return str(candidate)
    return f"pf2e_file:{path.stem}"


def adapt_pf2e(path: Path, data: dict[str, Any], role: str = "pf2e_reference") -> RawRecord:
    stat_block = data.get("stat_block") or {}
    search = stat_block.get("search_document") or {}
    text_blocks = stat_block.get("stat_block") or {}
    metadata = data.get("metadata") or {}
    record_id = _record_id_from_pf2e(data, path)
    typed = {key: search[key] for key in PF2E_TYPED_FIELDS if key in search}
    identity = {
        "top_name": data.get("name"),
        "search_document_name": search.get("name"),
        "nested_name": stat_block.get("name"),
        "nested_level": stat_block.get("level"),
        "search_document_level": search.get("level"),
        "id": record_id,
        "url": data.get("page_url") or search.get("url"),
        "search_document_url": search.get("url"),
    }
    payload = {
        "record_id": record_id,
        "name": data.get("name"),
        "identity": identity,
        "typed": typed,
        "text_blocks": {
            str(key): normalize_ws(value) if isinstance(value, str) else value
            for key, value in text_blocks.items()
        },
        "markdown": search.get("markdown") or "",
        "description": data.get("description") or "",
        "metadata": metadata,
        "source": data.get("source"),
    }
    return RawRecord(
        path=path,
        source_system=role,
        adapter="pf2e_v1",
        schema_variant="pf2e.search_document+flat_text",
        record_id=record_id,
        name=str(data.get("name") or ""),
        payload=payload,
        data=data,
        identity=identity,
    )


def adapt_generated(path: Path, data: dict[str, Any]) -> RawRecord:
    """Default adapter for conversion-agent JSON.

    Two supported shapes: (a) the same PF2e record shape as the reference
    corpus, from which the evaluator derives IR and graphs; (b) a prebuilt
    canonical IR document, which is still structurally validated and
    converted to the same graph representation.  A later adapter can replace
    this function without touching downstream stages.
    """
    if "ir_schema_version" in data and "creature" in data and "statistics" in data:
        creature = data.get("creature") or {}
        record_id = str(
            creature.get("canonical_id")
            or data.get("record_id")
            or path.stem
        )
        name = (
            creature.get("name", {}).get("value")
            if isinstance(creature.get("name"), dict)
            else creature.get("name")
        )
        identity = {
            "top_name": name,
            "search_document_name": None,
            "nested_name": None,
            "id": record_id,
        }
        payload = {
            "record_id": record_id,
            "name": name,
            "identity": identity,
            "prebuilt_ir": data,
        }
        return RawRecord(
            path=path,
            source_system="generated",
            adapter="generated_ir_v1",
            schema_variant="canonical_ir",
            record_id=record_id,
            name=str(name or ""),
            payload=payload,
            data=data,
            identity=identity,
        )
    record = adapt_pf2e(path, data, role="generated")
    record.adapter = "generated_pf2e_v1"
    return record


def adapt_dnd35(path: Path, data: dict[str, Any], role: str = "dnd35") -> RawRecord:
    stat_block = data.get("stat_block") or {}
    variant = "empty_stat_block"
    if stat_block:
        keys = set(stat_block)
        variant = "type_only" if keys == {"Type"} or "Type" in keys and len(keys) <= 8 else "full_stat_block"
    record_id = f"{role}:{path.stem}"
    identity = {
        "top_name": data.get("name"),
        "search_document_name": None,
        "nested_name": None,
        "id": record_id,
        "url": data.get("page_url"),
    }
    list_fields: dict[str, list[Any]] = {}
    for key, value in stat_block.items():
        list_fields[str(key)] = value if isinstance(value, list) else [value]
    payload = {
        "record_id": record_id,
        "name": data.get("name"),
        "identity": identity,
        "list_fields": list_fields,
        "description": data.get("description") or "",
        "metadata": data.get("metadata") or {},
        "source": data.get("source"),
        "table_columns": len(next(iter(list_fields.values()), [])),
    }
    return RawRecord(
        path=path,
        source_system=role,
        adapter="dnd35_v1",
        schema_variant=variant,
        record_id=record_id,
        name=str(data.get("name") or ""),
        payload=payload,
        data=data,
        identity=identity,
    )


ADAPTERS: dict[str, Callable[[Path, dict[str, Any]], RawRecord]] = {
    "pf2e_reference": adapt_pf2e,
    "generated": adapt_generated,
    "dnd35": adapt_dnd35,
    "dnd35_expanded": adapt_dnd35,
}


def load_role(
    root: Path,
    role: str,
    *,
    adapter: Callable[[Path, dict[str, Any]], RawRecord] | None = None,
) -> LoadResult:
    result = LoadResult()
    if not root.exists():
        result.issues.append(
            LoadIssue(path=rel_path(root), code="loader.missing_root", message="root does not exist")
        )
        return result
    adapter_fn = adapter or ADAPTERS[role]
    for path in sorted(root.glob("*.json")):
        if path.name == "manifest.json":
            continue
        try:
            data = load_json(path)
            if not isinstance(data, dict):
                raise ValueError("record is not a JSON object")
            result.records.append(adapter_fn(path, data))
        except Exception as exc:  # one malformed record must not stop the batch
            result.issues.append(
                LoadIssue(
                    path=rel_path(path),
                    code="loader.parse_error",
                    message=classify_exception(exc),
                )
            )
    return result


def load_dataset(
    config: Any,
    roles: tuple[str, ...] = ("dnd35", "dnd35_expanded", "pf2e_reference"),
    generated_dir: Path | None = None,
) -> dict[str, LoadResult]:
    """Load all requested roles.  D&D records are provenance only, never truth."""
    results: dict[str, LoadResult] = {}
    for role in roles:
        if role == "pf2e_reference":
            root = config.data_path
            results[role] = load_role(root, role, adapter=adapt_pf2e)
        elif role in ("dnd35", "dnd35_expanded"):
            root = config.resolve(str(config.get("paths", {}).get(role, f"monster_data/{role}")))
            results[role] = load_role(
                root, role, adapter=lambda p, d, r=role: adapt_dnd35(p, d, r)
            )
        elif role == "generated":
            if generated_dir is None:
                results[role] = LoadResult()
            else:
                results[role] = load_role(
                    Path(generated_dir), "generated", adapter=adapt_generated
                )
        else:
            raise KeyError(f"unknown dataset role: {role}")
    return results


def parse_level(value: Any) -> int | None:
    return to_int(value)
