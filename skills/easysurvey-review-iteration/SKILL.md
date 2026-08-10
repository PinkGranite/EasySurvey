---
name: easysurvey-review-iteration
description: Review and iterate an EasySurvey literature review draft for breadth, depth, evidence quality, structure, and revision actions. Use before claiming a survey is qualified or before full-length final testing.
---

# EasySurvey Review Iteration

## Inputs

- compiled PDF or LaTeX draft
- screening database
- claim-evidence matrix
- paragraph map
- figure/table manifest
- visual evidence map
- artifact review log

## Output

Append to:

- `.easysurvey/artifacts/review_iteration_log.md`
- `.easysurvey/artifacts/artifact_review_log.md`

## Required Sections Per Iteration

- Breadth: coverage across topic families, missing subfields, reference count.
- Structure: section/subsection hierarchy, transitions, page allocation.
- Depth: mechanism-level synthesis, comparison quality, limitation analysis,
  non-repetitive paragraphs.
- Evidence: citation support, weak/disputed claims, workshop-vs-literature separation.
- Reference understanding: whether included/user-seed references have notes and
  whether citations are supported by those notes.
- Visuals: whether each figure/table carries taxonomy, evidence, comparison, or
  workflow information at professional quality.
- Visual evidence: whether each generated figure/table has approved evidence in
  `visual_evidence_map.md` and whether that evidence stems from provided
  materials, not generic agent intuition.
- Revision actions: concrete changes applied or still required.

Strict verification expects at least two iterations before a full survey is
reported as passing.

Reject any draft that describes itself as an EasySurvey test, over-centers the
workshop mechanics, uses a flat top-level-only structure for a full survey, or
ships simplistic figures when richer taxonomy/comparison visuals are needed.

Artifact-review passes are required before the final audit. Review
`review_structure.md`, `claim_evidence_matrix.md`,
`prose_plan_paragraph_map.md`, `figure_table_manifest.md`, and
`visual_evidence_map.md`; name structure outlines, figures, tables, evidence,
and revision actions explicitly. A figure/table is not approved unless its
representation can be justified from the supplied slide/PPT, transcript,
literature list, source-alignment matrix, or paper notes.
