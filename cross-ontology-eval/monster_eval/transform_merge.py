"""Merge transformation results into a canonical PF2e IR record.

The merged IR is the generated artifact fed to the existing graph/validation/
evaluation stages. Provenance and unresolved states are preserved explicitly.
"""

from __future__ import annotations

from typing import Any

from . import ir
from .ids import stable_case_id
from .util import normalize_ws


def _fv(value: Any, status: str = "present", *, source_file: str = "", record_id: str = "", field: str = "", reason: str = "") -> ir.FieldValue:
    st = {
        "present": ir.PresenceStatus.PRESENT,
        "absent": ir.PresenceStatus.ABSENT,
        "unknown": ir.PresenceStatus.UNKNOWN,
        "unparsed": ir.PresenceStatus.UNPARSED,
        "inferred": ir.PresenceStatus.INFERRED,
        "pending_balancing": ir.PresenceStatus.UNKNOWN,  # IR has no pending; represented in sidecar/placeholders
    }[status]
    prov = ir.Provenance.make(file=source_file, record_id=record_id, field=field, source_text=str(value) if value is not None else None, parser="transform_merge", parser_version="1.0.0")
    return ir.FieldValue(value=value, status=st, provenance=prov, reason=reason)


def _slug(s: str) -> str:
    return normalize_ws(s).lower().replace(" ", "_")


def _speed_name(token: str) -> str:
    """PF2e display name for a speed mode token from a deterministic target path."""
    key = normalize_ws(str(token)).lower().strip(".")
    return "Speed" if key in {"land", "speed", ""} else key.capitalize()


def _find_speed(stats: ir.Statistics, name: str) -> ir.NamedValue | None:
    return next((s for s in stats.speeds if s.name.lower() == name.lower()), None)


def _append_trait(
    traits: list[ir.NamedValue], name: str, value: Any, *, file: str, record_id: str,
    field: str, source_text: str,
) -> None:
    """Materialize an already-mapped PF2e size/alignment label as a trait node."""
    if any(t.name.lower() == name.lower() for t in traits):
        return
    traits.append(ir.NamedValue(
        name=name,
        value=_fv(value, "present", source_file=file, record_id=record_id, field=field),
        provenance=ir.Provenance.make(file=file, record_id=record_id, field=field, source_text=source_text),
        parse_status=ir.PresenceStatus.PRESENT,
    ))


