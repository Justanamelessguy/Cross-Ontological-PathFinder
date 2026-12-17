# Project Handover: Cross-Ontology Transformation from D&D 3.5 to Pathfinder 2e

## 1. Project overview

This project investigates how to transform creature attributes from Dungeons & Dragons 3.5 (D&D 3.5) into Pathfinder Second Edition (PF2e).

The central research question is:

**To what extent can cross-ontology transformation between D&D 3.5 and PF2e be performed through direct mappings and deterministic rules, and which transformations require semantic reconstruction using a Large Language Model (LLM)?**

The project implements and evaluates a hybrid transformation pipeline consisting of three transformation categories:

- **Category 1 — Direct mapping:** Attributes with equivalent meaning in both systems can be transferred directly, subject only to permitted normalization.
- **Category 2 — Deterministic transformation:** Attributes have a corresponding PF2e representation, but require explicit rules, recalculation, or numerical rescaling.
- **Category 3 — Semantic reconstruction:** Attributes lack a direct equivalent and require interpretation, functional redesign, or an explicit unmappable decision. These are handled by an LLM where appropriate.

The output of all three categories is combined into a PF2e-oriented attribute representation and converted into an ontology graph.

The generated graph is then compared with the graph constructed from the corresponding official PF2e creature statblock.

The purpose is not to generate natural-language PF2e statblocks. The purpose is to generate structured attributes and relationships that can be represented and evaluated as an ontology graph.

---

## 2. Research objectives

The project has five main objectives.

### Objective A — Classify source attributes

Identify and decompose D&D 3.5 creature attributes into the smallest meaningful components.

Assign each component to exactly one transformation category according to the authoritative mapping specification.

### Objective B — Transform attributes

Implement a hybrid transformation approach:

- Category 1: deterministic direct mapping.
- Category 2: deterministic, versioned transformation rules.
- Category 3: LLM-assisted semantic reconstruction or explicit unmappability.

### Objective C — Construct a combined PF2e representation

Merge the results from all three categories into a canonical intermediate representation (IR).

Preserve provenance, transformation status, and unresolved information.

### Objective D — Construct ontology graphs

Convert the combined transformed representation into a typed ontology graph.

Separately construct the graph for the official PF2e reference creature.

### Objective E — Evaluate transformation quality

Compare the generated graph against the official PF2e reference graph.

Measure structural agreement, attribute agreement, semantic correspondence, and transformation coverage.

The evaluation must distinguish between:

- Correct transformations.
- Incorrect transformations.
- Missing transformations.
- Unresolved transformations.
- Unsupported source information.
- PF2e-only target attributes.

These outcomes must not be collapsed into a single undifferentiated score.

---

## 3. Authoritative research specification

The most important classification document is:

`attribute_classification_and_mapping.md`

This document defines the three categories and is the authoritative human-readable mapping specification.

The machine-readable specification is:

`cross-ontology-eval/config/attribute_mapping_spec_v1.json`

The implementation must follow these specifications.

### Category 1 — Direct mapping

A source component belongs to Category 1 only when its meaning is sufficiently equivalent to a PF2e attribute that it can be transferred without numerical rescaling or semantic redesign.

Examples include:

- Shared creature traits.
- Size, where the target representation retains equivalent meaning.
- Alignment normalization.
- Movement-mode names.
- Sense and language names.
- Attack channel, where equivalent semantics are established.
- Attack implement, where equivalent.
- Damage-type labels.
- Immunity, resistance, and weakness targets.

A matching field name is not sufficient evidence of semantic equivalence.

### Category 2 — Deterministic transformation

A source component belongs to Category 2 when a corresponding PF2e statistic exists, but its value must be recalculated or transformed.

Examples include:

- Challenge Rating to PF2e level.
- Hit Points.
- Armour Class.
- Saving throws.
- Ability scores to ability modifiers.
- Skills.
- Speeds where numerical recalculation is necessary.
- Attack bonuses.
- Damage.
- Reach.
- Resistance and weakness amounts.
- Numerical parameters of abilities.

