# Professional Survey Standard

Use this reference when building structure, drafting, reviewing, or auditing an
EasySurvey literature review.

## Manuscript Voice

- The manuscript is a professional academic survey. It must not mention
  EasySurvey, tests, smoke tests, generated artifacts, command stages, or the
  mechanics of the workflow.
- Workshop materials can shape scope and emphasis, but the prose should focus
  on the research domain. Use phrases such as "This survey reviews..." rather
  than "This workshop expands..." or "This EasySurvey test...".
- A transcript can support statements about author priorities or motivation. It
  cannot support external scientific claims.
- When user materials already include a section outline, treat that outline as
  the default survey spine. Translate it into a journal-style hierarchy instead
  of replacing it with a generic methodology-first structure.
- Keep the voice specific and researcher-like: prefer concrete mechanism,
  evidence, and limitation statements over generic workflow narration or
  paragraph padding.

## Structure Baseline

For a full survey, require a section/subsection hierarchy.

Recommended shape when no user outline is supplied:

1. Introduction
   - Motivation and domain transition
   - Scope and review questions
   - Contributions and survey organization
2. Background and Scope
   - Conceptual boundary
   - Domain lineage and motivating cases
   - Scope boundaries and evidence emphasis
3. Taxonomy or Framework
   - Organizing axes
   - Mechanism families
   - Boundary cases
4. Literature Synthesis
   - One subsection per major cluster
   - Representative systems and mechanism comparison
   - Limitations and conflicting evidence
5. Evaluation and Benchmarks
   - Existing evaluation regimes
   - What current benchmarks miss
   - Required metrics for the survey topic
6. Human, Safety, or Deployment Concerns
   - Collaboration modes
   - Risks and oversight
   - Practice evidence when relevant
7. Open Problems and Future Directions
   - Unresolved mechanism questions
   - Evaluation gaps
   - Infrastructure or community implications
8. Conclusion

When a supplied outline is present, preserve its major domain sections. Add
Introduction and Conclusion if absent, and move search/screening/provenance
details into artifacts unless the target review type explicitly requires a
methods section.

Do not print an `Article type` line under the author block unless the user or
target template explicitly requires it. Write the final conclusion as a
top-level `\section{Conclusion}`. Do not insert a `Declarations` section before
references in the generated PDF unless a target template requires declarations
inside the manuscript body.

## Artifact Depth

`review_structure.md` should include:

- Core logic or survey spine
- Working title and title provenance
- Author stance
- Contribution claims
- Review questions
- Scope boundaries and exclusions
- Section-by-section plan with subsections and page allocation
- Seed-reference policy
- Evidence and reading plan
- Expected figures/tables

`claim_evidence_matrix.md` should separate:

- Literature evidence
- Workshop/source-material evidence
- Author stance
- Conflicting or limiting evidence
- Evidence risk
- Drafting instruction

`prose_plan_paragraph_map.md` should identify paragraph roles such as
motivation, transition, taxonomy definition, mechanism comparison, limitation,
evaluation critique, and future direction.

For full survey drafts, the Introduction should be consolidated into 5-7
substantive paragraphs. Combine adjacent one-role paragraphs rather than
emitting a long sparse sequence of motivation, scope, stance, title, and
transition fragments.

## Quality Gate

Reject a draft when it:

- Announces itself as a workflow test or generated artifact
- Prints review-construction, screening, or source-alignment mechanics as a
  standalone section when the requested product is a narrative or conceptual
  survey
- Over-centers the workshop instead of the research content
- Ignores a user-supplied outline without a clear scholarly reason
- Has only flat top-level sections in a full-length survey
- Repeats generic paragraphs across sections
- Cites references that have not been screened and understood
- Uses figures or tables that do not encode real survey information
