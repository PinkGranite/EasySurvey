---
name: easysurvey-source-alignment
description: Align EasySurvey references with presentation slides, transcripts, and user literature lists; identify core references for targeted full-text reading before synthesis or drafting.
---

# EasySurvey Source Alignment

Use this after screening and before evidence synthesis.

## Inputs

- `.easysurvey/manifest.json`
- `.easysurvey/artifacts/screening_database.csv`
- presentation PPT/PDF or slide-derived text, when present
- transcript/meeting notes, when present
- `literatures.md`, BibTeX, or other user reference lists

## Output

- `.easysurvey/artifacts/source_alignment_matrix.csv`
- `.easysurvey/artifacts/source_alignment_matrix.md`
- `.easysurvey/artifacts/core_reference_reading_plan.md`
- updated screening database fields:
  - `source_section`
  - `source_alignment_status`
  - `user_understanding_signal`
  - `core_reference`
  - `reading_requirement`
  - `understanding_basis`
  - `core_pdf_path`
- updated paper notes with source alignment and user-understanding sections

## Workflow

1. Run:

   ```bash
   python scripts/align_source_understanding.py <workspace>
   ```

2. For a publication-quality pass, download or inspect core full texts when
   available:

   ```bash
   python scripts/align_source_understanding.py <workspace> --download-core-pdfs
   ```

3. Read the generated source alignment matrix and core reference reading plan.
4. Refine any weak or generic alignment manually with the active agent.
5. Continue to evidence synthesis only after core references have targeted
   full-text/deep-reading evidence or explicit unresolved-reading notes.

## Rules

- Slides indicate storyline, taxonomy, and user understanding.
- Transcripts may reveal local critique, emphasis, and paper-specific details.
- Literature lists define the seed bibliography and should not be treated as
  already understood.
- Workshop materials are not literature evidence for external scientific
  claims. They are author-context evidence that shapes framing and citation use.
- Non-core records may use abstract plus user understanding when the manuscript
  claim is conservative.
- Core records that carry the survey's central framework, taxonomy, or main
  narrative require targeted full-text reading when accessible.