Every transformation must have an explicit, versioned rule.

Do not use an undocumented heuristic or an LLM to calculate Category 2 values.

### Category 3 — Semantic reconstruction

A component belongs to Category 3 when there is no direct equivalent or when its mechanical meaning must be reconstructed.

Examples include:

- Special attacks.
- Special qualities.
- Feats.
- Spell-like abilities.
- Auras.
- Full attack sequences and action economy.
- Grapple mechanics.
- Special senses.
- Spell resistance.
- Damage reduction exceptions.
- Complex conditional mechanics.

The LLM may identify and reconstruct a functional PF2e equivalent where defensible.

Otherwise, it must explicitly return an unmappable or unresolved outcome.

The LLM must not invent balancing numbers. Numerical balancing parameters are handled separately.

### Classification granularity

Classification must operate on the smallest meaningful source component.

Compound source fields must be decomposed.

For example, a field containing multiple attack properties must not be treated as one indivisible attribute if its components belong to different transformation categories.

Every extracted source component must have an explicit disposition.

---

## 4. Existing project architecture

The project is divided into two principal subsystems.

### A. `llm_transform/`

This subsystem handles Category 3 semantic reconstruction.

Existing functionality includes:

- Source case extraction.
- Prompt generation.
- Context anonymization.
- Zero-shot and few-shot prompt variants.
- Local Ollama model execution.
- Structured JSON output.
- Ability schema validation.
- Repair and retry handling.
- Placeholder and numerical leakage checks.
- Run logging.
- Benchmark execution.
- Export to the cross-ontology evaluator.

The LLM receives anonymized structural context.

Monster names and identifying information must not be exposed to the model.

Source and target identifiers, pairing metadata, and evaluation references remain outside the anonymized model context.

The LLM should only receive Category 3 components that are explicitly eligible for LLM processing.

Category 1 and Category 2 must never be delegated to the LLM.

The existing ability output schema includes concepts such as:

- Ability name.
- Action type.
- Traits.
- Frequency.
- Requirements.
- Trigger.
- Effect.
- Saving throw.
- Balancing slots.
- Preserved function.
- Unmappable reason.

The current system uses placeholders for numerical parameters that require later PF2e balancing.

These placeholders must remain explicitly unresolved rather than being treated as finished numerical values.

### B. `cross-ontology-eval/`

This subsystem handles deterministic transformation, graph construction, validation, and comparison.

The architecture includes:

- Source extraction.
- Attribute classification.
- Category 1 mappings.
- Category 2 rules.
- Category 3 LLM bridge.
- Transformation merge.
- Canonical IR.
- Graph construction.
- Ontology validation.
- Graph alignment.
- Similarity calculation.
- Reporting.
- Pairing and provenance management.

Important existing modules include:

`monster_eval/source_extract.py`

Extracts source components and preserves provenance.

`monster_eval/classify.py`

Assigns transformation categories.

`monster_eval/llm_bridge.py`

Connects Category 3 components to the existing anonymized LLM pipeline.

`monster_eval/transform_merge.py`

Merges outputs from all categories.

`monster_eval/transform_contract.py`

Defines the transformation output contract.

Other relevant existing modules include:

- `ir.py`
- `graph.py`
- `alignment.py`
- `similarity.py`
- `ontology.py`
- `rules.py`
- `reporting.py`
- `pairing.py`
- `pipeline.py`
- `eval_attribute.py`
- `eval_ability.py`

The current integrated command is:

`monster-eval transform-and-evaluate`

It is intended to orchestrate the full process from source creature to transformed graph and reference comparison.

The receiving developer must inspect the actual CLI and documentation for its current arguments rather than assume an interface.

---

## 5. Current implementation status

The following work has already been reported as completed.

### 5.1 Source extraction and classification

Recent audit work fixed:

