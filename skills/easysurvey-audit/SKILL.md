---
name: easysurvey-audit
description: Verify an EasySurvey workspace for required artifacts, budget consistency, citation and label integrity, template profile presence, and LaTeX output readiness.
---

# EasySurvey Audit

## Workflow

1. Run `scripts/verify_workspace.py <workspace>`.
2. Read `.easysurvey/audit_report.md`.
3. Fix issues when possible.
4. Re-run verification before reporting success.

Use `--strict` for full workflow completion. Use `--submission-ready` when the
claim is stronger: the draft should be plausible as a professional-journal
candidate rather than only a complete EasySurvey artifact. Use
`--publication-ready` when the claim is content-quality readiness: the draft
must show source alignment across user materials, abstract/user-understanding
coverage for ordinary references, and targeted full-text/deep-reading evidence
for core references. Use
`--final-submit-ready` only when the stronger claim is that the package can be
sent to a journal without anonymous author metadata or author-owned declaration
placeholders.

## Checks

- manifest and budget exist
- required artifacts exist
- synthesized title exists when user did not provide one
- reference budget is not contradicted by the screening database
- LaTeX citations resolve against `references.bib`
- expected labels are defined and referenced when figures/tables exist
- template profile exists when a template is detected
- strict mode rejects manuscript prose that describes the output as an
  EasySurvey test, generated artifact, or smoke test
- strict mode checks full-length surveys for adequate LaTeX structure
- strict mode requires review iteration evidence for breadth, structure, depth,
  evidence, reference understanding, visuals, and revision actions
- strict/submission/publication modes require `artifact_review_log.md` with at
  least two artifact-review passes over structure outlines, evidence, figures,
  tables, and revision actions
- strict/submission/publication modes require `visual_evidence_map.md`; every
  generated figure/table label must have approved provided-material evidence and
  a substantive design implication
- submission-ready mode rejects placeholder references, uncited bibliography
  padding, repeated long paragraphs, excessive sectioning, weak reference
  metadata, and missing active-search provenance
- submission-ready mode expects most included records to reach abstract- or
  full-text-verified understanding depth, not only metadata-level resolution
- submission-ready mode checks journal-style title/author front matter,
  keywords, and `submission_metadata.json`; author-owned declaration metadata
  may remain as warnings until the submitting author supplies confirmed values
- submission-ready mode also checks citation-support evidence: each included
  reference needs a supported claim, claim boundary, manuscript-use section, and
  understanding-note headings for supported use and claim boundary
- for larger corpora, submission-ready mode rejects citation-support maps where
  too many included references reuse the same generic claim or boundary
- publication-ready mode requires `source_alignment_matrix.csv`,
  `source_alignment_matrix.md`, and `core_reference_reading_plan.md`
- publication-ready mode checks that included references are aligned to user
  materials, paper notes include source/user-understanding sections, and core
  references have targeted full-text/deep-reading evidence
- final-submit-ready mode promotes those author-owned declaration warnings to
  errors and rejects anonymous author metadata
