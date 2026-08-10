---
name: easysurvey-image-extraction
description: Extract and cache slide/PPT visual candidates for EasySurvey before survey generation, using deterministic local tools and part-boundary heuristics. Word-document source images are extracted during material intake and may be used as reconstruction candidates.
---

# EasySurvey Image Extraction

Use this when the user asks to extract images or visual candidates from
presentation/PPT/PDF materials, or before figure/table planning when slide
materials are present and no valid `extracted_images` cache exists. For
single-file Word inputs, material intake already extracts embedded images into
`extracted_images/docx/` and records them in
`extracted_images/docx_visual_manifest.json`.

## Inputs

- materials directory or EasySurvey workspace
- slide/PPT/PDF materials listed in the manifest or discovered in the materials
  directory
- optional Word-document visual candidates already emitted by material intake

## Output

Create or reuse:

- `.easysurvey/extracted_images/extraction_manifest.json`
- `.easysurvey/extracted_images/candidates.csv`
- `.easysurvey/extracted_images/index.md`
- `.easysurvey/extracted_images/quality_report.json`
- `.easysurvey/extracted_images/recreated/*.png`
- `.easysurvey/extracted_images/source_crops/*.png`
- `.easysurvey/extracted_images/tikz/*.tex` when TikZ-backed figures are emitted
- `.easysurvey/extracted_images/tables/*.tex` when LaTeX table assets are emitted
- `.easysurvey/extracted_images/prompts/*.md`
- `.easysurvey/extracted_images/docx_visual_manifest.json` when rich Word
  sources were present

## Workflow

1. Run:

   ```bash
   python scripts/extract_slide_images.py <materials_dir_or_workspace>
   ```

   Use `--force` only when the user asks to refresh extraction or when the
   manifest reports stale source hashes/settings.

2. Read `extracted_images/extraction_manifest.json` and
   `extracted_images/quality_report.json`.
3. Inspect `candidates.csv` or `index.md` for the selected usable assets and
   their `asset_strategy`, `preferred_manuscript_format`, and
   `manuscript_source_paths`.
4. During later figure/table planning, promote only approved candidates into
   `figure_table_manifest.md` and `visual_evidence_map.md`.

## Rules

- Extraction is separate from generation. Do not draft or compile a survey in
  this stage.
- Cache by source deck hash and extraction settings; do not re-extract during
  ordinary regeneration.
- Emit at most 6 final visual candidates by default. The extractor may inspect a
  larger candidate pool internally, but `candidates.csv` should contain only the
  most important survey-aligned visual assets.
- Use part-boundary heuristics to avoid rendering every slide: deck openings,
  part starts, part ends, and subpart/summary pages.
- The PNG under `recreated/` is always available for preview and visual QA.
  It is the manuscript source only for `direct_original_crop`, image-model
  redraws, or other non-code image assets. For TikZ and LaTeX-table strategies,
  the manuscript source is the raw `.tex` listed in `manuscript_source_paths`.
- Use `direct_original_crop` for dense author-created visuals such as detailed
  timelines where redrawing would lose labels, dates, or relationships. The crop
  must include all axes, labels, and endpoints.
- Use `compact_redraw` for simple process/workflow diagrams. Remove slide title,
  subtitle, comments, footers, and other presentation chrome; keep only the core
  visual information.
- Use `latex_table` when the selected source is primarily a taxonomy,
  comparison matrix, or row/column table. Store the reusable table source in
  `tables/*.tex`; the PNG under `recreated/` is only a preview for planning and
  quality checks.
- Use `english_redraw` when the source contains Chinese labels or presentation
  wording that should be translated/rephrased for an English survey.
- Use `split_tikz` when one selected source visual contains multiple separable
  visual arguments. Emit multiple usable assets and record all paths in the
  manifest/index; do not force distinct arguments into one crowded image.
- Use `split_tikz_table` when a selected slide combines a conceptual diagram
  and a comparison table. Emit a focused TikZ visual plus a separate LaTeX table
  source, and record both source paths in the manifest/index.
- Use `tikz_redraw` for clear structured diagrams, flows, tables, timelines, or
  logic figures when local TeX is available. Keep the `.tex` source in
  `extracted_images/tikz/` and render the PNG under `recreated/` only as a
  preview/fallback.
- Decide the representation before recreating:
  1. If the content is mostly rows/columns, create a LaTeX table.
  2. If it is a dense author-created visual where redrawing loses evidence, use
     a complete direct crop.
  3. If it is a structured diagram that can be expressed with shapes, arrows, or
     aligned labels, prefer TikZ.
  4. Use image-model regeneration only for visuals that cannot be cleanly
     represented as a crop, TikZ figure, or LaTeX table.
- Downstream drafting should use `\input{...}` for paths under `tikz/` or
  `tables/`. Use `\includegraphics` on `recreated/*.png` only when the preferred
  manuscript format is a PNG crop/redraw or the target template cannot accept
  TikZ/table source.
- Source crops are retained to audit the source visual and cropping decision.
- The extraction stage must enforce the image quality gate before success:
  selected final assets need readable dimensions, nonblank content, a
  figure-only canvas for generated/redrawn assets, bounded outer whitespace,
  complete direct-crop preservation when applicable, and a declared semantic
  inventory. Failed gate results should abort extraction instead of silently
  entering generation.
- Classify slide visuals conservatively:
  - `author_composed`: user-created timeline, taxonomy, workflow, roadmap, or
    summary diagram. Preserve directly only when it is information-dense and
    fully author-created; otherwise redraw or compact-redraw for the survey.
  - `mixed_author_synthesis`: user synthesis around paper screenshots or
    borrowed figures. Reuse the author's structure only; remove borrowed panels.
  - `borrowed_paper_figure`: cited paper figure or screenshot. Do not directly
    reuse in the generated survey.
  - `decorative_or_transition`: inspect before use, normally exclude.
- Chinese text in extracted slides should be translated or rewritten unless the
  approved strategy is a complete original crop for a dense author-created
  figure whose labels must be preserved.
- The extractor identifies candidates. The active agent still owns the final
  judgment about which candidates are important enough for the figure budget.
- Embedded Word images have `SOURCE_ONLY` status by default. Reconstruct or
  redraw them before manuscript use unless direct reuse is explicitly justified
  in `visual_evidence_map.md`.
