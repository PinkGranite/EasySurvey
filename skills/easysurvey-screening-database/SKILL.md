---
name: easysurvey-screening-database
description: Code EasySurvey literature candidates with include/exclude decisions, exclusion reasons, evidence role, section assignment, reading depth, and risk level. Use to maintain the screening database and PRISMA counts.
---

# EasySurvey Screening Database

## Required Columns

- id
- title
- year
- authors
- venue_or_source
- source_url
- record_type
- search_query
- screening_decision
- final_decision
- exclusion_code
- exclusion_reason
- section_assignment
- evidence_role
- evidence_reading_depth
- full_text_status
- understanding_artifact
- user_seed_priority
- evidence_risk
- citation_key
- notes

## Coding Rules

- Screen user-provided seed references before expansion records.
- Mark seed records as `required_seed` or `optional_seed`; mark expansion
  records as `expanded`.
- `include` only when a record supports a section, claim, method boundary,
  figure/table, or positioning argument.
- `exclude` with a stable exclusion code.
- Mark technical docs as `practice-evidence`; they may support deployed-tooling
  claims but not peer-reviewed mechanism claims.
- Track reserves separately from active included records.
- Every included or seed record needs an `understanding_artifact` note. Do not
  use a citation in drafting unless its note supports the claim being made.
