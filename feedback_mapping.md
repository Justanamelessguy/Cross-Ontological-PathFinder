# Review: Attribute classification and mapping specification

**Overall: Request changes**

The three-category approach is appropriate and directly supports the research question. However, the current document is not yet rigorous enough to serve as an implementation specification or reproducible classification reference.

### 1. Define the classification unit
**Required**

The smallest-meaningful-component principle is correct. Apply it consistently.

For every compound source field, explicitly define its decomposition.

Examples:
- `Size/Type`: size, creature type, subtype.
- `Speed`: movement mode, distance, maneuverability.
- `Armor Class`: total AC and individual components.
- `Attack`: channel, implement, modifier, damage, effects.

Each component must be classified independently.

### 2. Make category boundaries explicit
**Required**

Define operational inclusion and exclusion criteria.

- **Category 1:** Same meaning, transferable without numerical rescaling or mechanical reinterpretation.
- **Category 2:** A deterministic, reproducible transformation rule exists.
- **Category 3:** Requires semantic interpretation, reconstruction, or has no defensible equivalent.

A similar field name or label is not sufficient evidence of equivalence.

### 3. Separate category from mapping outcome
**Required**

Keep the three categories, but record the result separately.

Suggested outcomes:
- `transferred`
- `transformed`
- `reconstructed`
- `unmappable`
- `insufficient_source_information`
- `not_applicable`

Semantic reconstruction and unmappability are different outcomes and must not be conflated.

### 4. Specify Category 2 rules
**Required**

Every deterministic transformation needs:
- Required source inputs.
- Target attribute.
- Explicit formula or algorithm.
- PF2e constraints.
- Rounding and boundary rules.
- Missing-data behaviour.
- Exceptional cases.
- Rule source/version.

"Derive an appropriate PF2e value" is not a sufficiently reproducible rule.

### 5. Resolve ambiguity and exceptions
**Required**

Define how to handle:
- Missing or contradictory source information.
- Conditional values.
- Multiple possible target attributes.
- Changed mechanical scope.
- Edition-specific mechanics.
- Attributes removed or deliberately redesigned in the PF2e counterpart.

Direct correspondence should be the most restrictive category.

### 6. Establish the PF2e rules baseline
**Required**

Specify the PF2e rules version used throughout the mapping specification. Cite the relevant rules or creature-building guidance for each transformation where possible.

### 7. Add worked examples
**Recommended**

Include straightforward and difficult examples for all three categories. Explain why each example belongs to its category, particularly where a similar-looking attribute is not mechanically equivalent.

### 8. Provide machine-readable rules
**Recommended**

Keep Markdown as the human-readable specification, but provide a structured version that the mapping pipeline and evaluator can consume.

Include source component, category, target attribute, transformation rule, and whether LLM processing is required.

**Acceptance criterion:** Two independent implementations should classify the same source components consistently and apply the same deterministic transformations.
