<<<<<<< HEAD
# D&D 3.5 to Pathfinder 2e attribute classification and field mapping

This specification identifies which parts of a D&D 3.5 monster stat block can be transferred directly to Pathfinder Second Edition (PF2e), which require a numerical rule, and which require interpretation or lack an equivalent. The unit of classification is the smallest assertion whose meaning can be assessed independently. One field can contain several such assertions.

## Rules and data sources

- **Source.** D&D 3.5 System Reference Document, [Reading the Monster Entries](https://www.d20srd.org/srd/monsters/intro.htm) and [Special Abilities](https://www.d20srd.org/srd/specialAbilities.htm). In the exported data, `D` denotes a record in `dnd35_expanded/`. Each key in `D.stat_block` contains a list of values. `D.name` and `D.description` supply the name and descriptive text.
- **Target.** The rules baseline is PF2e Remaster (project rules version 1.0.0, `remaster-compatible-core-subset`), using [GM Core (2023), Building Creatures](https://2e.aonprd.com/Rules.aspx?ID=2874) for creature statistics and [Encounter Design](https://2e.aonprd.com/Rules.aspx?ID=2715) for the role of creature level. The table numbers below refer to *GM Core*. These tables constrain PF2e values. The cross-system conversion choices belong to the project.
- **Legacy records.** `P` denotes a record in `pf2e/`. The export includes remastered and legacy entries. Use the remastered format unless the target explicitly specifies a legacy format. Apply that choice to the entire creature. Alignment codes apply only to a legacy format with an alignment field. Do not add that field to a remastered record. Use the target vocabulary for the selected edition throughout.
- **Field locations.** `P.stat_block.search_document` contains structured properties and a `markdown` string. A named entry within that string identifies a section of the stat block. A target path identifies where information belongs. It does not supply the value to copy.

## Classification procedure

1. **Separate assertions.** Keep the source field, list index, original text and the creature variant. Within each entry, separate the property from its value, units, scope, conditions and exceptions. Keep every qualifier linked to the assertion it restricts.
2. **Identify the target concept.** Compare the rules governing the property, its allowed values, scale and conditions of use. A matching name is evidence for a candidate correspondence only.
3. **Test for direct transfer (Category 1).** Accept only an explicitly supported correspondence in the direct mapping table. The target must express the same assertion after the listed normalization. Rescaling, selecting a replacement, inferring unstated effects or dropping a restriction disqualifies direct transfer.
4. **Test for a numerical rule (Category 2).** The target property and its meaning must be fixed, and a named rule must specify how to derive its value from the inputs and context. A numerical result may equal its input. A matching unit alone does not justify copying it.
5. **Identify semantic differences (Category 3).** Use this category when a choice of meaning, scope or mechanical representation is necessary, or when no defensible equivalent exists. Separate the choice of mechanic from any numerical parameters that have their own Category 2 rules.

Classify a known property even if its value is missing. If the property itself cannot be identified, retain the source text and the reason for leaving its category unassigned. Assigning a category does not imply that a target value was produced.

## Component boundaries

C1, C2 and C3 denote Categories 1, 2 and 3. Each row describes one source field or a group of related fields. Apply the split to each occurrence, including each alternative attack, movement mode, damage type or ability. A dash denotes no component in that category for the stated case.

| Source | C1 · Direct | C2 · Numerical | C3 · Semantic or without equivalent |
| --- | --- | --- | --- |
| `name` | Unchanged creature name | — | Renamed identity or variant |
| `Size/Type`, `Type` | Shared size, type label and each matching subtype separately | — | Unsupported or changed size, unmatched labels, inherited effects |
| `Hit Dice` | — | Stated average HP or the dice expression as evidence for HP | Hit Die count, die type and advancement as independent mechanics |
| `Initiative` | — | — | Standalone modifier and any special initiative conditions |
| `Speed` | Each recognized movement mode | Distance and unit for each mode and equipment state | Maneuverability, unsupported modes and movement restrictions |
| `Armor Class` | — | Main AC total | Touch AC, flat-footed AC and each size, Dexterity, armor, shield, natural, deflection or other contribution |
| `Base Attack/Grapple` | — | Base attack bonus as input to a specific attack | Standalone base attack and grapple totals, grapple effects |
| `Attack`, `Full Attack` | Channel, shared implement name and each explicit damage type | Each attack bonus, damage dice, flat bonus and range increment | Alternative or repeated attack sequences, critical rules, secondary attacks, additional effects and unmatched implements |
| `Space/Reach` | — | Footprint, default reach and each attack-specific reach | Exceptions that change how reach works |
| `Special Attacks`, `Special Qualities`, `description` | Shared labels for senses, unconditional languages, damage and defense targets | Each applicable DC, damage, duration, distance, area, resistance, weakness and recovery rate | Trigger, target selection, timing, frequency, effect, exceptions, sensory precision, communication conditions and unsupported mechanics |
| `Saves` | — | Fortitude, Reflex and Will totals separately | Conditional bonuses or effects that alter when a save applies |
| `Abilities` | — | Each numeric Str, Dex, Con, Int, Wis and Cha score separately | Rules attached to an explicit nonability |
| `Skills` | — | Each matched skill total, including separate Spot and Listen inputs for Perception | Unmatched skill functions, special uses and conditional bonuses |
| `Feats` | — | — | Each feat, its qualifying conditions and mechanical effects |
| `Environment`, `Organization`, `Treasure` | — | — | Terrain and climate, group composition and counts, treasure class and exceptions |
| `Challenge Rating` | — | One numeric rating per identified variant | Conditions that change the encounter or variant represented |
| `Alignment` | Single nominal value in a compatible legacy format | — | Frequency, alternatives, open-ended values or absent target field |
| `Advancement` | — | — | Each Hit Die range, corresponding size and progression method |
| `Level Adjustment` | — | — | Adjustment and eligibility restrictions |

A value can provide evidence for one component without becoming a separate target statistic. The individual AC contributions explain the total and are never added to it again. For an attack, keep each damage expression linked to its own damage type and effect. A numerical parameter embedded in an ability belongs to C2 only once the corresponding PF2e effect has been identified.

## Direct correspondence (Category 1)

For names and shared sizes, preserve the explicit source value unless a documented change applies. For traits and other controlled labels, require a match in the selected PF2e vocabulary and check the rule definition for a change of scope. Preserve the source spelling of names except for whitespace normalization. Compare controlled labels without regard to case and use the target spelling. Restrict abbreviations and label substitutions to the correspondences listed below.

| ID | D&D 3.5 component and location | PF2e destination | Transfer conditions |
| --- | --- | --- | --- |
| `C1.name` | Creature name — `D.name` | Creature name — `P.name` | Copy the name when the identity and variant retain the source name. A changed name is classified in Category 3. |
| `C1.size` | Creature size — size component of `D.stat_block["Size/Type"][i]` | Size — `P.stat_block.search_document.size[]` | Copy **Tiny, Small, Medium, Large, Huge, or Gargantuan** when the creature retains that size. `Fine`, `Diminutive`, `Colossal`, and deliberate size changes are classified in Category 3. |
| `C1.type_label` | Shared creature-type label — type component of `Size/Type`, or `D.stat_block["Type"]` | Creature trait — `P.stat_block.search_document.trait[]` | Copy the matching label **Aberration, Animal, Construct, Dragon, Elemental, Fey, Giant, Humanoid, Ooze, Plant, or Undead** when it describes the target creature. Assess each inherited rule separately under Category 3. |
| `C1.subtype_label` | Shared subtype label — parenthetical subtype in `Size/Type` | Creature trait — `P.stat_block.search_document.trait[]` | Copy a subtype only when the same trait exists in PF2e with the same meaning. Distinct or edition-specific subtypes are classified in Category 3. |
| `C1.alignment` | Nominal alignment — single nine-alignment value in `D.stat_block["Alignment"]` | Alignment — `P.stat_block.search_document.alignment`, for PF2e records that use alignment | Separate the frequency qualifier (`always`, `usually`, or `often`) and map `lawful good → LG`, `neutral good → NG`, `chaotic good → CG`, `lawful neutral → LN`, `neutral → N`, `chaotic neutral → CN`, `lawful evil → LE`, `neutral evil → NE`, `chaotic evil → CE`. The qualifier itself, mixed or open-ended values, and records without a PF2e alignment field are classified in Category 3. |
| `C1.speed_mode` | Movement-mode name — `D.stat_block["Speed"]` | Movement mode — the `Speed` entry in `P.stat_block.search_document.markdown` | Treat the standard unlabelled ground rate as land speed. Map **land → Speed**, **burrow → burrow Speed**, **climb → climb Speed**, **fly → fly Speed**, and **swim → swim Speed**. Distances and flight maneuverability are separate components. |
| `C1.sense_name` | Sense name — an explicit entry in `D.stat_block["Special Qualities"]` or `D.description` | Sense — the `Perception` entry in `P.stat_block.search_document.markdown` | Copy the presence of **darkvision, low-light vision, scent, or tremorsense** when the same sense applies. Range, precision, and other operating rules are separate components. |
| `C1.language_name` | Language name — an explicit, unconditional statement in `D.description` | Language — the `Languages` entry in `P.stat_block.search_document.markdown` | Copy a language whose name and meaning are shared by the chosen PF2e rules version. Conditional language knowledge, renamed languages, and special communication methods are classified in Category 3. |
| `C1.attack_channel` | Attack channel — `melee` or `ranged` in `D.stat_block["Attack"]` or `D.stat_block["Full Attack"]` | Strike channel — `Melee` or `Ranged` entry in `P.stat_block.search_document.markdown` | Map **melee → Melee** and **ranged → Ranged** for each attack. Attack modifiers, action costs, and attack sequences are separate components. |
| `C1.attack_name` | Attack implement or natural-attack name — explicit name in `Attack` or `Full Attack` | Strike name or carried item name — `Melee`, `Ranged`, or `Items` entry in PF2e `markdown` | Copy an exact shared weapon, carried item, or anatomical attack name. Different names for a related attack, such as `bite` and `jaws`, are classified in Category 3. |
| `C1.damage_type` | Damage-type label — explicit type in `Attack`, `Full Attack`, `Special Attacks`, or `D.description` | Damage type — `Damage` or ability entry in PF2e `markdown` | Copy an explicit label if it is **bludgeoning, piercing, slashing, acid, cold, electricity, fire, or sonic**. Damage dice, bonuses, and effects are separate components. |
| `C1.immunity_target` | Immunity target — explicit immunity in `Special Qualities` or `D.description` | Immunity target — `Immunities` entry in PF2e `markdown` | Copy the named damage type, condition, or effect category only when both rules use the same scope. Inherited type packages and altered scopes are classified in Category 3. |
| `C1.resistance_target` | Resistance target — explicit energy or damage resistance in `Special Qualities` or `D.description` | Resistance target — `Resistances` entry in PF2e `markdown` | Copy a shared damage-type label. The amount and exceptions are separate components. |
| `C1.weakness_target` | Vulnerability target — explicit energy vulnerability in `Special Qualities` or `D.description` | Weakness target — `Weaknesses` entry in PF2e `markdown` | Copy a shared damage-type label as the target of a PF2e weakness. The extra-damage calculation is classified in Category 2. |

Here `i` is the list index of the entry being classified. The name of an attack belongs to its Strike. Use the Items entry only for an object explicitly identified as carried. An anatomical attack does not establish possession of an item. A creature type or subtype establishes only membership in the corresponding class. It cannot independently establish an immunity, sense or other ability.

## Rule-based transformation (Category 2)

Each row identifies the numerical input, its target and the rule responsible for the conversion. The [Category 2 rule specification, version 1.0.0](https://github.com/Justanamelessguy/Cross-Ontological-PathFinder/blob/ed09c9b7b29f5900cdcad52cf69b91ecd4312275/cross-ontology-eval/docs/CATEGORY2_RULE_SPECIFICATION.md) documents the calculation methods, assumptions and boundaries. The rule IDs below identify the applicable method family. Use a numerical result only when a reproducible rule covers the case and its required inputs are available. The table numbers identify the PF2e design guidance for the target property.

| Component ID | D&D 3.5 input | PF2e target | Rule ID | GM Core guidance |
| --- | --- | --- | --- | --- |
| `C2.cr` | `Challenge Rating` | Creature level | `CR_TO_LEVEL` | Creature level and encounter design |
| `C2.hp` | Average hit points or the complete HP dice expression in `Hit Dice` | Hit Points | `HD_HP_TO_PF2E_HP` | Table 2–7, healing and regeneration |
| `C2.ac` | Main `Armor Class` value | Armor Class | `AC_TO_PF2E_AC` | Table 2–5 |
| `C2.saves` | Fortitude, Reflex, and Will bonuses in `Saves` | Fortitude, Reflex, and Will save modifiers | `SAVES_TO_PF2E_SAVES` | Table 2–6 |
| `C2.ability_mods` | Strength, Dexterity, Constitution, Intelligence, Wisdom, and Charisma scores in `Abilities` | Corresponding six attribute modifiers | `ABILITY_SCORES_TO_MODS` | Table 2–1 |
| `C2.skills_perception` | Bonuses for skills with an established PF2e counterpart in `Skills`, including relevant perception skills such as Spot and Listen | PF2e skill modifiers and Perception modifier | `SKILLS_TO_PF2E` | Tables 2–2 and 2–3 |
| `C2.speed_values` | Numeric land, burrow, climb, fly, and swim rates in `Speed` | Corresponding PF2e Speed values | `SPEED_VALUE_CONVERSION` | Speed |
| `C2.attack_mods` | Attack bonuses in `Attack` and `Full Attack`, plus applicable information from `Base Attack/Grapple` | PF2e Strike attack modifiers | `ATTACK_BONUS_TO_STRIKE` | Table 2–9 |
| `C2.damage_values` | Damage dice and numeric damage bonuses in `Attack`, `Full Attack`, and `Special Attacks` | PF2e Strike or ability damage values | `DAMAGE_TO_PF2E_DAMAGE` | Table 2–10 |
| `C2.range_reach` | Range increments in attacks and spatial measures in `Space/Reach` | PF2e range increment, footprint, and attack reach | `REACH_RANGE_CONVERSION` | Size, Speed and Strikes |
| `C2.defense_values` | Explicit resistance amounts, damage-reduction amounts with expressible exceptions, vulnerability intensity, fast-healing and regeneration rates in `Special Qualities` | PF2e resistance, weakness, fast-healing, or regeneration values | `DEFENSE_VALUES_TO_PF2E` | Table 2–8, regeneration and healing |
| `C2.ability_numeric_params` | Save DCs, damage amounts, durations, distances, and areas of special abilities in `Special Attacks`, `Special Qualities`, and `D.description` | Corresponding numerical parameters of PF2e abilities | `ABILITY_PARAMS_TO_PF2E` | Tables 2–11 and 2–12 for applicable spells and area damage, Design Abilities |

A source attack bonus and its underlying base attack bonus are inputs to the same Strike. Preserve their distinct roles. For a single-target damage expression use the damage rule once. For an area effect use the ability parameter rule. A duration, distance or DC attached to the same effect remains a separate parameter.

## Semantic reconstruction or no correspondence (Category 3)

Identify the source function and the conditions under which it operates. A reconstruction must preserve those conditions using a defensible PF2e representation. If the target has no such representation, record the component as unmappable. The absence of a corresponding field alone does not justify inventing an ability.

| Component ID | D&D 3.5 component or target requirement | PF2e representation or disposition |
| --- | --- | --- |
| `C3.name_change` | Creature names that change across editions | PF2e creature name established from the matched creature's identity |
| `C3.size_outlier` | `Fine`, `Diminutive`, or `Colossal` size or a deliberate edition-specific size change | PF2e size selected from its supported categories |
| `C3.type_semantics` | Creature types without an equivalent trait label, including Magical Beast, Monstrous Humanoid, Outsider, and Vermin, as well as nonmatching subtypes and inherited type mechanics | Appropriate PF2e traits and separately represented abilities |
| `C3.hd_advancement` | Hit Die count, die type, and HD-based advancement in `Hit Dice` and `Advancement` | No direct PF2e Hit Dice or advancement field. Represent any independent ability separately. |
| `C3.initiative` | Standalone `Initiative` modifier | No fixed initiative statistic in a PF2e creature stat block. Identify any specific Perception or skill effect separately. |
| `C3.ac_components` | Touch AC, flat-footed AC, and the component breakdown of `Armor Class` | No separate PF2e AC fields for these D&D defenses |
| `C3.bab_grapple` | `Base Attack/Grapple` as standalone statistics and grapple-specific mechanics | PF2e attack, Athletics, Grab, or other abilities according to function |
| `C3.attack_sequence` | Full-attack sequence, iterative or secondary-attack rules, attacks of opportunity, and action-economy effects in `Attack` and `Full Attack` | PF2e Strikes, actions, activities, and reactions according to function |
| `C3.movement_special` | Flight maneuverability grades and movement abilities without a matching mode in `Speed` | PF2e movement abilities according to function |
| `C3.senses_special` | Sense range without a corresponding PF2e range field, sense precision, blindsight/blindsense, and other special sensory mechanics | PF2e senses and perception abilities according to function |
| `C3.languages_special` | Renamed or conditional languages and special communication abilities | PF2e language or communication ability according to function |
| `C3.item_name_mechanics` | Nonmatching weapon, item, or natural-attack names and item-specific mechanics | PF2e Strike, item, or ability according to function |
| `C3.skill_semantics` | Skill functions without an established PF2e skill counterpart and skill-related effects of feats | PF2e skill or special ability according to function |
| `C3.special_abilities` | `Feats`, spell-like abilities, spell lists, unique `Special Attacks`, unique `Special Qualities`, auras, and nonstandard condition immunities | PF2e actions, reactions, spells, traits, or abilities according to function |
| `C3.defense_semantics` | Spell resistance, damage-reduction exceptions without a PF2e equivalent, and inherited immunity packages | PF2e defenses or abilities according to function |
| `C3.environment_org_treasure` | `Environment`, `Organization`, and `Treasure` | No standard corresponding PF2e creature-stat-block field. Separate descriptive context from explicitly carried items. |
| `C3.alignment_semantics` | Alignment frequency qualifiers, open-ended alignments, and alignment when the PF2e target has no alignment field | Descriptive characterization or unmappable attribute |
| `C3.level_adjustment` | `Level Adjustment` | No corresponding PF2e creature-stat-block field |
| `C3.pf2e_only` | PF2e-only requirements without a source field, including rarity, action costs, reactions, and target-specific traits | PF2e values constructed from creature role and target rules |

## Exceptions and conflicting evidence

| Situation | Decision |
| --- | --- |
| Missing or incomplete evidence | Preserve known sibling components. An absent value is unknown. Never substitute zero, a default trait or a value taken from a paired creature. |
| Explicit absence | Interpret a dash or nonability token according to its field. A confirmed nonability has no numeric score to convert. Record the numerical conversion as `not_applicable` for that score. An unreadable score is missing evidence. |
| Repeated or contradictory values | Compare only entries for the same variant, property, units and conditions. Combine identical observations while retaining both locations. If distinct values remain for the same assertion, withhold the value and record the conflict. |
| Conditional or alternative values | Keep each condition attached to its own branch. Classify the base value separately. If a target cannot express a restriction directly, assess the restricted effect under C3. Never promote a conditional value to an unconditional one. |
| Multiple possible targets | Use the stated function, affected entity and trigger to disambiguate. Split independent assertions. If a choice still requires interpretation, use C3. If evidence is insufficient to choose, withhold the target value. |
| Changed scope or inherited mechanics | Compare what is affected, under which conditions and with which exceptions. Transfer only independently equivalent components. A shared label cannot justify a broader or narrower effect. |
| Renamed, removed or redesigned attributes | Use documented edition or variant information to establish a change. A change of function requires C3. A difference in the value of a paired record alone does not establish a redesign. |
| Target-only requirements | Keep PF2e design choices separate from source assertions. Record no source transfer for a target-only property. |

## Mapping outcomes

Record the source location, component, category, target property, outcome and reason separately. Preserve the applicable rule ID and the resulting value when one exists. The category describes the correspondence. The outcome describes what happened to this occurrence.

| Outcome | When it applies |
| --- | --- |
| `transferred` | The same assertion is expressed in the target after permitted C1 normalization. |
| `transformed` | A C2 rule produced a numerical target value from the required inputs. |
| `reconstructed` | A C3 interpretation produced a defensible functional representation. |
| `unmappable` | The source assertion is understood, but the selected PF2e format offers no defensible equivalent. |
| `insufficient_source_information` | Missing, contradictory or ambiguous source evidence prevents a decision or value. |
| `not_applicable` | The property demonstrably does not apply to this creature or variant. |

If the target is known but no applicable calculation is defined, retain the C2 classification and record the missing rule as the reason for withholding a value. Leave the outcome unset. Reserve `insufficient_source_information` for gaps in the source evidence.

## Worked classifications

The outcomes below apply to individual assertions. For the D&D entry `30 ft. (6 squares), fly 50 ft. (clumsy)`, the movement modes land and fly map to `Speed` and `fly Speed` (C1). The two rates belong to C2. The six squares restate the land distance. The maneuverability grade `clumsy` belongs to C3 because a flight speed alone cannot express the restrictions on flight.

| Case | Source and context | Decision and reason | Outcome |
| --- | --- | --- | --- |
| C1 · Shared size | `Large Giant`, with unchanged size | Map `Large` to the PF2e size list. The type is an independent assertion. | `transferred` |
| C1 · Qualified alignment | `Usually chaotic evil` in a legacy target with alignment | Map only `chaotic evil` to `CE`. The code cannot express `Usually`. Classify that qualifier separately under C3. | `transferred` for the nominal alignment |
| C2 · Ability score | `Dex 14` | The source is a score and the target is a modifier. The [ability modifier rule](https://www.d20srd.org/srd/theBasics.htm) gives `floor((14 − 10) / 2) = +2`. | `transformed` for the modifier |
| C2 · Negative rounding | `Wis 9` | The same rule gives `floor((9 − 10) / 2) = −1`. Truncation toward zero would produce an incorrect modifier of 0. | `transformed` for the modifier |
| C3 · No counterpart | `Level Adjustment +2` | The adjustment concerns a monster as a player character. PF2e creature level describes encounter threat. Adding 2 to creature level would change the meaning. | `unmappable` |
| C3 · Context-dependent attack name | `Bite` explicitly describes an attack with the creature's jaws, and the target uses `jaws` | Represent the attack as a jaws Strike. The correspondence depends on the anatomy and function described in the text. Classify damage and additional effects separately. | `reconstructed` for the attack identity |

## Related specifications

The [machine-readable mapping specification, version 1.0.0](https://github.com/Justanamelessguy/Cross-Ontological-PathFinder/blob/ed09c9b7b29f5900cdcad52cf69b91ecd4312275/cross-ontology-eval/config/attribute_mapping_spec_v1.json) uses the same component IDs. It records the target attribute, normalization or transformation rule and whether a component is eligible for language-model processing. The [outcome definitions](https://github.com/Justanamelessguy/Cross-Ontological-PathFinder/blob/ed09c9b7b29f5900cdcad52cf69b91ecd4312275/cross-ontology-eval/monster_eval/contracts.py) distinguish the six dispositions above.
=======
# D&D 3.5 → Pathfinder 2e: Attribute Classification and Mapping

Classification applies to the smallest meaningful part of an attribute. A compound source field can therefore contribute to more than one category. For example, `Size/Type` contains both a size and a creature type; `Speed` contains movement modes and distances. Source text may be split and normalized before classification. A matching field name alone does not make its value directly transferable.

In the exported dataset, `D` means a D&D 3.5 record from `dnd35_expanded/`, and `P` means a Pathfinder 2e record from `pf2e/`. `D.stat_block` stores each labeled value as a list; `P.stat_block.search_document` contains the structured PF2e fields and the `markdown` stat-block text. The PF2e element named in each mapping is the corresponding creature-stat-block attribute.

## Category 1 — Direct correspondence

An explicitly stated source component belongs here when it has the same qualitative meaning in PF2e and its value can be transferred without numerical rescaling or redesign. Extraction from a combined string, consistent spelling, and established abbreviations are permitted. The rule transfers only the component named in the table; it does not transfer any other mechanics attached to the source field.

| D&D 3.5 attribute and source location | PF2e equivalent and dataset location | Mapping rule |
| --- | --- | --- |
| Creature name — `D.name` | Creature name — `P.name` | Copy the name when the chosen creature has the same name in both systems. A changed name is classified in Category 3. |
| Creature size — size component of `D.stat_block["Size/Type"][0]` | Size — `P.stat_block.search_document.size[]` | Copy **Tiny, Small, Medium, Large, Huge, or Gargantuan** when the creature retains that size. `Fine`, `Diminutive`, `Colossal`, and deliberate size changes are classified in Category 3. |
| Shared creature-type label — type component of `Size/Type`, or `D.stat_block["Type"]` | Creature trait — `P.stat_block.search_document.trait[]` | Copy the matching label **Aberration, Animal, Construct, Dragon, Elemental, Fey, Giant, Humanoid, Ooze, Plant, or Undead** when it describes the target creature. This transfers the label, not the D&D type's inherited rules. |
| Shared subtype label — parenthetical subtype in `Size/Type` | Creature trait — `P.stat_block.search_document.trait[]` | Copy a subtype only when the same trait exists in PF2e with the same meaning. Distinct or edition-specific subtypes are classified in Category 3. |
| Nominal alignment — single nine-alignment value in `D.stat_block["Alignment"]` | Alignment — `P.stat_block.search_document.alignment`, for PF2e records that use alignment | Remove the frequency qualifier (`always`, `usually`, or `often`) and map `lawful good → LG`, `neutral good → NG`, `chaotic good → CG`, `lawful neutral → LN`, `neutral → N`, `chaotic neutral → CN`, `lawful evil → LE`, `neutral evil → NE`, `chaotic evil → CE`. The qualifier itself, mixed or open-ended values, and records without a PF2e alignment field are classified in Category 3. |
| Movement-mode name — `D.stat_block["Speed"]` | Movement mode — the `**Speed**` entry in `P.stat_block.search_document.markdown` | Map **land → Speed**, **burrow → burrow Speed**, **climb → climb Speed**, **fly → fly Speed**, and **swim → swim Speed**. Distances and flight maneuverability are separate components. |
| Sense name — an explicit entry in `D.stat_block["Special Qualities"]` or `D.description` | Sense — the `**Perception**` entry in `P.stat_block.search_document.markdown` | Copy the presence of **darkvision, low-light vision, scent, or tremorsense** when the same sense applies. Range, precision, and other operating rules are separate components. |
| Language name — an explicit, unconditional statement in `D.description` | Language — the `**Languages**` entry in `P.stat_block.search_document.markdown` | Copy a language whose name and meaning are shared by the chosen PF2e rules version. Conditional language knowledge, renamed languages, and special communication methods are classified in Category 3. |
| Attack channel — `melee` or `ranged` in `D.stat_block["Attack"]` or `D.stat_block["Full Attack"]` | Strike channel — `**Melee**` or `**Ranged**` entry in `P.stat_block.search_document.markdown` | Map **melee → Melee** and **ranged → Ranged** for each attack. Attack modifiers, action costs, and attack sequences are separate components. |
| Attack implement or natural-attack name — explicit name in `Attack` or `Full Attack` | Strike name or carried item name — `**Melee**`, `**Ranged**`, or `**Items**` entry in PF2e `markdown` | Copy an exact shared weapon, carried item, or anatomical attack name. Different names for a related attack, such as `bite` and `jaws`, are classified in Category 3. |
| Damage-type label — explicit type in `Attack`, `Full Attack`, `Special Attacks`, or `D.description` | Damage type — `**Damage**` or ability entry in PF2e `markdown` | Copy an explicit shared type: **bludgeoning, piercing, slashing, acid, cold, electricity, fire, or sonic**. Damage dice, bonuses, and effects are separate components. |
| Immunity target — explicit immunity in `Special Qualities` or `D.description` | Immunity target — `**Immunities**` entry in PF2e `markdown` | Copy the named damage type, condition, or effect category only when both rules use the same scope. Inherited type packages and altered scopes are classified in Category 3. |
| Resistance target — explicit energy or damage resistance in `Special Qualities` or `D.description` | Resistance target — `**Resistances**` entry in PF2e `markdown` | Copy a shared damage-type label. The amount and exceptions are separate components. |
| Vulnerability target — explicit energy vulnerability in `Special Qualities` or `D.description` | Weakness target — `**Weaknesses**` entry in PF2e `markdown` | Copy a shared damage-type label as the target of a PF2e weakness. The extra-damage calculation is classified in Category 2. |

## Category 2 — Rule-based transformation

A corresponding PF2e statistic or numerical property exists, but the D&D value cannot be copied. A deterministic rule derives a PF2e value using the source information and PF2e creature-building constraints.

| D&D 3.5 source component | PF2e target attribute |
| --- | --- |
| `Challenge Rating` | Creature level |
| Average hit points and other HP information in `Hit Dice` | Hit Points |
| Main `Armor Class` value | Armor Class |
| Fortitude, Reflex, and Will bonuses in `Saves` | Fortitude, Reflex, and Will save modifiers |
| Strength, Dexterity, Constitution, Intelligence, Wisdom, and Charisma scores in `Abilities` | Corresponding six attribute modifiers |
| Bonuses for skills with an established PF2e counterpart in `Skills`; relevant perception skills such as Spot and Listen | PF2e skill modifiers and Perception modifier |
| Numeric land, burrow, climb, fly, and swim rates in `Speed` | Corresponding PF2e Speed values |
| Attack bonuses in `Attack` and `Full Attack`; applicable information from `Base Attack/Grapple` | PF2e Strike attack modifiers |
| Damage dice and numeric damage bonuses in `Attack`, `Full Attack`, and `Special Attacks` | PF2e Strike or ability damage values |
| Range increments in attacks; spatial measures in `Space/Reach` | PF2e range increment, footprint, and attack reach |
| Explicit resistance amounts, damage-reduction amounts with expressible exceptions, vulnerability intensity, fast-healing and regeneration rates in `Special Qualities` | PF2e resistance, weakness, fast-healing, or regeneration values |
| Save DCs, damage amounts, durations, distances, and areas of special abilities in `Special Attacks`, `Special Qualities`, and `D.description` | Corresponding numerical parameters of PF2e abilities |

## Category 3 — Semantic reconstruction or no direct correspondence

These components have no clean PF2e field or require interpretation of creature identity, ability function, or edition-specific rules. A target representation is constructed where a defensible functional equivalent exists; otherwise the component is marked unmappable.

| D&D 3.5 source component | PF2e representation or disposition |
| --- | --- |
| Creature names that change across editions | PF2e creature name established from the matched creature's identity |
| `Fine`, `Diminutive`, or `Colossal` size; deliberate edition-specific size changes | PF2e size selected from its supported categories |
| Creature types without an equivalent trait label, including Magical Beast, Monstrous Humanoid, Outsider, and Vermin; nonmatching subtypes; inherited type mechanics | Appropriate PF2e traits and separately represented abilities |
| Hit Die count, die type, and HD-based advancement in `Hit Dice` and `Advancement` | No direct PF2e Hit Dice or advancement field; relevant creature behavior represented separately |
| Standalone `Initiative` modifier | No fixed initiative statistic in a PF2e creature stat block; relevant Perception or skill use represented through PF2e rules |
| Touch AC, flat-footed AC, and the component breakdown of `Armor Class` | No separate PF2e AC fields for these D&D defenses |
| `Base Attack/Grapple` as standalone statistics; grapple-specific mechanics | PF2e attack, Athletics, Grab, or other abilities according to function |
| Full-attack sequence, iterative or secondary-attack rules, attacks of opportunity, and action-economy effects in `Attack` and `Full Attack` | PF2e Strikes, actions, activities, and reactions according to function |
| Flight maneuverability grades and movement abilities without a matching mode in `Speed` | PF2e movement abilities according to function |
| Sense range without a corresponding PF2e range field, sense precision, blindsight/blindsense, and other special sensory mechanics | PF2e senses and perception abilities according to function |
| Renamed or conditional languages and special communication abilities | PF2e language or communication ability according to function |
| Nonmatching weapon, item, or natural-attack names; item-specific mechanics | PF2e Strike, item, or ability according to function |
| Skill functions without an established PF2e skill counterpart | PF2e skill or special ability according to function |
| `Feats`, spell-like abilities, spell lists, unique `Special Attacks`, unique `Special Qualities`, auras, and nonstandard condition immunities | PF2e actions, reactions, spells, traits, or abilities according to function |
| Spell resistance, damage-reduction exceptions without a PF2e equivalent, and inherited immunity packages | PF2e defenses or abilities according to function |
| `Environment`, `Organization`, and `Treasure` | No standard corresponding PF2e creature-stat-block field; descriptive information or carried items represented where applicable |
| Alignment frequency qualifiers, open-ended alignments, and alignment when the PF2e target has no alignment field | Descriptive characterization or unmappable attribute |
| `Level Adjustment` | No corresponding PF2e creature-stat-block field |
| PF2e-only requirements without a source field, including rarity, action costs, reactions, and target-specific traits | PF2e values constructed from creature role and target rules |
>>>>>>> origin/field-mapping
