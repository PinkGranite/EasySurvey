---
name: easysurvey-figure-table-planning
description: Plan EasySurvey figures and tables under budget caps, including TikZ conceptual figures, PRISMA-style flow diagrams, comparison tables, taxonomy tables, and evidence manifests.
---

# EasySurvey Figure/Table Planning

## Inputs

- review structure
- claim-evidence matrix
- budget
- template profile when present
- `artifacts/source_materials/<document>/visual_reconstruction_manifest.json`
  and `visual_reconstruction_plan.md` when rich Word source images are present
- `extracted_images/extraction_manifest.json` and `candidates.csv` when slide
  materials are present
- `extracted_images/docx_visual_manifest.json` and
  `artifacts/source_materials/<document>/image_manifest.json` when rich Word
  documents are present

## Output

Update:

- `.easysurvey/artifacts/figure_table_manifest.md`
- `.easysurvey/artifacts/visual_evidence_map.md`
- `.easysurvey/artifacts/artifact_review_log.md`

## Requirements

- Respect `max_figures` and `max_tables` for main text.
- Mark overflow as appendix or supplemental.
- Choose the artifact medium deliberately. Prefer LaTeX tables for source
  matrices and curriculum/comparison content; prefer TikZ/vector sources for
  text-heavy structured diagrams that need exact labels, line routing, and
  editable geometry; use image generation or image editing for pictorial
  concepts, visual summaries, or source-based redraws where exact generated
  text is not the primary information channel. If image generation is used,
  store the prompt, reference image/source candidate, generated output path,
  manuscript path, and post-render visual review status in the reconstruction
  manifest.
- Every figure/table needs a stable label, caption, target section, purpose, and
  evidence/provenance note.
- Every retained figure/table needs a row in `visual_evidence_map.md` with:
  artifact label, provided-material source, evidence from the materials, design
  implication, and approved review status.
- For Word-derived visuals, every retained figure/table also needs a
  reconstruction-manifest entry with source candidate id, usability decision,
  reconstruction strategy, stored output path, manuscript source path, and
  rendered-page visual review status.
- The provided-material source must be traceable to the user's materials or
  material-derived artifacts: slide/PPT evidence, transcript evidence,
  extracted Word images, `extracted_images`, `literatures.md`,
  `source_alignment_matrix.csv`, paper notes, or claim-evidence matrix entries
  grounded in those materials.
- When extracted slide candidates exist, cite the candidate id/page in the
  manifest and visual evidence map. Follow each candidate's `asset_strategy`:
  `direct_original_crop` may be used as the final asset only for dense
  author-created figures; `compact_redraw` should keep only the core diagram;
  `english_redraw` should translate/rewrite labels; `latex_table` should be
  planned as a table and cite its `tables/*.tex` source; `split_tikz` may
  provide multiple usable assets for one selected source visual;
  `split_tikz_table` should be planned as a figure plus a table; `tikz_redraw`
  should preserve and cite the `.tex` source path when available. Prefer the
  raw paths in `manuscript_source_paths` over PNG previews for all TikZ/table
  strategies. Use
  `mixed_author_synthesis` candidates only for structure, and do not directly
  reuse `borrowed_paper_figure` candidates.
- Use only candidates with a PASS result in
  `extracted_images/quality_report.json`. A failed or missing quality gate means
  the image extraction stage needs to be refreshed before figure planning.
- Use only the small final candidate set from `extracted_images/candidates.csv`
  by default. Do not try to consume every slide-window candidate from a large
  deck.
- For Word-document image candidates with `SOURCE_ONLY` status, use the source
  image as evidence for a reconstructed figure/table plan. Directly reuse the
  extracted bitmap only when it is complete, legible, rights-safe within the
  user-provided material, and explicitly approved in `visual_evidence_map.md`.
