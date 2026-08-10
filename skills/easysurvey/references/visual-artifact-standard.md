# Visual Artifact Standard

Use this reference for EasySurvey figures and tables.

## Decide Quantity From Argument Need

Do not fill the figure/table budget automatically. Choose visuals by rhetorical
job:

- Framework or taxonomy diagram
- PRISMA-style screening flow
- Mechanism pipeline or control-boundary diagram
- Literature cluster/evidence map
- Comparison table across systems, mechanisms, evidence, and limitations
- Benchmark/evaluation matrix
- Timeline only when historical sequence is part of the argument

## Figure Quality Bar

Reject figures that are only simple boxes, arrows, or decorative loops. A useful
survey figure should encode at least two of:

- Taxonomy axes
- Mechanism transitions
- Evidence classes
- System components and control boundaries
- Section-level synthesis
- Quantified screening counts
- Comparison dimensions
- Failure modes or risk propagation

Forbidden figure patterns:

- A three- or four-box left-to-right chain when the survey needs a taxonomy,
  matrix, control boundary, or multi-stage evidence argument.
- A closed loop with generic labels such as literature, hypothesis, execution,
  and review unless the figure also encodes audit checks, failure channels, or
  provenance requirements.
- Decorative node diagrams that repeat the section headings without adding a
  comparison, boundary, count, dependency, or failure mode.
- Figures whose caption is the only place where the argument appears. The
  visual marks themselves must carry the taxonomy or comparison.

For TikZ:

- Use `figure*` for dense survey diagrams when the template permits.
- Define styles at the top of the `tikzpicture`.
- Use consistent color families with semantic meaning, not decoration.
- Include labels, captions, and a paragraph in the text explaining how to read
  the figure.
- Keep line widths, text widths, and node spacing stable enough to compile.
- For matrix-style figures, keep row/column labels outside the data cells with
  enough clearance after resizing. Use consistent `minimum width`, `minimum
  height`, `text width`, and concise cell language so one verbose cell cannot
  distort the visual rhythm or cover adjacent labels.

## Table Quality Bar

Tables should support comparison, not merely list citations.

Preferred columns:

- System/paper
- Domain or task
- Mechanism or taxonomy position
- Evidence type
- Evaluation signal
- Limitation or risk
- Survey section role

Reject tables that only contain `Cluster`, `Function`, and `Evidence role`.
For a professional survey, each table should encode at least one hard judgment:
counts, claim boundaries, evidence strength, use limits, mechanism differences,
benchmark signals, or failure modes. If the table can be replaced by one
ordinary paragraph without losing information, do not include it.

Do not put citation inventories into manuscript prose or tables. Use the
screening database, citation-support map, and notes for per-reference audit
detail. The manuscript should synthesize what the grouped evidence means, where
it applies, and where it cannot support stronger claims.

## Planning Manifest

`figure_table_manifest.md` should record:

- ID and LaTeX label
- Type: figure, table, appendix figure, appendix table
- Target section/subsection
- Purpose in the argument and the manuscript claim it supports
- Data/evidence source, including extracted slide or Word image candidate ids
  when present
- Encoded dimensions, axes, or comparison fields
- How the reader should interpret the artifact
- Failure mode or claim boundary surfaced by the artifact
- Drafting dependency
- Status
- Reason for exclusion or appendix placement when over budget

## Material Evidence Map

`visual_evidence_map.md` is required for generated figures and tables. It is
not enough to say that an artifact is "based on the literature"; the visual
structure must be traceable to provided materials or material-derived alignment
artifacts. Record one row per retained artifact:

- Artifact label
- Material source: slide/PPT range, Word image candidate id, transcript
  segment, `literatures.md` section, `extracted_images` candidate id,
  `source_alignment_matrix.csv` row family, paper note, or claim-evidence entry
  grounded in those materials
- Evidence from materials: the concrete source signal that shaped the artifact
- Design implication: why the figure/table uses this representation, axes,
  grouping, rows, or comparison fields
- Review status: approved, revised, excluded, or appendix

Reject artifacts with generic evidence rows, missing material sources, or
unapproved review status. If the source material only supports storyline or
author emphasis, say so and keep external scientific claims grounded in the
screened literature.

## Extracted Material Visual Candidates

When slide/PPT/PDF materials are large, use the cached
`extracted_images/extraction_manifest.json`, `candidates.csv`, and
`quality_report.json` produced by the image-extraction stage. Treat
`candidates.csv` as the small final visual inventory, capped at 6 by default,
not as permission to paste or consume every slide-window candidate. Use only
candidates with a PASS quality result.

