---
name: easysurvey
description: End-to-end EasySurvey workflow for professional academic literature reviews from a free-form materials directory. Use when the user invokes `$easysurvey`, asks to run EasySurvey in Codex or oh-my-codex/OMX, or wants survey structure, PRISMA-style screening, literature search, reference understanding, figure/table planning, drafting, review iteration, and audit from workshop materials, transcripts, slides, PDFs, notes, templates, or seed reference lists.
---

# EasySurvey

Use this as the Codex/OMX entry point for `$easysurvey ...`.

## Command Shape

```text
$easysurvey <materials_dir> [--title "..."] [--pages N] [--min-refs N]
  [--max-refs N] [--max-figures N] [--max-tables N]
  [--review-type auto|conceptual_survey|scoping_review|systematic_review|narrative_review]
  [--out <workspace_dir>] [--stage structure|protocol|search|screen|align|synthesize|extract-images|artifacts|artifact-review|draft|review|audit|all]
```

All parameters except `materials_dir` are optional. Default `--stage` to `all`
and use low defaults when the user omits budget parameters. The materials
directory may be a single-file source bundle such as `material.docx`; intake
must extract its outline, prose, reference section, tables, and embedded image
candidates into the workspace.

## Workflow

1. Run `scripts/init_workspace.py <materials_dir>` with the requested options.
2. Read `manifest.json`, `budget.json`, `artifacts/review_structure.md`, and
   `artifacts/reference_understanding_plan.md`; also read
   `artifacts/user_reference_seeds.md` when present.
3. Execute stages in order:
   - `easysurvey-material-intake`
   - `easysurvey-review-structure`
   - artifact review pass: append structure checks to
     `artifacts/artifact_review_log.md`
   - `easysurvey-prisma-protocol`
   - `easysurvey-literature-search`
   - `easysurvey-screening-database`
   - `easysurvey-source-alignment`
   - `easysurvey-evidence-synthesis`
  - `easysurvey-image-extraction` when slide/PPT/PDF materials are present and
    `extracted_images/extraction_manifest.json` is missing or stale; embedded
    Word-document visuals are extracted during intake into
    `extracted_images/docx/` and `extracted_images/docx_visual_manifest.json`
   - Word visual reconstruction gate: inspect
     `artifacts/source_materials/<document>/visual_reconstruction_plan.md` and
     `visual_reconstruction_manifest.json`; for every retained Word-derived
     artifact, record usability, reconstruction strategy, output path,
     manuscript source path, and post-render review status
   - `easysurvey-figure-table-planning`
   - artifact review pass: append evidence, paragraph-map, figure/table, and
     `visual_evidence_map.md` checks to `artifacts/artifact_review_log.md`
   - `easysurvey-latex-template`
   - `easysurvey-drafting`
   - `easysurvey-review-iteration`
   - artifact review pass: confirm all generated figures/tables still have
     approved provided-material evidence after drafting
   - `easysurvey-audit`
4. Stop after the requested stage. For `all`, continue through strict audit.

## Required Professional Standard

Before structure, drafting, review, or audit, read
`references/professional-survey-standard.md`. Before search/screening, read
`references/reference-understanding.md`. Before figure/table planning, read
`references/visual-artifact-standard.md`.

## Non-Negotiable Rules

- Write the final manuscript as a literature survey, not as an EasySurvey test,
  workshop report, generated-output demo, or pipeline narrative.
- Use workshop slides/transcripts as framing and author-context evidence only.
  Literature claims need literature evidence.
- Preserve user-supplied references first. Expand only to satisfy budget and
  coverage gaps.
- Treat references extracted from a rich `material.docx` `Reference` section as
  user-supplied seed literature. Read the normalized Word bundle under
  `artifacts/source_materials/<document>/` before revising the supplied outline
  or visual plan.
- Align presentation slides, transcripts/meeting notes, and user literature
  lists before drafting. Use slides/transcripts as author-context and storyline
  evidence, then combine that user understanding with abstracts or full text.