- Type field handling.
- Base Attack and Grapple decomposition.
- Duplicate list-value collapse.
- Unknown source fields being explicitly recorded as `unhandled_source_field`.
- Support for both `stat_block.list_fields` and direct list-valued `stat_block` structures.
- Source file resolution priority, preferring `dnd35_expanded` over `dnd35`.

The objective is that all extracted source components have an explicit disposition, with no silent omissions.

### 5.2 Category 1

Direct mappings have been implemented for a limited set of verified components.

The audit reports five direct transfers verified.

The exact rules and their limitations must be read from the audit and machine-readable mapping specification.

Do not assume all possible Category 1 attributes are covered merely because five transfers passed validation.

### 5.3 Category 2

Category 2 remains incomplete.

The latest audit reports:

- 4 rules implemented.
- 8 unresolved rules.
- 5 unimplemented rules.

The precise rule identifiers and statuses are recorded in:

`cross-ontology-eval/artifacts/pipeline_audit/cat2_rule_coverage_matrix.json`

Category 2 is one of the main outstanding tasks.

The required transformations include:

- HP.
- AC.
- Saving throws.
- Skills.
- Strike bonus.
- Damage.
- Reach.
- Defense values.
- Ability parameters.
- Attack channel.

The next step is to specify and obtain expert approval for the missing formulas before implementing them.

Do not introduce proposed formulas into production rules without approval.

### 5.4 Category 3

The LLM bridge has been integrated.

Recent fixes include:

- Corrected name masking through `_masking_name()`.
- A hard safety check for identifying information leakage.
- Restricted structural prompt context.
- Raw descriptions blanked in bridge and pipeline paths.
- Explicit skipped results when `llm_mode="off"`.
- Category 3 rows with `expects_llm=false` treated deterministically as unmappable or not applicable.

A mocked Category 3 run was completed with eight prompt calls.

The prompt boundary was verified.

However, a live Category 3 run has not yet been completed because the local Ollama endpoint was unavailable.

The LLM pipeline has previously been evaluated on a larger benchmark. Its semantic results were weak and its output validator rejected a substantial portion of generated results.

These previous results are diagnostic, not gold-standard accuracy measurements.

They must not be presented as proof that the LLM successfully reconstructs Category 3 mechanics.

### 5.5 Merge and graph construction

Recent work fixed:

- Duplicate speed statistic nodes.
- Materialization of size and alignment labels as PF2e traits.
- Preservation of graph provenance.

The combined representation is intended to contain Category 1, Category 2, and Category 3 outputs.

Unknown and unresolved values must remain explicitly represented.

Do not silently convert them into absent, default, or successful values.

### 5.6 Graph evaluation

The evaluation infrastructure supports:

- Canonical intermediate representation.
- Typed graph construction.
- Graph validation.
- Graph alignment.
- Node and relationship comparison.
- Attribute comparison.
- Structural and weighted semantic metrics.
- Provenance tracking.

The audit reports that source-addressable PF2e attributes are distinguished from PF2e-only reference nodes.

This is essential because the target statblock can contain attributes that were never represented in the D&D source.

Those attributes must not automatically count as failed transformations.

---

## 6. Pairing and ground-truth policy

D&D source creatures are paired with their PF2e reference counterparts using explicit identifiers from equivalence data.

Never infer pairings solely from creature names.

The distinction between source and target IDs must remain explicit:

- Source ID identifies the D&D 3.5 input.
- Target ID identifies the official PF2e reference.

The target ID may be available to the evaluation orchestration, but it must never enter the transformation-generation prompt.

### Pairing quality

Existing equivalence data includes human-reviewed and model-generated pairings.

These must remain distinguishable.

Do not treat LLM-generated equivalence decisions as human-verified ground truth.

Where the pairing is not human-confirmed, label the evidence accordingly.

### Gold reference policy

The official PF2e statblock is the reference target for evaluation.

It is not an input to the transformation process.

The transformed graph must be generated and frozen before the evaluator loads the target graph.

