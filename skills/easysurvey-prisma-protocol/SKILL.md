---
name: easysurvey-prisma-protocol
description: Create a PRISMA-ScR-inspired screening protocol for an EasySurvey literature review, including search sources, query blocks, inclusion/exclusion criteria, screening stages, coding guide, and reference budget implications.
---

# EasySurvey PRISMA Protocol

## Inputs

- `.easysurvey/artifacts/review_structure.md`
- `.easysurvey/budget.json`

## Output

Update `.easysurvey/artifacts/prisma_protocol.md`.

## Requirements

- State whether the review is conceptual, scoping, systematic, or narrative.
- Use PRISMA-ScR-style transparency unless the user explicitly requests formal
  systematic-review compliance.
- Define search sources and keyword blocks.
- Define inclusion and exclusion criteria.
- Define screening stages: title/abstract, full text, synthesis assignment.
- Connect criteria to `min_references` and `max_references`.
- Keep technical docs, workshop evidence, and peer-reviewed/preprint literature
  as separate evidence classes.
