Draft or refine the LaTeX literature review from the EasySurvey artifacts.

Read the paragraph map, claim-evidence matrix, figure/table manifest, and any
template profile. Write under `.easysurvey/latex/` and preserve citation and
label integrity.

Write as a professional literature survey. Do not mention EasySurvey tests,
generated artifacts, smoke tests, command stages, or workflow mechanics. Use
subsections for full-length surveys and cite only understood references.
For extracted visual candidates, prefer raw `tikz/*.tex` or `tables/*.tex`
sources via `\input{...}` whenever `preferred_manuscript_format` names a
TikZ/table source; reserve PNG inclusion for direct crops and image-only redraws.
For full survey drafts, consolidate the Introduction into 5-7 substantive
paragraphs rather than a sparse sequence of many one-role paragraphs.

$ARGUMENTS
