"""Stable identifiers for evaluation cases and source components.

IDs are deterministic and derived from supplied record/component identity.
They must never be inferred from names when a real ID is missing.
"""

from __future__ import annotations

from typing import Any

from .util import canonical_json, canonical_term, sha256_text


def stable_case_id(prefix: str, payload: dict[str, Any]) -> str:
    return f"{prefix}:{sha256_text(canonical_json(payload))[:16]}"


def component_id(source_creature_id: str, field_path: str, source_text: Any = None) -> str:
    basis = {
        "source_creature_id": source_creature_id,
        "field_path": field_path,
        "source_text": "" if source_text is None else str(source_text),
    }
    return f"cmp:{sha256_text(canonical_json(basis))[:16]}"


def ability_id(source_creature_id: str, ability_name: str, source_text: Any = None) -> str:
    basis = {
        "source_creature_id": source_creature_id,
        "ability_name": canonical_term(ability_name),
        "source_text": "" if source_text is None else str(source_text),
    }
    return f"abl:{sha256_text(canonical_json(basis))[:16]}"


def require_id(value: Any, *, field: str) -> str:
    if value is None:
        raise ValueError(f"{field} is required")
    text = str(value).strip()
    if not text:
        raise ValueError(f"{field} is required")
    return text

def target_component_id(source_component_id: str, target_field_path: str, ordinal: int = 0) -> str:
    basis = {
        "source_component_id": source_component_id,
        "target_field_path": target_field_path,
        "ordinal": ordinal,
    }
    return f"tgt:{sha256_text(canonical_json(basis))[:16]}"
