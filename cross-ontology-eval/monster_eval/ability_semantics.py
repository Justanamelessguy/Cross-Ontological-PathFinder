"""Deterministic semantic component extraction for ability evaluation.

This is a scoped, transparent extractor. It never invents missing structure;
unsupported/unparseable dimensions are returned as unresolved.
"""

from __future__ import annotations

import re
from typing import Any

from .util import canonical_term

SAVE_RE = re.compile(r"\bDC\s*(?P<dc>\d+)\s*(?P<save>Fortitude|Reflex|Will)\b", re.I)
ACTION_RE = re.compile(r"\b(one-action|two-actions|three-actions|free-action|reaction)\b", re.I)
FREQ_RE = re.compile(r"\bFrequency\b\s*([^.;\n]+)", re.I)
TRIGGER_RE = re.compile(r"\bTrigger\b\s*([^.;\n]+)", re.I)
REQ_RE = re.compile(r"\bRequirements?\b\s*([^.;\n]+)", re.I)
RANGE_RE = re.compile(r"\bRange\b\s*([^.;\n]+)", re.I)
AREA_RE = re.compile(r"\bArea\b\s*([^.;\n]+)", re.I)
DURATION_RE = re.compile(r"\bDuration\b\s*([^.;\n]+)", re.I)
TARGET_RE = re.compile(r"\bTargets?\b\s*([^.;\n]+)", re.I)
DAMAGE_RE = re.compile(r"\b(\d+d\d+(?:\s*[+\-]\s*\d+)?)\b(?:\s+([a-z]+))?")


def extract_components(text: str | None, *, structured: dict[str, Any] | None = None) -> dict[str, Any]:
    text = text or ""
    structured = structured or {}
    comps: dict[str, Any] = {}
    unresolved: list[str] = []

    def set_comp(name: str, value: Any, *, source: str = "text"):
        if value is None or (isinstance(value, str) and not value.strip()):
            unresolved.append(name)
            return
        comps[name] = {"value": value, "source": source}

    # structured overrides/additions
    for k in ["trigger","requirements","target","range","area","duration","frequency","action_cost","save","damage","conditions","effects","immunities","exceptions","restrictions","interactions","success","failure","critical_success","critical_failure"]:
        if k in structured and structured[k] not in (None, "", [], {}):
            set_comp(k, structured[k], source="structured")

    if "action_cost" not in comps:
        m = ACTION_RE.search(text)
        if m: set_comp("action_cost", m.group(1).lower())
    for name, rx in [("trigger",TRIGGER_RE),("requirements",REQ_RE),("target",TARGET_RE),("range",RANGE_RE),("area",AREA_RE),("duration",DURATION_RE),("frequency",FREQ_RE)]:
        if name not in comps:
            m = rx.search(text)
            if m: set_comp(name, m.group(1).strip())
    if "save" not in comps:
        m = SAVE_RE.search(text)
        if m: set_comp("save", {"dc": int(m.group("dc")), "kind": m.group(1).capitalize()})
    if "damage" not in comps:
        dm = DAMAGE_RE.search(text)
        if dm:
            set_comp("damage", {"formula": dm.group(1).replace(" ", ""), "type": (dm.group(2) or None)})
    # coarse booleans / keywords
    for key, pattern in [("conditions", r"\b(clumsy|frightened|sickened|stunned|paralyzed|restrained|grabbed|off-guard|prone|blinded|enfeebled|drained|slowed|stupefied)\b"),
                         ("immunities", r"\bimmune\b"), ("exceptions", r"\bexcept\b"), ("restrictions", r"\b(can't|cannot|must|only)\b")]:
        if key not in comps:
            m = re.search(pattern, text, re.I)
            if m:
                set_comp(key, m.group(0).lower() if key != "restrictions" else m.group(0))
    # outcome lines
    for key, label in [("critical_success","Critical Success"),("success","Success"),("failure","Failure"),("critical_failure","Critical Failure")]:
        if key not in comps:
            m = re.search(rf"\b{label}\b\s*([^.;\n]+)", text, re.I)
            if m: set_comp(key, m.group(1).strip())

    # anything not found remains unresolved (reported, not invented)
    all_keys = ["trigger","requirements","target","range","area","save","success","failure","critical_success","critical_failure","conditions","duration","frequency","damage","effects","immunities","exceptions","restrictions","interactions","action_cost"]
    for k in all_keys:
        if k not in comps and k not in unresolved:
            unresolved.append(k)
    return {"components": comps, "unresolved": sorted(set(unresolved))}