- Extract slide visual candidates into `extracted_images/` once before
  figure/table planning. The extraction stage emits a small final set capped at
  6 usable visual assets by default, not whole PPT slide pages. Use the recorded
  `asset_strategy`: preserve dense author-created figures as complete crops when
  redrawing loses information, and compact-redraw simple diagrams without slide
  titles/comments. Emit LaTeX tables for row/column taxonomy or comparison
  content, split hybrid visuals into figure-plus-table assets when that avoids
  crowding, and choose the reconstruction medium from the artifact's job:
  LaTeX tables for matrix/table content, TikZ or other vector sources for
  text-heavy structured diagrams, and image-generation or image-editing only
  for visual concepts, pictorial summaries, or source-based redrawing where
  exact text placement is not the primary payload. Record the prompt,
  reference source, generated asset path, and post-render review status when an
  image-generation strategy is used. During drafting, use raw `tikz/*.tex`,
  vector, and `tables/*.tex` paths from `manuscript_source_paths` for
  structured strategies; PNGs are previews or fallbacks unless the strategy is a
  direct crop, generated visual, or image-only redraw. Use only assets with a
  PASS result in `quality_report.json`. During ordinary
  regeneration, reuse the cache unless the source deck hash or extraction
  settings changed.
- For single-file Word sources, material intake writes
  `artifacts/source_materials/<document>/material.md`,
  `artifacts/source_materials/<document>/references.md`,
  `artifacts/source_materials/<document>/image_manifest.json`, and
  `extracted_images/docx_visual_manifest.json`, plus
  `artifacts/source_materials/<document>/visual_reconstruction_plan.md` and
  `visual_reconstruction_manifest.json`. Treat embedded images as source
  candidates only. Before drafting, decide whether each retained candidate is
  excluded, appendix-only, direct image with English replacement, generated
  image/edit, LaTeX table, or TikZ/vector redraw. Use image generation only
  when the output can be visually verified without relying on exact generated
  text; otherwise prefer editable vector/table sources. Store reconstructed
  artifacts under
  `extracted_images/docx/<document>/reconstructed/` or the manuscript LaTeX
  figure/table directory, and record those paths in the reconstruction manifest.
- Understand included references through full text when possible, or through
  reliable online metadata/abstract/project pages when full text is unavailable.
- For non-core records, abstract plus user-material understanding can be enough
  when the claim boundary is conservative. Core references that carry the
  survey's taxonomy, framework, or central argument need targeted full-text
  reading or an explicit unresolved-reading note.
- Use professional section/subsection hierarchy for full reviews; do not ship a
  flat stream of top-level sections.
- Generate figures and tables only when they carry the argument. Avoid simple
  decorative loops or boxes that do not encode taxonomy, screening, comparison,
  evidence, or workflow detail.
- Do not generate a figure or table until `artifacts/visual_evidence_map.md`
  records provided-material evidence for its structure and representation. The
  evidence must come from user materials or material-derived artifacts such as
  slides/PPT, extracted Word images, `extracted_images`, transcripts,
  `literatures.md`, `source_alignment_matrix.csv`, paper notes, or the
  claim-evidence matrix.
- Do not claim a generated PDF is visually ready until affected pages have been
  rendered to PNG and reviewed for overlap, clipping, unreadable labels,
  undersized title-page art, narrow tables, and source-image reconstruction
  traceability. For reconstructed source images, also save focused crops or
  contact sheets from the rendered PDF page and review them for label/block
  overlap, arrows crossing text, reversed or ambiguous connector semantics,
  inconsistent block widths, and excessive shrinkage. Iterate visual fixes until
  the review log records the rendered-page and crop evidence that passed.
- Treat review as a loop, not a final stage. Update
  `artifacts/artifact_review_log.md` after structure planning, after evidence
  synthesis and figure/table planning, and after drafting. The log must cover
  structure outlines, evidence, figures, tables, and revision actions.
- Run `scripts/verify_workspace.py <workspace> --strict` before claiming a full
  survey passes.