This separation is necessary to prevent target leakage.

The official PF2e reference must not be passed into:

- Category 1 mapping.
- Category 2 transformation.
- Category 3 prompts.
- LLM candidate selection.
- Transformation repair.

It may be loaded independently after generation for graph comparison.

---

## 7. Current audit and test evidence

The latest reported audit deliverable is:

`cross-ontology-eval/docs/PIPELINE_VALIDATION_AUDIT.md`

It is approximately 482 lines and contains:

1. Executive summary.
2. Audit methodology and scope.
3. Source extraction and classification coverage.
4. Category 1 mapping audit.
5. Category 2 rule-coverage matrix.
6. Category 3 anonymization and validation audit.
7. Merge and graph-materialization audit.
8. Graph-comparison methodology.
9. Test results and reproducibility.
10. Defects and fixes.
11. Remaining blockers.
12. Artifact references.
13. Expert summary.

The audit is backed by these artifacts:

- `artifacts/pipeline_audit/audit_summary.json`
- `artifacts/pipeline_audit/explicit_pair_dispositions.json`
- `artifacts/pipeline_audit/cat2_rule_coverage_matrix.json`
- `artifacts/pipeline_audit/source_coverage_scan.json`
- `artifacts/pipeline_audit/anonymization_audit.json`
- `artifacts/pipeline_audit/graph_provenance_audit.json`

The latest reported test status is:

**71 tests passing.**

Deterministic repeat runs produced matching IR and graph hashes.

A mocked Category 3 run completed eight prompt calls with the anonymization boundary passing.

These results demonstrate integration and reproducibility, not full transformation correctness.

The audit must be rechecked against the actual repository state before relying on these numbers.

---

## 8. Immediate next task: Category 2 rule specification

The next development task is to prepare a complete, expert-reviewable specification for Category 2.

Do not immediately implement the missing rules.

First inspect:

- `docs/PIPELINE_VALIDATION_AUDIT.md`
- `artifacts/pipeline_audit/cat2_rule_coverage_matrix.json`
- `config/attribute_mapping_spec_v1.json`
- `monster_eval/rules.py`
- `config/pf2e_rules_v1.json`
- Existing Category 2 tests.

Create:

`docs/CATEGORY2_RULE_SPECIFICATION.md`

and:

`artifacts/pipeline_audit/cat2_expert_decisions.json`

For every Category 2 mapping, document:

- Stable rule ID.
- D&D source meaning.
- PF2e target meaning.
- Required source inputs.
- Required contextual inputs.
- Proposed transformation formula.
- PF2e constraints.
- Missing-input behavior.
- Canonical IR output.
- Dependencies on other rules.
- Representative example.
- Open questions.
- Expert approval status.

Use these statuses:

- `implemented_verified`
- `proposed_for_expert_review`
- `requires_expert_decision`
- `insufficient_source_information`
- `not_applicable`

Separate established rules from proposed formulas.

Do not mark a rule verified just because it produces plausible results.

### Dependency analysis

Document dependencies such as:

- CR to PF2e level.
- Ability scores to modifiers.
- Ability modifiers to saves, skills, and attacks.
- Size and creature characteristics to statistics where the PF2e construction rules require them.
- Relationships between defensive statistics.

Identify missing information, circular dependencies, and ambiguous transformations.

### Expert decision cases

Where possible, use paired creatures to prepare concrete examples.

Show:

1. Original D&D source values.
2. Proposed PF2e result.
3. Transformation formula.
4. Assumptions.
5. Possible alternative interpretations.
6. The exact decision required from the PF2e expert.

The official PF2e reference can be used separately for evaluation, but must not be used to reverse-engineer a formula and then falsely present it as independently validated.

Do not modify production rules during this specification task.

---

## 9. Subsequent development roadmap

After Category 2 specification has been reviewed and approved, continue in the following order.

### Phase 1 — Implement approved Category 2 rules

For every approved rule:

