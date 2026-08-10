Audit the EasySurvey workspace.

Run `scripts/verify_workspace.py`, inspect the report, and fix missing
artifacts, unresolved citations, missing labels, budget violations, and template
compile issues where possible.

Use `--strict` for full workflow completion checks. Use `--submission-ready`
when the target is a professional-journal candidate; it also rejects placeholder
references, repeated long paragraphs, abnormal sectioning, weak reference
metadata, uncited bibliography padding, and missing citation-support evidence
for supported claim, claim boundary, and manuscript-use section. For larger
corpora it also rejects support maps whose claims or boundaries are too generic
across many references, and expects most included records to reach abstract- or
full-text-verified understanding depth. Use `--final-submit-ready` when the
claim is stronger: the package can be submitted without anonymous author blocks
or author-owned declaration placeholders.

$ARGUMENTS
