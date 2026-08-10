Plan or update figures and tables for the survey.

Use `.easysurvey/artifacts/figure_table_manifest.md`,
`.easysurvey/artifacts/visual_evidence_map.md`, and budget caps. Put main-text
overflow into appendix/supplement recommendations. Prefer TikZ for conceptual
survey figures when the target output is LaTeX.
When slide/PPT/PDF materials are present, first use or create
`.easysurvey/extracted_images/` through `/easysurvey-extract-images`.

Choose visuals by argument need. Prefer taxonomy/framework diagrams,
PRISMA-style flows with real counts, mechanism/control-boundary diagrams,
evidence maps, and comparison tables over decorative loops.

For each proposed artifact, record the supported claim, encoded dimensions,
evidence source, reader interpretation, and exposed failure mode or claim
boundary. Reject citation-inventory prose, simple box chains, decorative loops,
and cluster/function tables that do not add comparison or synthesis.

Before generating or retaining an artifact, add a `visual_evidence_map.md` row
that names the provided-material source and evidence signal that shaped the
representation. Evidence must stem from slides/PPT, `extracted_images`,
transcript, `literatures.md`, source alignment, paper notes, or a claim-evidence
entry grounded in those materials. Append an artifact-review pass covering
figures and tables to `artifact_review_log.md`.
If the source is an extracted slide candidate, record its candidate id/page and
reuse policy plus `asset_strategy`. Preserve dense author-created figures as
complete crops when redrawing would lose information; compact-redraw simple
diagrams without slide titles/comments. Do not directly use borrowed paper
figures.

For rich Word inputs, treat every embedded image as `SOURCE_ONLY` until the
manifest records a usability decision, reconstruction strategy, stored output,
manuscript source path, and render-review result. Preserve source structures
that carry meaning, such as coordinate axes, dual-mechanism layouts, control
boundaries, timelines, and task spectra; do not collapse them into generic box
chains unless the artifact review explains the loss. Render standalone previews
or affected manuscript pages before approval, and reject outputs with overlap,
line-through-text defects, reversed arrows, clipped axes, unreadable labels, or
bad shrinkage. For source-image reconstructions, save a focused crop or contact
sheet from the final rendered PDF page and cite it in the review log before
marking the artifact approved.

$ARGUMENTS