Use each candidate's `preferred_manuscript_format` and
`manuscript_source_paths` as the downstream source of truth. PNGs under
`extracted_images/recreated/` are preview/fallback assets for TikZ/table
candidates, but they are the manuscript source for complete direct crops and
image-only redraws. Use `source_crops/` to audit the source material and verify
that complete axes, labels, and endpoints were preserved when a direct crop is
selected.

- `author_composed`: preserve dense user-created figures as complete original
  crops when redrawing would lose labels, dates, or relationships; compact-redraw
  simple workflow/taxonomy diagrams without slide titles, subtitles, comments,
  or footers.
- `split_tikz`: one selected source visual has multiple separable arguments.
  Treat each emitted TikZ source as a distinct usable figure candidate while
  retaining the shared source candidate id/page; use PNGs only as previews.
- `latex_table`: the source visual is primarily tabular. Treat the artifact as a
  table in the manifest and cite/input the retained source under `tables/`.
- `split_tikz_table`: the selected source visual contains both a conceptual
  diagram and a comparison table. Plan these as separate figure/table artifacts,
  retaining both the `tikz/` and `tables/` source paths.
- `tikz_redraw`: use the `.tex` source under `tikz/` for drafting; the PNG under
  `recreated/` is for preview, QA, and fallback only.
- `mixed_author_synthesis`: keep the author's structure or synthesis, but
  remove or abstract borrowed screenshots and paper panels.
- `borrowed_paper_figure`: do not directly reuse; cite the underlying paper and
  express the point in prose, a table, or a newly drawn high-level comparison.
- `decorative_or_transition`: exclude unless it carries a specific survey
  argument.

When a rich `material.docx` is supplied, material intake extracts embedded
images into `extracted_images/docx/` and writes
`extracted_images/docx_visual_manifest.json`. These records normally have
`SOURCE_ONLY` status: they prove that the user supplied a visual concept, but
they are not automatically manuscript-ready. Use them to reconstruct a cleaner
TikZ figure, LaTeX table, or rights-safe summary visual. Direct reuse of the
bitmap requires a specific visual-evidence row explaining why the crop is
complete, legible, source-owned or otherwise safe to reuse, and better than a
redraw.

## Reconstruction Loop

Every source-image reconstruction must pass this loop before it is marked
approved:

1. Decide source usability. Mark the candidate as `retain_core_visual`,
   `retain_as_table`, `retain_as_appendix`, `direct_image_allowed`, or
   `exclude`. Do not let a semantically rich source image disappear into a
   generic figure without recording why the original axes, groupings, or visual
   metaphor were not preserved.
2. Choose the reconstruction plan. Use LaTeX tables for matrices; use TikZ or
   vector redraws for structured text, arrows, control boundaries, coordinate
   maps, timelines, and axis-based figures; use image generation or image
   editing only for pictorial redraws or visual summaries where exact generated
   text is not the primary information channel. If generated imagery contains
   text, inspect it manually before use and prefer editable labels when any text
   is uncertain.
3. Reconstruct and store both source evidence and output paths. Record the
   source candidate id, strategy, prompt when applicable, generated asset path,
   editable source path, manuscript source path, and any preview path in
   `visual_reconstruction_manifest.json`.
4. Render before manuscript use. Compile or otherwise render each reconstructed
   figure/table as a standalone preview when practical, and render the affected
   manuscript page immediately after insertion. Create a figure/table crop or
   contact sheet from the rendered page so the review is based on the final PDF
   placement, not only on source `.tex` or standalone previews. Inspect for
   overlapping blocks, reversed arrows, text crossing connector lines, clipped
   axes, unreadable labels, inconsistent cell widths, bad automatic hyphenation,
   and excessive shrinkage.
5. Check manuscript placement. A section should normally begin with explanatory
   prose, not a table or figure, unless the template or argument explicitly
   requires a leading visual. Move large tables away from the first body page
   when they interrupt the opening narrative.
6. Iterate until the review log approves the rendered artifact. The final
   approval must cite the rendered page and the focused crop/contact-sheet path,
   not only the source file. When a defect is found in the crop, revise the
   source and rerender before marking `post_render_visual_review` as passing.

## Review Loop

Review visual artifacts before drafting and again after drafting. The
artifact-review pass must inspect the section outline, claim-evidence matrix,
paragraph map, figure/table manifest, and visual evidence map together. Approval
requires:

- The artifact answers a real survey claim.
- The representation is richer than a simple box chain or decorative loop.
- The visual/table design is justified by provided-material evidence.
- The caption and surrounding prose explain how to read it.
- Failure modes, evidence limits, or comparison boundaries are visible.
- The final verdict is grounded in rendered PDF evidence: affected page PNGs,
  focused crops or contact sheets, and an explicit pass/revise decision for
  size, label clearance, connector routing, arrow semantics, and table width.
