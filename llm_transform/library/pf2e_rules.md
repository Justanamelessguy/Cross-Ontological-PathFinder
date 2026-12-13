<!-- status: demo -->
<!-- Entwurf der KI, NICHT von einem Menschen gegen Archives of Nethys geprueft. Fuer Ergebnisse im Bericht erst pruefen/ersetzen und status auf reviewed setzen (siehe library/README.md). Alles ab der naechsten Zeile geht in den Prompt (Strategie few_shot_rules). -->
- Action types: use "passive" for always-on traits, auras, resistances, weaknesses and innate spell lists; "free-action" or "reaction" for things that fire on a trigger; "one-action", "two-actions" or "three-actions" for activities the creature chooses to take. A "reaction" always needs a trigger.
- Effects that happen when a Strike hits (grab, knock prone, poison, paralysis) are free-action or passive riders with the trigger "hits with the listed Strike"; they are not separate activities.
- Typical damage types: claws slashing, bites and horns piercing, slams, fists and tails bludgeoning; elemental or magical effects use their element (fire, cold, acid, electricity, sonic, force, poison, mental).
- Traits: use tradition traits (arcane, divine, occult, primal) only for magical effects and only one tradition per spell list; school traits like evocation only for spell effects. Use "attack" only for attacks, "incapacitation" for effects that can take a creature out of the fight (paralysis, sleep, stun), "fear" and "mental" for fear effects.
- There is no damage reduction in PF2e. Use resistance (to a damage type) or weakness instead, and write the value as a slot.
- Innate spell lists use ONE spell DC for all spells and ONE tradition; keep the spell names and their frequency in the text.
- Regeneration and fast healing are passive and heal each turn; regeneration is turned off by named damage types (for example fire or acid). Use a healing slot for the amount.
- Use PF2e condition names (prone, grabbed, frightened, paralyzed, slowed) instead of describing them. "Slowed" removes actions; "single actions only" restrictions are best expressed with it.
- Saving throws are Fortitude, Reflex or Will; the DC is always a slot of kind dc.
- If a D&D detail has no PF2e counterpart (attacks of opportunity details, "cannot react" clauses), drop it and say so in preserved_function. If the whole ability is meaningless in PF2e, answer unmappable with a reason.
