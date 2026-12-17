"""Typed directed multigraph construction from canonical IR (stage 5)."""

from __future__ import annotations

from collections import Counter
from typing import Any

import networkx as nx

from . import ir
from .util import canonical_json, canonical_term, sha256_text, stable_id

GRAPH_SCHEMA_VERSION = "1.0.0"


def fv_value(field: ir.FieldValue | None) -> Any:
    if field is None:
        return None
    if field.status in (ir.PresenceStatus.PRESENT, ir.PresenceStatus.INFERRED):
        return field.value
    return None


def fv_status(field: ir.FieldValue | None) -> str:
    return field.status.value if field else ir.PresenceStatus.ABSENT.value


class _Builder:
    def __init__(self, record: ir.IRRecord) -> None:
        self.record = record
        self.graph = nx.MultiDiGraph()
        self.counters: Counter[tuple[str, str]] = Counter()
        self.creature_name = canonical_term(fv_value(record.creature.name) or record.creature.name.value)
        self.ability_ids: dict[str, str] = {}

    def node(
        self,
        node_type: str,
        canonical_name: str,
        *,
        original_name: str = "",
        owner: str | None = None,
        attributes: dict[str, Any] | None = None,
        parse_status: str = "present",
        provenance: ir.Provenance | None = None,
    ) -> str:
        key = canonical_term(canonical_name) or node_type.lower()
        ordinal = self.counters[(node_type, key)]
        self.counters[(node_type, key)] += 1
        node_id = stable_id(self.record.record_id, node_type, key, ordinal)
        attrs = dict(attributes or {})
        attrs.update(
            {
                "node_type": node_type,
                "canonical_name": key,
                "original_name": original_name or canonical_name,
                "owner": owner,
                "parse_status": parse_status,
                "record_id": self.record.record_id,
                "record_name": str(fv_value(self.record.creature.name) or ""),
            }
        )
        if provenance is not None:
            attrs["provenance"] = provenance.model_dump(mode="json")
        self.graph.add_node(node_id, **attrs)
        return node_id

    def edge(
        self,
        source: str,
        rel: str,
        target: str,
        attributes: dict[str, Any] | None = None,
        provenance: ir.Provenance | None = None,
    ) -> None:
        payload: dict[str, Any] = {"rel": rel, "attributes": dict(attributes or {})}
        if provenance is not None:
            payload["provenance"] = provenance.model_dump(mode="json")
        self.graph.add_edge(source, target, key=rel, **payload)

    def add_statistic(
        self,
        creature_id: str,
        name: str,
        field: ir.FieldValue | None,
        statistic_type: str,
        unit: str | None = None,
    ) -> str | None:
        value = fv_value(field)
        if field is None or field.status == ir.PresenceStatus.ABSENT:
            return None
        node_id = self.node(
            "Statistic",
            name,
            original_name=name,
            owner=self.creature_name,
            attributes={
                "statistic_type": statistic_type,
                "value": value,
                "unit": unit,
                "value_status": fv_status(field),
            },
            parse_status=fv_status(field),
            provenance=field.provenance,
        )
        self.edge(creature_id, "HAS_STATISTIC", node_id, {"name": canonical_term(name)})
        return node_id

    def add_named_stats(
        self, creature_id: str, items: list[ir.NamedValue], statistic_type: str
    ) -> None:
        for item in items:
            self.add_statistic(
                creature_id,
                item.name,
                item.value,
                statistic_type,
                unit=None,
            )

    def add_traits(self, source_id: str, owner: str, traits: list[ir.NamedValue]) -> None:
        for trait in sorted(traits, key=lambda item: canonical_term(item.name)):
            node_id = self.node(
                "Trait",
                trait.name,
                original_name=trait.name,
                owner=owner,
                attributes={"value": fv_value(trait.value), "parse_status": fv_status(trait.value)},
                parse_status=fv_status(trait.value),
                provenance=trait.provenance,
            )
            self.edge(source_id, "HAS_TRAIT", node_id)

    def add_damage(self, source_id: str, rel: str, damage: ir.Damage, owner: str) -> None:
        node_id = self.node(
            "Damage",
            damage.name,
            original_name=damage.name,
            owner=owner,
            attributes={
                "damage_formula": fv_value(damage.formula),
                "formula_status": fv_status(damage.formula),
                "source_text": damage.source_text,
            },
            parse_status=fv_status(damage.damage_type),
            provenance=damage.provenance,
        )
        self.edge(source_id, rel, node_id)
        damage_type = fv_value(damage.damage_type)
        if damage_type:
            type_node = self.node(
                "Trait",
                str(damage_type),
                original_name=str(damage_type),
                owner=owner,
                attributes={"value": None, "damage_type": True},
                parse_status=fv_status(damage.damage_type),
                provenance=damage.provenance,
            )
            self.edge(node_id, "HAS_DAMAGE_TYPE", type_node)

    def add_conditions(
        self, source_id: str, conditions: list[ir.Condition], owner: str
    ) -> None:
        for condition in sorted(conditions, key=lambda item: canonical_term(item.name)):
            node_id = self.node(
                "Condition",
                condition.name,
                original_name=condition.name,
                owner=owner,
                attributes={
                    "condition_value": fv_value(condition.value),
                    "duration": fv_value(condition.duration),
                    "source_text": condition.source_text,
                },
                parse_status=fv_status(condition.value),
                provenance=condition.provenance,
            )
            self.edge(source_id, "APPLIES_CONDITION", node_id)

    def add_simple(
        self,
        node_type: str,
        label: str,
        value: Any,
        source_id: str,
        owner: str,
        rel: str | None = None,
        field: ir.FieldValue | None = None,
    ) -> str:
        node_id = self.node(
            node_type,
            label,
            original_name=label,
            owner=owner,
            attributes={"value": value, "unit": None},
            parse_status=fv_status(field) if field else "present",
            provenance=field.provenance if field else None,
        )
        self.edge(source_id, rel or f"HAS_{node_type.upper()}", node_id, {"value": value})
        return node_id

    def add_effects(
        self, source_id: str, effects: list[ir.Effect], owner: str, rel: str = "HAS_EFFECT"
    ) -> None:
        for effect in sorted(effects, key=lambda item: canonical_term(item.name)):
            effect_name = canonical_term(effect.name)
            effect_id = self.node(
                "Effect",
                effect.name,
                original_name=effect.name,
                owner=owner,
                attributes={
                    "category": fv_value(effect.category),
                    "text": fv_value(effect.text) if effect.text else None,
                    "traits": sorted(effect.traits),
                },
                parse_status=effect.parse_status.value,
                provenance=effect.provenance,
            )
            self.edge(source_id, rel, effect_id)
            self.add_conditions(effect_id, effect.conditions, effect_name)
            for damage in sorted(effect.damage, key=lambda item: item.name):
                self.add_damage(effect_id, "DEALS_DAMAGE", damage, effect_name)
            if effect.duration and fv_value(effect.duration):
                self.add_simple(
                    "Duration", "duration", fv_value(effect.duration), effect_id, effect_name,
                    field=effect.duration,
                )
            if effect.stacking_rule and fv_value(effect.stacking_rule):
                self.add_simple(
                    "StackingRule", "stacking_rule", fv_value(effect.stacking_rule),
                    effect_id, effect_name, rel="HAS_STACKING_RULE", field=effect.stacking_rule,
                )

    def _last_node_of_type(self, node_type: str) -> str:
        matches = [
            node for node, attrs in self.graph.nodes(data=True)
            if attrs.get("node_type") == node_type
        ]
        return matches[-1]

    def add_unresolved(self, unresolved: list[ir.UnresolvedText], owner: str) -> None:
        for item in sorted(unresolved, key=lambda entry: (canonical_term(entry.field), entry.text[:80])):
            node_id = self.node(
                "Unresolved",
                item.field,
                original_name=item.field,
                owner=owner,
                attributes={
                    "text_hash": sha256_text(item.text),
                    "reason": item.reason,
                    "has_original_text": True,
                },
                parse_status="unparsed",
                provenance=item.provenance,
            )
            self.edge(self.creature_id, "HAS_UNRESOLVED_TEXT", node_id)

    def build(self) -> nx.MultiDiGraph:
        creature = self.record.creature
        creature_id = self.node(
            "Creature",
            str(fv_value(creature.name) or creature.name.value),
            original_name=str(fv_value(creature.name) or creature.name.value),
            owner=None,
            attributes={
                "level": fv_value(creature.level),
                "size": fv_value(creature.size),
                "rarity": fv_value(creature.rarity),
                "aliases": sorted(creature.aliases),
                "identity_status": self.record.extraction.identity_status,
                "source_system": creature.source_system,
            },
            parse_status=fv_status(creature.level),
            provenance=creature.name.provenance,
        )
        self.creature_id = creature_id
        stats = self.record.statistics
        for name, field, kind in (
            ("ac", stats.armor_class, "ac"),
            ("hp", stats.hit_points, "hp"),
            ("Fortitude", stats.fortitude, "save"),
            ("Reflex", stats.reflex, "save"),
            ("Will", stats.will, "save"),
            ("Perception", stats.perception, "perception"),
            ("strength", stats.strength, "ability_modifier"),
            ("dexterity", stats.dexterity, "ability_modifier"),
            ("constitution", stats.constitution, "ability_modifier"),
            ("intelligence", stats.intelligence, "ability_modifier"),
            ("wisdom", stats.wisdom, "ability_modifier"),
            ("charisma", stats.charisma, "ability_modifier"),
        ):
            self.add_statistic(creature_id, name, field, kind)
        self.add_named_stats(creature_id, stats.skills, "skill")
        self.add_named_stats(creature_id, stats.senses, "sense")
        self.add_named_stats(creature_id, stats.languages, "language")
        self.add_named_stats(creature_id, stats.speeds, "speed")
        self.add_named_stats(creature_id, stats.items, "item")
        self.add_named_stats(creature_id, stats.immunities, "immunity")
        self.add_named_stats(creature_id, stats.resistances, "resistance")
        self.add_named_stats(creature_id, stats.weaknesses, "weakness")
        self.add_traits(creature_id, self.creature_name, creature.traits)
        for alias in sorted(creature.aliases):
            trait_id = self.node(
                "Trait", alias, original_name=alias, owner=self.creature_name,
                attributes={"alias": True}, parse_status="present",
            )
            self.edge(creature_id, "HAS_TRAIT", trait_id, {"alias": True})

        for ability in sorted(self.record.abilities, key=lambda item: canonical_term(item.name)):
            ability_name = canonical_term(ability.name)
            ability_id = self.node(
                "Ability",
                ability.name,
                original_name=ability.name,
                owner=self.creature_name,
                attributes={
                    "action_cost": fv_value(ability.action_cost),
                    "frequency": fv_value(ability.frequency),
                    "requirements": fv_value(ability.requirements),
                    "triggers": fv_value(ability.triggers),
                    "range": fv_value(ability.range),
                    "targets": fv_value(ability.targets),
                    "duration": fv_value(ability.duration),
                    "traits": sorted(ability.traits),
                    "text_hash": sha256_text(str(fv_value(ability.text) or "")),
                    "category": fv_value(ability.category),
                },
                parse_status=ability.parse_status.value,
                provenance=ability.provenance,
            )
            self.ability_ids[ability_name] = ability_id
            self.edge(creature_id, "HAS_ABILITY", ability_id)
            cost = fv_value(ability.action_cost)
            if cost:
                cost_id = self.add_simple(
                    "Action", "action_cost", cost, ability_id, ability_name,
                    rel="HAS_ACTION_COST", field=ability.action_cost,
                )
                action_id = self.node(
                    "Action", ability.name, original_name=ability.name,
                    owner=self.creature_name,
                    attributes={"action_cost": cost},
                    provenance=ability.provenance,
                )
                self.edge(creature_id, "HAS_ACTION", action_id, {"action_cost": cost})
            for label, field, node_type in (
                ("trigger", ability.triggers, "Trigger"),
                ("requirement", ability.requirements, "Requirement"),
                ("range", ability.range, "Range"),
                ("frequency", ability.frequency, "Frequency"),
                ("duration", ability.duration, "Duration"),
            ):
                value = fv_value(field)
                if value:
                    self.add_simple(
                        node_type, label, value, ability_id, ability_name, field=field
                    )
            self.add_traits(ability_id, ability_name, [
                ir.NamedValue(name=t, value=ir.FieldValue(value=None, status=ir.PresenceStatus.PRESENT))
                for t in ability.traits
            ])
            self.add_effects(ability_id, ability.effects, ability_name)
            for dependency in sorted(set(ability.dependencies)):
                target_id = self.ability_ids.get(canonical_term(dependency))
                if target_id and target_id != ability_id:
                    self.edge(ability_id, "DEPENDS_ON", target_id)
            if ability.parse_status == ir.PresenceStatus.UNPARSED:
                unresolved_id = self.node(
                    "Unresolved", "ability_text", original_name=ability.name,
                    owner=ability_name,
                    attributes={
                        "text_hash": sha256_text(str(fv_value(ability.text) or "")),
                        "reason": "ability text not deterministically parsed",
                    },
                    parse_status="unparsed", provenance=ability.provenance,
                )
                self.edge(ability_id, "HAS_UNRESOLVED_TEXT", unresolved_id)

        for attack in sorted(self.record.attacks, key=lambda item: canonical_term(item.name)):
            attack_name = canonical_term(attack.name)
            attack_id = self.node(
                "Attack",
                attack.name,
                original_name=attack.name,
                owner=self.creature_name,
                attributes={
                    "attack_type": fv_value(attack.attack_type),
                    "attack_bonus": fv_value(attack.attack_bonus),
                    "reach_or_range": fv_value(attack.reach_or_range),
                    "action_cost": fv_value(attack.action_cost),
                    "traits": sorted(attack.traits),
                    "text_hash": sha256_text(attack.text.value or ""),
                },
                parse_status=attack.parse_status.value,
                provenance=attack.provenance,
            )
            self.edge(creature_id, "HAS_ATTACK", attack_id)
            self.add_traits(attack_id, attack_name, [
                ir.NamedValue(name=t, value=ir.FieldValue(value=None, status=ir.PresenceStatus.PRESENT))
                for t in attack.traits
            ])
            for damage in sorted(attack.damage, key=lambda item: item.name):
                self.add_damage(attack_id, "DEALS_DAMAGE", damage, attack_name)
            self.add_effects(attack_id, attack.effects, attack_name)
            cost = fv_value(attack.action_cost)
            if cost:
                self.add_simple(
                    "Action", "action_cost", cost, attack_id, attack_name,
                    rel="HAS_ACTION_COST", field=attack.action_cost,
                )

        self.add_effects(creature_id, self.record.effects, self.creature_name)
        self.add_conditions(creature_id, self.record.conditions, self.creature_name)
        self.add_unresolved(self.record.unresolved_text, self.creature_name)
        return self.graph


def build_graph(record: ir.IRRecord) -> nx.MultiDiGraph:
    return _Builder(record).build()


def graph_to_dict(graph: nx.MultiDiGraph) -> dict[str, Any]:
    nodes = []
    for node_id, attrs in sorted(graph.nodes(data=True)):
        nodes.append({"id": node_id, **dict(sorted(attrs.items()))})
    edges = []
    for source, target, key, attrs in sorted(graph.edges(data=True, keys=True)):
        edges.append(
            {
                "source": source,
                "target": target,
                "rel": key,
                **dict(sorted(attrs.items())),
            }
        )
    return {
        "graph_schema_version": GRAPH_SCHEMA_VERSION,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes,
        "edges": edges,
    }


def graph_hash(graph: nx.MultiDiGraph) -> str:
    return sha256_text(canonical_json(graph_to_dict(graph)))