- Implement the deterministic transformation.
- Use stable rule IDs.
- Preserve provenance.
- Validate input requirements.
- Define explicit missing-input behavior.
- Add unit tests.
- Add representative integration tests.
- Update rule versioning.
- Update coverage reporting.

Rules requiring expert decisions must remain unresolved until a decision is made.

### Phase 2 — Validate Category 1 and Category 2 independently

Before relying on the combined pipeline:

- Test direct mapping separately.
- Test each deterministic formula separately.
- Verify output semantics.
- Check boundary conditions.
- Check missing inputs.
- Verify deterministic results.
- Compare approved transformations against the intended PF2e semantics.

Do not assume that a passing schema or ontology validation establishes rules correctness.

### Phase 3 — Complete live Category 3 evaluation

When Ollama is available:

- Run the live LLM pipeline.
- Preserve the existing anonymization boundary.
- Record model and digest.
- Record prompt and schema versions.
- Preserve run IDs and source provenance.
- Validate all outputs.
- Measure validation failure rates.
- Measure unresolved and unmappable rates.
- Keep pending numerical placeholders separate from semantic failures.

Use the existing benchmark and its creature-level train/dev/test separation.

Do not use the target PF2e statblock as model context.

### Phase 4 — Validate integrated transformation

Run the complete transformation process:

D&D source
→ extraction
→ atomic component classification
→ Category 1 mapping
→ Category 2 rules
→ Category 3 LLM reconstruction
→ merge
→ canonical IR
→ generated PF2e ontology graph.

Check that:

- Every component has a disposition.
- No component is processed by the wrong category.
- No output is silently discarded.
- IDs and provenance are preserved.
- Unresolved components remain visible.
- Repeated deterministic runs produce matching hashes.
- LLM output variation is recorded rather than hidden.

### Phase 5 — Freeze output and compare against PF2e reference

After transformation generation is complete:

1. Freeze the combined transformed representation.
2. Construct the generated graph.
3. Independently load the official PF2e target.
4. Construct the target graph.
5. Validate both graphs.
6. Align comparable nodes and relationships.
7. Calculate evaluation metrics.
8. Generate per-creature and aggregate reports.

The reference graph must never influence the transformation output.

### Phase 6 — Full benchmark evaluation

Run the benchmark only after the transformation pipeline and evaluation methodology have been validated.

Use explicit pairing IDs.

Preserve pairing confidence and verification status.

Split benchmark data by creature rather than individual ability to avoid leakage between related cases.

Report results separately for:

- Category 1.
- Category 2.
- Category 3.
- Combined transformation.
- Unresolved components.
- Source-addressable target attributes.
- PF2e-only attributes.

Do not merge human-reviewed and model-generated pairings into one undifferentiated gold set.

### Phase 7 — Research analysis and final reporting

Produce a final research report answering:

1. How much of the source ontology can be transferred directly?
2. How much can be transformed deterministically?
3. How much requires semantic reconstruction?
4. Which source components are fundamentally unmappable?
5. How accurately does the combined pipeline reproduce the target PF2e ontology?
6. Which transformation category contributes the most errors?
7. How much of the remaining graph difference is caused by PF2e-only attributes?
8. How much of the remaining difference is caused by insufficient source information?
9. What are the limitations of LLM-based semantic reconstruction?

Keep technical validity, semantic correctness, and graph similarity as separate evaluation dimensions.

---

## 10. Required evaluation methodology

The following distinctions are mandatory.

### Transformation correctness

Does the generated PF2e attribute preserve the intended source function and comply with the target rules?

### Ontology validity

Is the generated representation structurally valid according to the encoded PF2e ontology and constraints?

### Graph similarity

How closely does the generated graph correspond to the official PF2e reference graph?

These are different measurements.

A graph can be structurally valid but semantically wrong.

A transformation can preserve the intended function but differ numerically from the official target.

A low graph score can be caused by missing source information rather than an incorrect transformation.

### Required metrics

At minimum, report:

