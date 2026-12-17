"""Attribute mapping spec loading and deterministic Category 1/2 helpers."""

from __future__ import annotations

import re
from typing import Any

from .config import RunConfig
from .util import canonical_term, load_json, sha256_file


ALIGN_9GRID = {
    "lawful good": "LG", "neutral good": "NG", "chaotic good": "CG",
    "lawful neutral": "LN", "neutral": "N", "chaotic neutral": "CN",
    "lawful evil": "LE", "neutral evil": "NE", "chaotic evil": "CE",
}
SPEED_MODE = {"land": "Speed", "burrow": "burrow", "climb": "climb", "fly": "fly", "swim": "swim"}
SHARED_DAMAGE_TYPES = {"bludgeoning", "piercing", "slashing", "acid", "cold", "electricity", "fire", "sonic"}


def load_mapping_spec(config: RunConfig) -> dict[str, Any]:
    path = config.resolve(str(config.get("attribute_mapping_spec", "config/attribute_mapping_spec_v1.json")))
    doc = load_json(path)
    return {"path": path, "document": doc, "sha256": sha256_file(path)}


def spec_index(spec_doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in spec_doc.get("components", [])}


def normalize_alignment(value: str | None) -> dict[str, Any]:
    raw = (value or "").strip()
    lowered = raw.lower()
    lowered = re.sub(r"^(always|usually|often)\s+", "", lowered).strip()
    code = ALIGN_9GRID.get(lowered)
    if code:
        return {"status": "ok", "value": code, "normalized_source": lowered}
    return {"status": "unresolved", "value": None, "normalized_source": lowered, "reason": "no_direct_nominal_9grid_mapping"}


def normalize_speed_mode(mode: str | None) -> dict[str, Any]:
    key = canonical_term(mode).replace("_", " ")
    # handle "land" / "speed"
    if key in ("land", "speed", ""):
        return {"status": "ok", "value": "Speed", "mode": "land"}
    for src, target in SPEED_MODE.items():
        if key == src:
            return {"status": "ok", "value": "Speed" if target == "Speed" else target, "mode": src}
    return {"status": "unresolved", "value": None, "mode": key, "reason": "nonmatching_movement_mode"}


def is_shared_damage_type(value: str | None) -> bool:
    return canonical_term(value).replace("_", " ") in SHARED_DAMAGE_TYPES


def deterministic_rule(rule_id: str, source: dict[str, Any]) -> dict[str, Any]:
    """Small deterministic rule helpers for Category 2 components.

    These are intentionally explicit and limited; unknown inputs return unresolved.
    """
    if rule_id == "ALIGN_9GRID":
        return normalize_alignment(source.get("value"))
    if rule_id == "SPEED_MODE_NAME":
        return normalize_speed_mode(source.get("mode") or source.get("value"))
    if rule_id == "ABILITY_SCORES_TO_MODS":
        score = source.get("score")
        if isinstance(score, int):
            return {"status": "ok", "value": (score - 10) // 2}
        return {"status": "unresolved", "reason": "missing_integer_score"}
    if rule_id == "CR_TO_LEVEL":
        cr = source.get("cr")
        # Explicit assumption: baseline mapping CR ~= PF2e level for this project subset.
        # Caller must record assumption; unresolved when CR missing/non-numeric.
        if isinstance(cr, (int, float)):
            return {"status": "ok", "value": int(round(float(cr))), "assumption": "cr_approximately_equals_pf2e_level"}
        if isinstance(cr, str):
            m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", cr)
            if m:
                return {"status": "ok", "value": int(round(float(m.group(1)))), "assumption": "cr_approximately_equals_pf2e_level"}
        return {"status": "unresolved", "reason": "missing_or_non_numeric_cr"}
    # Generic numeric passthrough/normalization rules require explicit project rule encoding.
    return {"status": "unresolved", "reason": f"rule_not_implemented:{rule_id}"}
