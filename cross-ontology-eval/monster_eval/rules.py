"""Deterministic PF2e rule/constraint checks (scoped subset).

This is intentionally separate from structural ontology validation.
Rules are versioned and return explicit violations; semantic-only cases can be
marked as requiring reviewed reference annotations.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import networkx as nx

from .config import RunConfig
from .contracts import EvaluationStatus, Issue, ProvenanceBundle, EvaluationEnvelope, IdentifierBundle
from .util import canonical_term, load_json, sha256_file


def load_rules(config: RunConfig) -> dict[str, Any]:
    path = Path(config.resolve(str(config.get("pf2e_rules", "config/pf2e_rules_v1.json"))))
    return {"path": path, "document": load_json(path), "sha256": sha256_file(path)}


def _issue(code: str, message: str, *, rule_id: str, severity: str = "error", path: str | None = None, expected: Any = None, actual: Any = None) -> Issue:
    return Issue(code=code, message=message, severity=severity, path=path, rule_id=rule_id, expected=expected, actual=actual)


def validate_graph_rules(graph: nx.MultiDiGraph, rules_doc: dict[str, Any]) -> dict[str, Any]:
    issues: list[Issue] = []
    known_conditions = {canonical_term(x) for x in rules_doc.get("known_conditions", [])}
    known_damage = {canonical_term(x) for x in rules_doc.get("known_damage_types", [])}
    known_actions = set(rules_doc.get("known_action_costs", []))

    for node_id, attrs in graph.nodes(data=True):
        ntype = attrs.get("node_type")
        name = attrs.get("canonical_name") or attrs.get("original_name")
        # PF2E-STRUCT-001
        if ntype == "Creature":
            level = attrs.get("level")
            if isinstance(level, bool):
                issues.append(_issue("rules.invalid_level", "Creature level must not be boolean", rule_id="PF2E-STRUCT-001", path=f"node:{node_id}.level", expected="integer -1..30", actual=level))
            elif isinstance(level, (int, float)):
                if not float(level).is_integer() or not (-1 <= int(level) <= 30):
                    issues.append(_issue("rules.level_out_of_range", "Creature level outside PF2e bounds", rule_id="PF2E-STRUCT-001", path=f"node:{node_id}.level", expected="-1..30 integer", actual=level))
        # PF2E-STRUCT-002
        if ntype == "Statistic":
            stype = attrs.get("statistic_type")
            value = attrs.get("value")
            bounds = {
                "ac": (-5, 80), "hp": (0, 1000), "save": (-10, 60), "perception": (-10, 60),
                "ability_modifier": (-10, 20), "skill": (-10, 60), "speed": (0, 500),
                "resistance": (0, 100), "weakness": (0, 100), "immunity": (0, 100),
            }
            if stype in bounds and isinstance(value, (int, float)) and not isinstance(value, bool):
                lo, hi = bounds[stype]
                if not float(value).is_integer() or not (lo <= int(value) <= hi):
                    issues.append(_issue("rules.numeric_out_of_range", "Numeric statistic outside plausible PF2e bounds", rule_id="PF2E-STRUCT-002", path=f"node:{node_id}.value", expected=f"integer {lo}..{hi}", actual=value))
        # PF2E-NAME-001
        if ntype == "Condition":
            key = canonical_term(name)
            # allow valued persistent damage represented in name
            if key and key not in known_conditions and not key.startswith("persistent_damage"):
                issues.append(_issue("rules.unknown_condition", "Condition name not in known PF2e condition subset", rule_id="PF2E-NAME-001", severity="error", path=f"node:{node_id}.canonical_name", expected="known PF2e condition", actual=name))
        # PF2E-NAME-002 (damage/type traits)
        if ntype == "Damage":
            # damage type may be represented as linked Trait node; formula checked lightly
            formula = attrs.get("damage_formula")
            if formula is not None and isinstance(formula, str) and formula.strip():
                if not re.fullmatch(r"\d+d\d+([+-]\d+)?", formula.replace(" ", "")):
                    issues.append(_issue("rules.invalid_damage_formula", "Damage formula is not a supported deterministic PF2e dice expression", rule_id="PF2E-NAME-002", severity="warning", path=f"node:{node_id}.damage_formula", expected="XdY+Z", actual=formula))
        if ntype == "Trait" and attrs.get("damage_type") is True:
            key = canonical_term(name)
            if key and key not in known_damage:
                issues.append(_issue("rules.unknown_damage_type", "Damage type not in known PF2e damage type subset", rule_id="PF2E-NAME-002", severity="warning", path=f"node:{node_id}.canonical_name", expected="known PF2e damage type", actual=name))
        # PF2E-ACT-001
        action_cost = attrs.get("action_cost")
        if action_cost is not None and isinstance(action_cost, str) and action_cost.strip():
            if action_cost not in known_actions:
                issues.append(_issue("rules.invalid_action_cost", "Action cost is not a canonical PF2e action cost", rule_id="PF2E-ACT-001", path=f"node:{node_id}.action_cost", expected=sorted(known_actions), actual=action_cost))

    # PF2E-SAVE-001 light check on ability/effect text blobs when present
    for node_id, attrs in graph.nodes(data=True):
        if attrs.get("node_type") not in ("Ability", "Effect"):
            continue
        text = attrs.get("text")
        if not isinstance(text, str) or not text:
            continue
        if "Saving Throw" in text or "DC " in text:
            has_save = re.search(r"\b(Fortitude|Reflex|Will)\b", text)
            has_dc = re.search(r"\bDC\s+\d+\b", text)
            if has_dc and not has_save:
                issues.append(_issue("rules.save_notation_missing_save", "DC present but no Fortitude/Reflex/Will save name found", rule_id="PF2E-SAVE-001", severity="warning", path=f"node:{node_id}.text", expected="DC with Fortitude/Reflex/Will", actual=text[:160]))

    hard = [i for i in issues if i.severity == "error"]
    soft = [i for i in issues if i.severity == "warning"]
    return {
        "status": "ok",
        "rules_version": rules_doc.get("rules_version"),
        "pf2e_version": rules_doc.get("pf2e_version"),
        "scope": rules_doc.get("scope"),
        "issue_count": len(issues),
        "hard_issue_count": len(hard),
        "soft_issue_count": len(soft),
        "issues": [i.model_dump(mode="json") for i in issues],
    }


def validate_graphs_rules(graphs: dict[str, nx.MultiDiGraph], rules_doc: dict[str, Any]) -> dict[str, Any]:
    results = {name: validate_graph_rules(graph, rules_doc) for name, graph in sorted(graphs.items())}
    return {
        "rules_version": rules_doc.get("rules_version"),
        "pf2e_version": rules_doc.get("pf2e_version"),
        "scope": rules_doc.get("scope"),
        "records_validated": len(results),
        "records_with_hard_issues": sum(1 for r in results.values() if r["hard_issue_count"] > 0),
        "records_with_soft_issues": sum(1 for r in results.values() if r["soft_issue_count"] > 0),
        "issues_total": sum(r["issue_count"] for r in results.values()),
        "results": results,
    }
