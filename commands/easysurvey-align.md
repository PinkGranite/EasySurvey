Align screened EasySurvey references with slides, transcripts, and user
literature lists before evidence synthesis.

## Usage

```text
/easysurvey-align <workspace> [--download-core-pdfs] [--core-limit N]
```

## Execution Contract

1. Run:

   ```bash
   python scripts/align_source_understanding.py <workspace>
   ```

   Preserve `--download-core-pdfs` and `--core-limit` when provided.

2. Read:
   - `artifacts/source_alignment_matrix.csv`
   - `artifacts/source_alignment_matrix.md`
   - `artifacts/core_reference_reading_plan.md`

3. Fix weak alignment rows before synthesis or drafting.

## Rules

- Use presentation/PPT evidence for storyline and taxonomy.
- Use transcript evidence for author emphasis, critique, and paper-specific
  details.
- Use the literature list as the seed bibliography, not as proof of
  understanding.
- Core references require targeted full-text or agent deep reading when
  available.

$ARGUMENTS
