"""Unit tests: deterministic primitives, parsers and IR invariants."""

from __future__ import annotations

import json

from monster_eval import ir
from monster_eval.alignment import AliasResolver
from monster_eval.config import RunConfig
from monster_eval.text_parser import (
    parse_ability_text,
    parse_action_cost,
    parse_attack_text,
    parse_conditions,
    parse_damage,
    split_melee_block,
)
from monster_eval.util import canonical_json, canonical_term, stable_id


def test_canonical_json_is_order_independent() -> None:
    assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'


def test_canonical_term_normalises_punctuation_and_case() -> None:
    assert canonical_term("Will-O’-Wisp") == canonical_term("Will-O'-Wisp")
    assert canonical_term("Fort") == canonical_term("fort")


def test_stable_id_is_reproducible_and_type_scoped() -> None:
    first = stable_id("creature-1", "Statistic", "ac", 0)
    assert first == stable_id("creature-1", "Statistic", "ac", 0)
    assert first != stable_id("creature-1", "Trait", "ac", 0)


def test_alias_resolver_uses_explicit_table() -> None:
    resolver = AliasResolver({"canonical_overrides": {"AC": "Armor Class"}})
    assert resolver.canon("AC") == "armor_class"


def test_parse_action_cost() -> None:
    assert parse_action_cost("[one-action] Bite")[0] == "one-action"
    assert parse_action_cost("No marker")[0] is None


def test_parse_damage_extracts_formula_and_type() -> None:
    parsed = parse_damage("1d8+6 piercing plus poison")
    assert parsed
    assert parsed[0]["formula"] == "1d8+6"
    assert parsed[0]["damage_type"] == "piercing"


def test_parse_conditions_extracts_degree_and_duration() -> None:
    parsed = parse_conditions("target is enfeebled 1 (1 round) and stunned 2")
    names = {item["name"] for item in parsed}
    assert {"enfeebled", "stunned"} <= names
    assert any(item["value"] == 1 for item in parsed)


def test_parse_ability_text_preserves_unparsed_text() -> None:
    parsed = parse_ability_text("Mystery", "An effect that is not deterministically parsed.")
    assert parsed["text"]
    assert parsed["parse_status"] == "unparsed"


def test_split_melee_block_separates_embedded_abilities() -> None:
    text = (
        "[one-action] claw +11, Damage 1d6 slashing Venom ( poison ) "
        "Saving Throw DC 18 Fortitude; Stage 1 1d4 poison damage"
    )
    attacks, abilities = split_melee_block(text)
    assert len(attacks) == 1
    assert any("Venom" in name for name, _ in abilities)


def test_parse_attack_text_handles_secondary_bonus() -> None:
    attacks = parse_attack_text("[one-action] fangs +11 [ +6/+1 ], Damage 1d8+6 piercing")
    assert len(attacks) == 1
    assert attacks[0]["attack_bonus"] == 11
    assert attacks[0]["name"] == "fangs"


def test_field_value_statuses_are_distinct() -> None:
    assert ir.present(3).status is ir.PresenceStatus.PRESENT
    assert ir.absent().status is ir.PresenceStatus.ABSENT
    assert ir.unknown().status is ir.PresenceStatus.UNKNOWN
    assert ir.unparsed("x").status is ir.PresenceStatus.UNPARSED


def test_ir_canonical_dict_round_trips(config: RunConfig, sample_ir) -> None:
    document = sample_ir.canonical_dict()
    restored = ir.IRRecord.model_validate(json.loads(canonical_json(document)))
    assert restored.record_id == sample_ir.record_id
    assert restored.content_hash() == sample_ir.content_hash()
