---
name: easysurvey-evidence-synthesis
description: Build an EasySurvey claim-evidence matrix that separates literature evidence, workshop evidence, author stance, conflicting evidence, and section destinations.
---

# EasySurvey Evidence Synthesis

## Inputs

- review structure
- PRISMA protocol
- screening database
- source alignment matrix
- transcripts/workshop notes

## Output

Update `.easysurvey/artifacts/claim_evidence_matrix.md`.

## Matrix Fields

- claim id
- claim text
- section destination
- supporting literature
- conflicting or limiting literature
- understood reference notes
- workshop/author-context support
- evidence risk
- drafting instruction

## Rule

Workshop discussion can motivate framing, taxonomy, emphasis, and open
questions. It cannot replace literature citations for external research claims.

Do not synthesize from title/abstract lists alone. For every important claim,
check the corresponding paper note or full-text/online understanding artifact.
When evidence is only metadata-level, mark the claim as weak or use it only for
positioning.

Use `source_alignment_matrix.csv` to connect the author's/PPT's storyline to the
screened literature. The claim-evidence matrix should show which claims are
driven by literature evidence and which are motivated by workshop/user context.
Core references marked by the alignment stage should receive stronger
full-text/deep-reading treatment before they anchor the taxonomy or main
narrative.
