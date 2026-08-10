---
name: easysurvey-literature-search
description: Expand an EasySurvey candidate literature set from a review structure and PRISMA protocol. Use current web/scholarly search when needed, maintain a screening database, and respect min/max reference budgets.
---

# EasySurvey Literature Search

## Inputs

- `.easysurvey/artifacts/review_structure.md`
- `.easysurvey/artifacts/prisma_protocol.md`
- `.easysurvey/budget.json`

## Output

Update:

- `.easysurvey/artifacts/literature_search_plan.md`
- `.easysurvey/artifacts/reference_understanding_plan.md`
- `.easysurvey/artifacts/screening_database.xlsx` or `.csv`
- `.easysurvey/artifacts/paper_notes/<citation_key>.md` for included records

## Guidance

- Search the web when current literature matters or when the user asks for a
  literature expansion.
- Record query, source, date, title, URL/DOI/arXiv id, and provisional role.
- If `user_reference_seeds.md`, `literatures.md`, `references.md`, or a BibTeX
  file is present, screen those references first and keep them unless clearly
  duplicate, invalid, or out of scope.
- When the user explicitly asks to use every provided literature item, set the
  reference ceiling high enough to include every non-duplicate, in-scope seed
  before adding expanded-search records. Do not truncate required seeds merely
  because the default minimum reference target has been reached.
- Stop expanding when the database has enough high-quality candidates to satisfy
  `max_references`; keep reserves separate.
- Download and read full text where possible. When unavailable, create an
  online-source understanding note from abstract/metadata/official pages and
  mark the access status.
- Use the active agent's tools. Do not require API keys.
