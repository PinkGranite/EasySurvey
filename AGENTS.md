# AGENTS

Keep EasySurvey implementation in this repository and generated outputs in the
target materials directory's `.easysurvey/` workspace.

## Design Contract

- The workflow is directory-first. Do not require a user-authored input schema.
- All command parameters are optional.
- Use low default budgets: 8 pages, 15-40 references, 3 figures, 4 tables.
- If a title is missing, synthesize one from the provided materials.
- Do not require or read API configuration for the core workflow. Generation is
  performed by the active Claude Code or Codex agent.
- Scripts must be deterministic and local: scan, initialize, inspect templates,
  export prompt assets, and verify artifacts.
- Store generated review artifacts under `<materials_dir>/.easysurvey/` unless
  the user provides an explicit output directory.
- Treat transcripts/workshop notes as workshop or author-context evidence, not
  as literature evidence.
- Keep skills concise and reusable across Claude Code and Codex.

## Verification

Before claiming completion, test at least:

```bash
python scripts/init_workspace.py <materials_dir>
python scripts/verify_workspace.py <materials_dir>/.easysurvey
```
