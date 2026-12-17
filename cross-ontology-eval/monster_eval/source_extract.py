"""Extract D&D 3.5 statblock components into classifiable source components.

This is deterministic and conservative: it splits only structures that are
explicitly present in the source JSON. Unknown/unparsed fields are emitted as
extraction failures or unclassified components, never silently dropped.
"""

from __future__ import annotations

import re
from typing import Any

from .ids import component_id
from .util import normalize_ws


def _clean(v: Any) -> str:
    if isinstance(v, list):
        parts: list[str] = []
        for item in v:
            text = _clean(item)
            # Repeated identical rows occur in some scrape variants; collapse
            # them so a scalar field is not turned into a false compound value.
            if text and (not parts or text != parts[-1]):
                parts.append(text)
        return "; ".join(parts)
    return normalize_ws(str(v))


def _split_csv_like(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            part = "".join(buf).strip()
            if part:
                parts.append(part)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def extract_components(payload: dict[str, Any], *, source_creature_id: str, source_file: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    components: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    list_fields = payload.get("list_fields") or {}
    description = _clean(payload.get("description") or "")
    name = _clean(payload.get("name") or "")

    def add(field_path: str, source_attribute: str, component_name: str, value: Any, source_text: str | None = None, extra: dict[str, Any] | None = None) -> None:
        raw = value if isinstance(value, (dict, list, int, float, bool)) or value is None else _clean(value)
        comp = {
            "source_creature_id": source_creature_id,
            "source_component_id": component_id(source_creature_id, field_path, raw),
            "source_field_path": field_path,
            "source_attribute": source_attribute,
            "source_component_name": component_name,
            "source_value": raw,
            "source_text": source_text if source_text is not None else (None if isinstance(raw, (dict, list)) else str(raw)),
            "source_file": source_file,
        }
        if extra:
            comp.update(extra)
        components.append(comp)

    add("name", "name", "creature_name", name, name)

    # Size/Type decomposition
    st = _clean((list_fields.get("Size/Type") or [""])[0])
    if st:
        m = re.match(r"^(Fine|Diminutive|Tiny|Small|Medium|Large|Huge|Gargantuan|Colossal)\s+(.*)$", st, re.I)
        if m:
            add("stat_block.Size/Type.size", "Size/Type", "size", m.group(1), st)
            rest = m.group(2).strip()
            if rest:
                # split subtype in parens
                sm = re.match(r"^([^\(]+?)(?:\s*\((.+)\))?$", rest)
                if sm:
                    type_label = sm.group(1).strip()
                    subtypes = [s.strip() for s in (sm.group(2) or "").split(",") if s.strip()]
                    add("stat_block.Size/Type.type", "Size/Type|Type", "shared_type_label", type_label, st)
                    for i, sub in enumerate(subtypes):
                        add(f"stat_block.Size/Type.subtype[{i}]", "Size/Type", "shared_subtype_label", sub, st)
                else:
                    add("stat_block.Size/Type.type", "Size/Type|Type", "shared_type_label", rest, st)
        else:
            add("stat_block.Size/Type", "Size/Type", "size_type_raw", st, st)

    # Some records use a standalone Type field instead of Size/Type. The spec
    # explicitly treats D.stat_block["Type"] as a source of shared type labels.
    type_text = _clean((list_fields.get("Type") or [""])[0])
    if type_text:
        sm = re.match(r"^([^\(]+?)(?:\s*\((.+)\))?$", type_text)
        if sm:
            add("stat_block.Type.type", "Type", "shared_type_label", sm.group(1).strip(), type_text)
            for i, sub in enumerate([s.strip() for s in (sm.group(2) or "").split(",") if s.strip()]):
                add(f"stat_block.Type.subtype[{i}]", "Type", "shared_subtype_label", sub, type_text)
        else:
            add("stat_block.Type", "Type", "type_raw", type_text, type_text)

    # Simple scalar fields
    scalar_map = {
        "Hit Dice": ("Hit Dice", "hd_or_hp"),
        "Initiative": ("Initiative", "initiative_modifier"),
        "Armor Class": ("Armor Class", "armor_class"),
        "Attack": ("Attack", "attack_line"),
        "Full Attack": ("Full Attack", "full_attack_line"),
        "Space/Reach": ("Space/Reach", "space_reach"),
        "Saves": ("Saves", "saves"),
        "Abilities": ("Abilities", "ability_scores"),
        "Skills": ("Skills", "skills"),
        "Feats": ("Feats", "feats"),
        "Challenge Rating": ("Challenge Rating", "cr"),
        "Alignment": ("Alignment", "alignment"),
        "Level Adjustment": ("Level Adjustment", "level_adjustment"),
        "Advancement": ("Advancement", "advancement"),
        "Environment": ("Environment", "environment"),
        "Organization": ("Organization", "organization"),
        "Treasure": ("Treasure", "treasure"),
    }
    for field, (attr, comp_name) in scalar_map.items():
        raw = _clean(list_fields.get(field) or "")
        if raw:
            add(f"stat_block.{field}", attr, comp_name, raw, raw)

    # Base Attack/Grapple is compound: the attack part is Cat 2, standalone
    # grapple mechanics are Cat 3. Keep the original aggregate as a container.
    bab_raw = _clean(list_fields.get("Base Attack/Grapple") or "")
    if bab_raw:
        add("stat_block.Base Attack/Grapple", "Base Attack/Grapple", "bab_grapple_raw", bab_raw, bab_raw)
        pieces = [p.strip() for p in bab_raw.split("/", 1)]
        if len(pieces) == 2 and all(pieces):
            add("stat_block.Base Attack/Grapple.bab", "Base Attack/Grapple", "bab", pieces[0], bab_raw)
            add("stat_block.Base Attack/Grapple.grapple", "Base Attack/Grapple", "grapple", pieces[1], bab_raw)
        else:
            add("stat_block.Base Attack/Grapple", "Base Attack/Grapple", "bab_grapple_unparsed", bab_raw, bab_raw)

    # Speed decomposition
    speed = _clean(list_fields.get("Speed") or "")
    if speed:
        add("stat_block.Speed", "Speed", "speed_raw", speed, speed)
        for i, part in enumerate(_split_csv_like(speed)):
            pm = re.match(r"^(?:(\w+)\s+)?(\d+)\s*ft\.?(?:\s*\(([^)]+)\))?", part.strip(), re.I)
            if pm:
                mode = (pm.group(1) or "land").lower()
                feet = int(pm.group(2))
                add(f"stat_block.Speed.mode[{i}]", "Speed", "movement_mode_name", mode, part)
                add(f"stat_block.Speed.value[{i}]", "Speed", "movement_rate", {"mode": mode, "feet": feet, "raw": part}, part)
            else:
                add(f"stat_block.Speed.part[{i}]", "Speed", "speed_part_unparsed", part, part)

    # Special Attacks / Special Qualities -> ability components (Cat3 candidates)
    for attr in ("Special Attacks", "Special Qualities"):
        raw_list = list_fields.get(attr) or []
        values = raw_list if isinstance(raw_list, list) else [raw_list]
        joined = _clean(values)
        if not joined:
            continue
        add(f"stat_block.{attr}", attr, "special_abilities_raw", joined, joined)
        for i, token in enumerate(_split_csv_like(joined)):
            token = token.strip()
            if not token or token.lower() in {"—", "-", "none", "n/a", "nil"}:
                continue
            if token.lower().startswith("see text"):
                add(f"stat_block.{attr}[{i}]", attr, "special_ability_see_text", token, token)
                continue
            add(f"stat_block.{attr}[{i}]", attr, "special_ability_named", token, token,
                extra={"description": description})

    # Description as context carrier (not a mapped component by itself except provenance)
    if description:
        add("description", "description", "description_text", description[:20000], description[:20000])

    # Explicit disposition for any future/unknown stat-block field: it becomes
    # an unclassified component instead of disappearing silently.
    handled_fields = set(scalar_map) | {
        "Size/Type", "Type", "Speed", "Special Attacks", "Special Qualities",
        "Base Attack/Grapple",
    }
    for field, values in list_fields.items():
        if field in handled_fields:
            continue
        raw = _clean(values)
        if raw:
            add(f"stat_block.{field}", field, "unhandled_source_field", raw, raw)

    # Failures for absent expected structural fields
    if not name:
        failures.append({"source_creature_id": source_creature_id, "field": "name", "reason": "missing_name"})
    if not list_fields:
        failures.append({"source_creature_id": source_creature_id, "field": "stat_block", "reason": "missing_stat_block"})

    return components, failures
