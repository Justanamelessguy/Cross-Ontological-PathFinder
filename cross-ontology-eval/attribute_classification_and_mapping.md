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
