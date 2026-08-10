Create or continue an EasySurvey literature-review workspace from a free-form
materials directory.

## Usage

```text
/easysurvey <materials_dir> [--title "..."] [--pages N] [--min-refs N]
  [--max-refs N] [--max-figures N] [--max-tables N]
  [--review-type auto|conceptual_survey|scoping_review|systematic_review|narrative_review]
  [--out <workspace_dir>] [--stage structure|protocol|search|screen|align|synthesize|extract-images|artifacts|artifact-review|draft|review|audit|all]
```

All parameters except `materials_dir` are optional.

Defaults:

- pages: 8
- min references: 15
- max references: 40
- max figures: 3
- max tables: 4
- review type: auto
- workspace: `<materials_dir>/.easysurvey`
- stage: all

If `--title` is missing, synthesize a title from the materials. A directory may
contain only one rich `material.docx`; the initializer treats that Word file as
a complete source bundle and extracts its outline, section prose, references,
tables, and embedded image candidates into the workspace.

## Execution Contract

1. Run `scripts/init_workspace.py` with the provided arguments.
2. Read `.easysurvey/manifest.json`, `.easysurvey/budget.json`, and
   `.easysurvey/artifacts/review_structure.md`.
3. Read `skills/easysurvey/references/professional-survey-standard.md`,
   `skills/easysurvey/references/reference-understanding.md`, and
   `skills/easysurvey/references/visual-artifact-standard.md` when present.
4. Invoke the relevant EasySurvey skills in order:
   - `easysurvey-material-intake`
   - `easysurvey-review-structure`
   - artifact review pass for the structure outline
   - `easysurvey-prisma-protocol`
   - `easysurvey-literature-search`
   - `easysurvey-screening-database`
   - `easysurvey-source-alignment`
   - `easysurvey-evidence-synthesis`
   - `easysurvey-image-extraction` when slide/PPT/PDF materials are present and
     `extracted_images/extraction_manifest.json` is missing or stale; Word
     document images are extracted during material intake as source candidates
     under `extracted_images/docx/`
   - Word visual reconstruction gate when rich Word images are present: inspect
     `artifacts/source_materials/<document>/visual_reconstruction_plan.md`,
     decide source usability, choose
     retain/exclude/table/vector/TikZ/generated-image/direct-image strategies,
     store reconstructed outputs and prompts/previews, render-review each
     retained asset or affected page, and record manuscript source paths plus
     review status in `visual_reconstruction_manifest.json`
   - `easysurvey-figure-table-planning`
   - artifact review pass for evidence, figures, tables, and
     `visual_evidence_map.md`
   - `easysurvey-latex-template`
   - `easysurvey-drafting`
   - `easysurvey-review-iteration`
   - post-draft artifact review pass
   - `easysurvey-audit`
5. Stop after the requested stage, or continue through `audit` for `all`.
6. Run `scripts/verify_workspace.py` before reporting success.

## Rules

- Do not ask the user to prepare a manifest.
- Do not require API keys or external model config.
- Do not print secrets from any config file that happens to be present.
- Treat workshop transcripts as workshop evidence, not peer-reviewed evidence.
- Preserve explicit user reference lists such as `literatures.md`; expand only
  when coverage gaps or budget requirements demand more references.
- Preserve references extracted from a rich `material.docx` `Reference` section
  as user-supplied seed literature. Read
  `artifacts/source_materials/<document>/material.md`,
  `artifacts/source_materials/<document>/references.md`, and
  `extracted_images/docx_visual_manifest.json` before replacing the supplied
  outline or visual plan.
- Align slides, transcripts, and user literature lists before synthesis or
  drafting. Use this alignment to decide which references are ordinary
  abstract-plus-user-understanding records and which are core full-text/deep-read
  records.
- Extract slide visual candidates once into `extracted_images/` before
  figure/table planning. The extraction stage should emit a small final set
  capped at 6 usable visual assets by default, not whole PPT slide pages.
  Preserve dense author-created figures as complete original crops when
  redrawing would lose information; compact-redraw simple diagrams without slide
  titles or comments; emit LaTeX tables for taxonomy/comparison matrices; split
  separable source visuals into multiple assets when needed. Choose the
  reconstruction medium from the artifact's job: LaTeX tables for matrix/table
  content, TikZ/vector output for text-heavy structured logic figures, and
  image generation or image editing for pictorial concepts where exact generated
  text is not the main information channel. For TikZ/vector/table strategies,
  use the editable source listed in `manuscript_source_paths` during drafting
  rather than the PNG preview. For generated-image strategies, store the prompt,
  source reference, output path, manuscript path, and render-review result in
  the reconstruction manifest. Treat `quality_report.json` PASS results as
  required before using the extracted assets.
  Reuse the cache during later generation unless source deck hashes or
  extraction settings changed.
- For single-file Word inputs, do not use extracted source images directly as
  evidence of reconstruction. Confirm usability, choose a reconstruction
  strategy, create the reconstructed LaTeX/table/vector/generated-image asset, store it under
  `extracted_images/docx/<document>/reconstructed/` or the manuscript LaTeX
  directories, and use that stored artifact during drafting.
- Render affected PDF pages after visual edits. Iterate until title-page art is
  appropriately sized, figure labels do not overlap blocks/arrows, tables use
  the available width, arrows point in the intended direction, connector lines
  do not cross label text, repeated blocks have consistent widths, and the
  artifact-review log explicitly approves the rendered figures/tables. For
  source-image reconstructions, save and review focused crops or contact sheets
  from the rendered PDF page before approval.
- During drafting, keep the first body page narrative-first unless a target
  template explicitly requires a leading visual. Move corpus/reference tables to
  the section where the prose interprets them. Put the end-body label after the
  conclusion and start references on a new page when producing a submission PDF.
- Maintain `artifacts/artifact_review_log.md` as a loop over structure,
  evidence, figures, tables, and revision actions. Do not leave review until the
  end.
- Every generated figure/table must have an approved row in
  `artifacts/visual_evidence_map.md` showing the provided-material evidence that
  justifies its structure and representation.
- Never write the final manuscript as an EasySurvey test, generated-output demo,
  or workshop report.
- Keep all generated files inside the workspace unless the user explicitly
  requests export elsewhere.

$ARGUMENTS
