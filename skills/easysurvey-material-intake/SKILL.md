---
name: easysurvey-material-intake
description: Scan a free-form materials directory for EasySurvey, classify files, create or update `.easysurvey/manifest.json`, normalize optional budget parameters, and start a resumable review workspace. Use when a user points to a folder of slides, transcripts, notes, templates, papers, or mixed workshop materials for literature-review generation.
---

# EasySurvey Material Intake

Use this skill at the start of `/easysurvey` or `$easysurvey`.

## Workflow

1. Resolve the materials directory.
2. Run `scripts/init_workspace.py <materials_dir>` with any optional budget
   arguments provided by the user.
3. Read the generated:
   - `.easysurvey/manifest.json`
   - `.easysurvey/budget.json`
   - `.easysurvey/artifacts/review_structure.md`
   - `.easysurvey/artifacts/source_materials/<document>/` when rich Word
     documents were detected
   - `.easysurvey/extracted_images/docx_visual_manifest.json` when embedded
     Word images were detected
4. Report the workspace path and any warnings.

## Rules

- Do not require a user-authored manifest.
- All budget parameters are optional.
- If title is missing, let the workspace initializer synthesize one, then refine
  it only when the materials clearly support a better title.
- If the directory contains a single rich `material.docx`, treat it as a
  complete source bundle. Preserve its outline as the default survey spine,
  extract its `Reference` section as user seed literature, and treat embedded
  images as reconstruction candidates rather than manuscript-ready figures.
- Do not require API configuration. Use the active Claude Code or Codex session
  for reasoning and generation.
- Treat transcript files as workshop or author-context evidence, not literature
  evidence.