def _is_ambiguous(value: Any) -> bool:
    if isinstance(value, dict):
        return bool(value.get("ambiguous")) or value.get("value") in (None, "", "ambiguous")
    return value in (None, "", "ambiguous")


def compare_components(source: dict[str, Any], target: dict[str, Any], *, reference: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compare extracted components.

    Without reference: deterministic diagnostic comparison. Components missing on
    either side are unresolved (not counted as LLM failure). Mismatches are
    reported as changed. target_only is reported but should be treated as
    review-needed unless confirmed by reference.
    With reference: reference.component_correspondences drive status.
    """
    s = source.get("components", {})
    t = target.get("components", {})
    keys = sorted(set(s) | set(t))
    compared = []
    preserved = 0
    missing = 0
    added = 0
    unresolved = 0
    ref_by_comp = {}
    if reference:
        for item in (reference.get("component_correspondences") or []):
            ref_by_comp[item.get("component")] = item

    for k in keys:
        sv = s.get(k)
        tv = t.get(k)
        ref = ref_by_comp.get(k)
        if ref:
            rel = ref.get("relation")
            ambiguous = bool(ref.get("ambiguous"))
            if ambiguous or rel in ("ambiguous", "unresolved", None):
                unresolved += 1
                compared.append({"component": k, "status": "unresolved", "reference_relation": rel, "source": sv, "target": tv})
                continue
            if rel == "preserved":
                # only count as preserved when target evidence exists
                if tv is None:
                    missing += 1
                    compared.append({"component": k, "status": "missing_in_target", "reference_relation": rel, "source": sv, "target": tv})
                else:
                    preserved += 1
                    compared.append({"component": k, "status": "preserved", "reference_relation": rel, "source": sv, "target": tv})
            elif rel in ("changed", "omitted"):
                missing += 1
                compared.append({"component": k, "status": "missing_or_changed", "reference_relation": rel, "source": sv, "target": tv})
            elif rel == "added":
                added += 1
                compared.append({"component": k, "status": "target_only", "reference_relation": rel, "source": sv, "target": tv})
            else:
                unresolved += 1
                compared.append({"component": k, "status": "unresolved", "reference_relation": rel, "source": sv, "target": tv})
            continue

        # No reference: be conservative.
        if sv is None and tv is None:
            unresolved += 1
            compared.append({"component": k, "status": "unresolved"})
        elif sv is None:
            added += 1
            compared.append({"component": k, "status": "target_only_unconfirmed", "target": tv, "review_needed": True})
        elif tv is None:
            # source seen but target not extractable -> unresolved, not automatic failure
            unresolved += 1
            compared.append({"component": k, "status": "unresolved_target_not_extractable", "source": sv, "review_needed": True})
        else:
            if _is_ambiguous(sv.get("value")) or _is_ambiguous(tv.get("value")):
                unresolved += 1
                compared.append({"component": k, "status": "ambiguous", "source": sv, "target": tv})
                continue
            def norm(v):
                if isinstance(v, dict):
                    return {kk: norm(vv) for kk, vv in v.items()}
                if isinstance(v, list):
                    return [norm(x) for x in v]
                if isinstance(v, str):
                    return canonical_term(v)
                return v
            if norm(sv["value"]) == norm(tv["value"]):
                preserved += 1
                compared.append({"component": k, "status": "preserved", "source": sv, "target": tv})
            else:
                missing += 1
                compared.append({"component": k, "status": "changed", "source": sv, "target": tv})
    denominator = preserved + missing
    precision_den = preserved + added
    return {
        "items": compared,
        "preserved": preserved,
        "missing_or_changed": missing,
        "target_only": added,
        "unresolved": unresolved,
        "recall_denominator": denominator,
        "precision_denominator": precision_den,
        "mode": "reference" if reference else "diagnostic",
    }