def merge_to_ir(
    *,
    source_record: dict[str, Any],
    source_creature_id: str,
    target_creature_id: str | None,
    transformation_run_id: str,
    results: list[dict[str, Any]],
) -> ir.IRRecord:
    name = str(source_record.get("name") or source_creature_id)
    record_id = f"generated:{source_creature_id}:{transformation_run_id}"
    src_file = str(source_record.get("_source_file") or "")
    prov = ir.Provenance.make(file=src_file, record_id=record_id, field="$", parser="transform_pipeline", parser_version="1.0.0", adapter="transform_merge_v1")

    # defaults
    creature = ir.Creature(
        canonical_id=record_id,
        name=_fv(name, source_file=src_file, record_id=record_id, field="creature.name"),
        level=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="creature.level", reason="not_transformed"),
        size=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="creature.size", reason="not_transformed"),
        rarity=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="creature.rarity", reason="not_transformed_no_default_rarity"),
        traits=[],
        source_system="generated_from_dnd35",
        source_url=_fv(None, "absent", source_file=src_file, record_id=record_id, field="creature.source_url"),
        source_file=src_file,
        category=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="creature.category"),
        alignment=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="creature.alignment"),
    )
    stats = ir.Statistics(
        armor_class=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.ac"),
        hit_points=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.hp"),
        fortitude=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.fortitude"),
        reflex=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.reflex"),
        will=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.will"),
        perception=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.perception"),
        strength=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.strength"),
        dexterity=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.dexterity"),
        constitution=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.constitution"),
        intelligence=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.intelligence"),
        wisdom=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.wisdom"),
        charisma=_fv(None, "unknown", source_file=src_file, record_id=record_id, field="statistics.charisma"),
    )

    abilities: list[ir.Ability] = []
    attacks: list[ir.Attack] = []
    effects: list[ir.Effect] = []
    unresolved: list[ir.UnresolvedText] = []

    for r in results:
        status = r.get("status")
        outcome = r.get("outcome")
        cls = r.get("classification") or {}
        source = r.get("source") or {}
        targets = r.get("targets") or []

        # always preserve unresolved/unmappable/failed as explicit unresolved text
        if status in ("unresolved", "unmappable", "validation_failed", "error", "skipped") or not targets:
            reason = r.get("unresolved_reason") or r.get("unmappable_reason") or status or "no_targets"
            unresolved.append(ir.UnresolvedText(
                field=str(source.get("source_field_path") or cls.get("mapping_spec_component_id") or "unknown"),
                text=str(source.get("source_text") or source.get("source_value") or "")[:4000],
                reason=f"{outcome}:{reason}",
                provenance=ir.Provenance.make(file=source.get("source_file") or src_file, record_id=record_id, field=str(source.get("source_field_path") or "$"), source_text=str(source.get("source_value") or "")),
            ))
            continue

        for t in targets:
            path = str(t.get("target_field_path") or "")
            val = t.get("value")
            vstatus = t.get("value_status") or "present"
            tprov_file = source.get("source_file") or src_file

            if path == "creature.name":
                creature.name = _fv(str(val), vstatus, source_file=tprov_file, record_id=record_id, field=path)
            elif path == "creature.size":
                creature.size = _fv(str(val), vstatus, source_file=tprov_file, record_id=record_id, field=path)
                _append_trait(creature.traits, str(val).lower(), str(val), file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or ""))
            elif path == "creature.level":
                creature.level = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path, reason=t.get("provenance_note",""))
            elif path == "creature.alignment":
                creature.alignment = _fv(str(val), vstatus, source_file=tprov_file, record_id=record_id, field=path)
                _append_trait(creature.traits, str(val).lower(), str(val), file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or ""))
            elif path.startswith("creature.traits."):
                trait_name = str(val)
                creature.traits.append(ir.NamedValue(name=trait_name, value=_fv(trait_name, vstatus, source_file=tprov_file, record_id=record_id, field=path), provenance=ir.Provenance.make(file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or "")), parse_status=ir.PresenceStatus.PRESENT))
            elif path.startswith("statistics.speeds.") and path.endswith(".value"):
                mode = path.split(".")[2]
                name = _speed_name(mode)
                field_value = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path)
                prov = ir.Provenance.make(file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or ""))
                existing = _find_speed(stats, name)
                if existing is None:
                    stats.speeds.append(ir.NamedValue(name=name, value=field_value, provenance=prov))
                else:
                    # Cat 1 mode name and Cat 2 value may target the same PF2e
                    # speed; update the single entry instead of duplicating it.
                    existing.value = field_value
                    existing.provenance = prov
            elif path.startswith("statistics.speeds."):
                # mode name only; do not create a second entry when the Cat 2
                # value has already materialized the same PF2e speed.
                mode_name = _speed_name(str(val))
                if _find_speed(stats, mode_name) is None:
                    stats.speeds.append(ir.NamedValue(name=mode_name, value=_fv(None, "unknown", source_file=tprov_file, record_id=record_id, field=path, reason="mode_only_no_value"), provenance=ir.Provenance.make(file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or ""))))
            elif path in ("statistics.str","statistics.dex","statistics.con","statistics.int","statistics.wis","statistics.cha"):
                key = path.split(".")[1]
                setattr(stats, {"str":"strength","dex":"dexterity","con":"constitution","int":"intelligence","wis":"wisdom","cha":"charisma"}[key], _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path))
            elif path == "statistics.fortitude":
                stats.fortitude = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path)
            elif path == "statistics.reflex":
                stats.reflex = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path)
            elif path == "statistics.will":
                stats.will = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path)
            elif path == "statistics.ac":
                stats.armor_class = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path)
            elif path == "statistics.hp":
                stats.hit_points = _fv(val, vstatus, source_file=tprov_file, record_id=record_id, field=path)
            elif path.startswith("statistics.senses."):
                stats.senses.append(ir.NamedValue(name=str(val), value=_fv(str(val), vstatus, source_file=tprov_file, record_id=record_id, field=path), provenance=ir.Provenance.make(file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or ""))))
            elif path.startswith("abilities."):
                payload = val if isinstance(val, dict) else {}
                llm_ab = payload.get("llm_ability") or {}
                ability = ir.Ability(
                    name=str(llm_ab.get("name") or t.get("target_attribute") or "Ability"),
                    category=_fv("special", "inferred", source_file=tprov_file, record_id=record_id, field=path+".category"),
                    action_cost=_fv(llm_ab.get("action_type"), "present" if llm_ab.get("action_type") else "unknown", source_file=tprov_file, record_id=record_id, field=path+".action_cost"),
                    frequency=_fv(llm_ab.get("frequency"), "present" if llm_ab.get("frequency") else "absent", source_file=tprov_file, record_id=record_id, field=path+".frequency"),
                    requirements=_fv(llm_ab.get("requirements"), "present" if llm_ab.get("requirements") else "absent", source_file=tprov_file, record_id=record_id, field=path+".requirements"),
                    triggers=_fv(llm_ab.get("trigger"), "present" if llm_ab.get("trigger") else "absent", source_file=tprov_file, record_id=record_id, field=path+".trigger"),
                    range=_fv((llm_ab.get("mechanics") or {}).get("range"), "present" if (llm_ab.get("mechanics") or {}).get("range") else "absent", source_file=tprov_file, record_id=record_id, field=path+".range"),
                    targets=_fv((llm_ab.get("mechanics") or {}).get("targets"), "present" if (llm_ab.get("mechanics") or {}).get("targets") else "absent", source_file=tprov_file, record_id=record_id, field=path+".targets"),
                    duration=_fv(None, "unknown", source_file=tprov_file, record_id=record_id, field=path+".duration", reason="pending_balancing_or_unspecified"),
                    effects=[ir.Effect(name=str(llm_ab.get("name") or "Effect"), category=_fv("effect", "inferred", source_file=tprov_file, record_id=record_id, field=path+".effect.category"), text=_fv(llm_ab.get("effect"), "present" if llm_ab.get("effect") else "absent", source_file=tprov_file, record_id=record_id, field=path+".effect.text"), parse_status=ir.PresenceStatus.PRESENT, provenance=ir.Provenance.make(file=tprov_file, record_id=record_id, field=path+".effect", source_text=str(source.get("source_text") or "")))] if llm_ab.get("effect") else [],
                    restrictions=[str((llm_ab.get("mechanics") or {}).get("restrictions"))] if (llm_ab.get("mechanics") or {}).get("restrictions") else [],
                    traits=list(llm_ab.get("traits") or []),
                    text=_fv(llm_ab.get("effect") or source.get("source_text") or "", "present", source_file=tprov_file, record_id=record_id, field=path+".text"),
                    provenance=ir.Provenance.make(file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_text") or "")),
                    parse_status=ir.PresenceStatus.PRESENT,
                )
                abilities.append(ability)
            else:
                unresolved.append(ir.UnresolvedText(
                    field=path,
                    text=str(source.get("source_text") or source.get("source_value") or "")[:4000],
                    reason=f"no_ir_materializer_for_target:{path}",
                    provenance=ir.Provenance.make(file=tprov_file, record_id=record_id, field=path, source_text=str(source.get("source_value") or "")),
                ))

    return ir.IRRecord(
        ir_schema_version="1.0.0",
        record_id=record_id,
        source_system="generated_from_dnd35",
        creature=creature,
        statistics=stats,
        abilities=sorted(abilities, key=lambda a: a.name.lower()),
        attacks=attacks,
        effects=effects,
        conditions=[],
        rules=[],
        unresolved_text=unresolved,
        provenance=prov,
        extraction=ir.ExtractionMeta(
            adapters=["transform_merge_v1"],
            parsers=["transform_pipeline"],
            parser_version="1.0.0",
            unresolved_count=len(unresolved),
            unparsed_field_count=sum(1 for u in unresolved if u.reason),
            identity_status="ok",
            identity_notes=[f"source_creature_id={source_creature_id}", f"target_creature_id={target_creature_id}"],
        ),
    )
