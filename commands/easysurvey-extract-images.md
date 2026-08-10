Extract cached visual candidates from slide/PPT materials without generating a
survey draft. Embedded images from rich `material.docx` sources are extracted
during `/easysurvey` material intake into `extracted_images/docx/`; use this
command when slide/PPT/PDF deck extraction is also needed.

## Usage

```text
/easysurvey-extract-images <materials_dir_or_workspace>
  [--workspace <workspace_dir>] [--out <extracted_images_dir>]
  [--force] [--opening-pages N] [--part-window N] [--subpart-window N]
  [--max-final-images N]
```

## Execution Contract

1. Run:

   ```bash
   python scripts/extract_slide_images.py <materials_dir_or_workspace>
   ```

   Preserve the optional flags when provided.

2. Read:
   - `extracted_images/extraction_manifest.json`
   - `extracted_images/candidates.csv`
   - `extracted_images/index.md`
   - `extracted_images/quality_report.json`
   - `extracted_images/tikz/` when TikZ-backed figures are emitted
   - `extracted_images/tables/` when LaTeX-backed tables are emitted
   - `extracted_images/docx_visual_manifest.json` when Word-document source
     images were extracted by material intake

3. Report the output directory, source deck fingerprints, detected part
   boundaries, candidate count, selected preview assets, and each candidate's
   `preferred_manuscript_format` plus `manuscript_source_paths`.

## Rules

- This command is extraction-only. Do not draft, synthesize, or compile a survey.
- For single-file Word inputs, do not paste extracted source images directly
  into the manuscript. Treat them as reconstruction candidates unless a
  visual-evidence row explicitly approves direct reuse.
- Reuse a valid `extracted_images/extraction_manifest.json` cache unless
  `--force` is present or the source deck hash/settings changed.
- Write no more than 6 final usable image assets by default. A larger slide deck
  may produce a larger internal candidate pool, but only the most important
  survey-aligned visuals should be emitted in `candidates.csv`.
- Select pages from deck openings, part starts, part ends, and subpart/summary
  windows. Do not render every slide by default.
- Output usable figure/table assets, not whole PPT slide screenshots. Dense
  author-created figures may use complete original crops when redrawing would
  lose evidence; simple workflow/taxonomy diagrams should be compact redraws
  without slide titles, subtitles, comments, or footers. Source crops may be
  retained for review/audit.
- Treat row/column taxonomies and comparison matrices as tables first. Emit
  LaTeX table source under `tables/` and use the rendered PNG under `recreated/`
  only as the preview image for planning and quality checks.
- Split a selected source visual into multiple usable assets when it contains
  separable visual arguments. For example, a combined depth/breadth synthesis
  should become separate depth and breadth assets instead of one crowded image.
- Split hybrid visuals into a focused TikZ figure and a separate LaTeX table
  when keeping both in one image would preserve slide clutter or make the result
  difficult to reuse in the manuscript.
- Prefer TikZ-backed output for clear structured diagrams, taxonomies, flows,
  tables, and timelines where aligned arrows, reusable source, or LaTeX-native
  manuscript integration improves quality.
- The stored `tikz/*.tex` and `tables/*.tex` files must be manuscript-includeable
  fragments, not standalone documents. PNG previews are fallbacks for visual QA
  and for direct-crop/image-only assets.
- Enforce the image quality gate before reporting success. Selected final assets
  must have readable dimensions, nonblank content, a figure-only canvas for
  generated/redrawn assets, bounded outer whitespace, complete direct-crop
  preservation when applicable, and a declared semantic inventory.
- Treat author-composed timelines, workflow diagrams, taxonomies, and summary
  pages as eligible final-asset candidates.
- Treat paper screenshots or cited paper figures as excluded from direct reuse.
- For mixed slides, keep the user's synthesis structure and remove or abstract
  borrowed panels before manuscript use.

$ARGUMENTS