- Node precision, recall, and F1.
- Relationship precision, recall, and F1.
- Attribute agreement.
- Structural agreement.
- Weighted semantic agreement.
- Source-addressable reference coverage.
- Unresolved transformation count and rate.
- Category-specific performance.
- PF2e-only reference node count.

Do not report only one overall score.

Explain how node and relationship alignment is performed.

Use canonical semantic identifiers and explicit ontology mappings where possible.

Do not treat fuzzy name matching as proof of equivalence.

Do not count unresolved transformations as incorrect transformations.

Do not count PF2e-only reference attributes as failed transformations when no source component could have generated them.

---

## 11. Important implementation and research constraints

These requirements apply throughout the project.

### No target leakage

The target PF2e reference is exclusively for evaluation.

It must not enter the generation pipeline.

### Explicit IDs

Use explicit source and target identifiers from pairing data.

Do not infer identity from names.

### Provenance preservation

Every generated attribute must be traceable to its source component and transformation process.

### No silent defaults

Unknown values must remain unknown.

Missing inputs must not be replaced by plausible defaults.

### No invented balancing numbers

The Category 3 LLM must not invent PF2e numerical balancing values.

Pending parameters must be explicitly represented.

### Category separation

Category 1 and Category 2 must not be delegated to the LLM.

Category 3 must not silently receive deterministic treatment unless the mapping specification explicitly permits it.

### No unsupported claims

A passing test suite does not establish semantic correctness.

A rule passing encoded constraints does not prove full PF2e rules correctness.

A model-generated pairing is not human-confirmed ground truth.

A similarity score is not a direct measure of mechanical equivalence.

### Versioning

Record and preserve:

- Mapping specification version.
- PF2e rules version.
- Transformation implementation version.
- Ontology schema version.
- LLM model and digest.
- Prompt version.
- Output schema version.
- Benchmark and pairing version.

---

## 12. Expected final project deliverables

The completed project should contain:

### A. Executable transformation pipeline

A reproducible command that takes a D&D source creature and explicit target reference ID, performs all three transformation categories, constructs the combined graph, and evaluates it.

### B. Transformation documentation

- Category classification specification.
- Category 1 mapping documentation.
- Category 2 approved rule documentation.
- Category 3 semantic reconstruction documentation.
- Provenance and unresolved-state documentation.

### C. Evaluation infrastructure

- Canonical IR.
- Graph construction.
- Ontology validation.
- Graph alignment.
- Similarity metrics.
- Per-creature reports.
- Aggregate benchmark reports.

### D. Benchmark evidence

- Explicit pairing manifest.
- Pairing confidence and review status.
- Train/dev/test split.
- Transformation runs.
- Validation results.
- Graph comparison results.
- Reproducibility information.

### E. Research report

A final report containing methodology, results, limitations, analysis, and conclusions.

The report must clearly separate experimentally measured results from expert judgments and model-generated diagnostic assessments.

---

## 13. Instructions to the receiving agent

Before changing code:

1. Inspect the repository and current branch.
2. Read the latest pipeline validation audit.
3. Inspect the actual implementation and tests.
4. Verify that the reported state matches the repository.
5. Identify any differences between this handover and the current implementation.
6. Report the current state and immediate blockers.

Do not rebuild existing subsystems.

Do not replace working modules with new implementations.

Do not change the research methodology without explaining the consequences.

Do not introduce unapproved PF2e rules.

Do not launch a full benchmark before the transformation and evaluation layers are ready.

Prefer small, additive, testable changes.

When a PF2e mechanical decision is needed, prepare a concrete decision case for the PF2e expert instead of guessing.

**Immediate assignment:** Complete the Category 2 rule specification and expert decision register. Do not implement proposed rules until they have been reviewed and approved.

The project is successful when it provides a reproducible, traceable, scientifically defensible comparison between the ontology graph produced by the hybrid D&D 3.5-to-PF2e transformation pipeline and the graph of the official PF2e reference creature.