- Preserve strong source-image organization when it carries the argument. For
  example, a coordinate-axis benchmark map should remain a coordinate-axis
  figure, and a dual-center mechanism visual should remain a dual-center
  mechanism visual unless the manifest records a specific reason to replace the
  structure with a matrix or prose.
- Use visuals to advance the survey argument, not decorate it.
- Reject simple closed-loop drawings when the topic requires richer visual
  structure. Prefer framework diagrams, PRISMA flows with real counts,
  mechanism/control-boundary diagrams, comparison matrices, evidence maps, and
  benchmark tables.
- For dense TikZ matrices or layered architectures, plan label clearance and
  cell geometry before drafting. Row labels must sit outside the cell grid with
  visible margin, cell text should be shortened to fit consistent dimensions,
  and separators should not cross labels or text.
- For source images that are row/column matrices or curriculum tables, prefer a
  LaTeX `tabularx` table over a screenshot crop. Use the full text width and
  explicit column proportions so the table does not collapse into a narrow
  natural-width block.
- For source images with strong visual structure but non-English labels, prefer
  TikZ/vector reconstruction when the labels are part of the argument. Use
  image generation only for non-text-heavy pictorial redraws, or combine a
  generated background with editable LaTeX/TikZ labels so the final manuscript
  has controllable text.
- Render-review every retained artifact before marking it approved. Prefer a
  standalone figure/table preview for TikZ, vector, generated-image, or table
  assets; at minimum, render the affected manuscript page and inspect for
  overlapping blocks, reversed arrows, text crossed by connector lines, clipped
  axes, inconsistent cell or block widths, bad hyphenation, and unreadable
  shrinkage. Save the affected page PNG plus a focused crop/contact sheet from
  the final PDF placement before approving Word-derived or source-image
  reconstructions.
- Decide the number of visuals from the argument; do not automatically consume
  the figure/table budget.

## Generation Logic

Before creating any visual artifact, answer these questions in the manifest:

- What claim would become weaker if this artifact were removed?
- What dimensions, axes, stages, counts, or comparison fields does it encode?
- Which evidence source populates it: screening database, source-alignment
  matrix, claim-evidence matrix, workshop transcript, or author-supplied notes?
- Which exact provided-material signal justifies its structure: slide range,
  Word image candidate id, extracted-image candidate id, transcript segment,
  `literatures.md` section, source-alignment row, or paper note?
- Why is this better as a figure/table than as prose?
- What failure mode, limitation, or claim boundary does it expose?
- How will the manuscript explain how to read it?

Reject the artifact when these answers are generic. Do not generate a
three/four-box arrow chain, decorative loop, or cluster/function table as a
default fallback. For full-length professional surveys, prefer at least one
multi-axis taxonomy or framework figure and one table that connects mechanisms
to evidence requirements and limits.

After planning, append an artifact-review pass to
`artifact_review_log.md`. The pass must review `figure_table_manifest.md` and
`visual_evidence_map.md`, explicitly name figures and tables separately, and
record whether each artifact is approved, revised, excluded, or moved to an
appendix.

After drafting, render affected PDF pages and append a second visual-review
pass. Approval requires that title-page illustrations are sized appropriately,
figure labels do not overlap blocks/arrows, tables use the available page width
when needed, connector lines do not cross label text, arrows encode the intended
flow, repeated blocks have consistent dimensions, and every Word-derived visual
has a visible evidence chain from source candidate to reconstructed output to
manuscript use. The pass should name the rendered page and crop/contact-sheet
artifact used for approval.

Also check manuscript placement during this pass. The first body page should not
begin with a table or figure unless there is a deliberate template reason; move
large reference-landscape or corpus tables to the section where the prose first
uses them. References should start on a new page when the target template
expects a clean bibliography boundary.

## Manuscript Boundary

Do not use manuscript prose to print a category-by-category list of references.
Grouped citations belong inside synthesis paragraphs. Per-reference audit detail
belongs in `screening_database.csv`, `citation_support_map.md`,
`source_alignment_matrix.csv`, and paper notes.
