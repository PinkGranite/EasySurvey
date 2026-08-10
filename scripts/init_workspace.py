#!/usr/bin/env python3
"""Initialize or refresh an EasySurvey workspace."""

from __future__ import annotations

import argparse
from pathlib import Path

from easysurvey_common import (
    infer_review_profile,
    normalize_budget,
    read_text_sample,
    scan_materials,
    utc_now,
    write_json,
    write_screening_database,
)
from extract_docx_material import extract_docx_sources


def source_summary(manifest: dict) -> str:
    lines = []
    counts: dict[str, int] = {}
    for item in manifest["materials"]:
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    for kind, count in sorted(counts.items()):
        lines.append(f"- {kind}: {count}")
    return "\n".join(lines) if lines else "- no materials detected"


def material_table(manifest: dict) -> str:
    rows = ["| Path | Kind | Role |", "|---|---|---|"]
    for item in manifest["materials"][:80]:
        rows.append(f"| `{item['path']}` | `{item['kind']}` | `{item['role']}` |")
    if len(manifest["materials"]) > 80:
        rows.append(f"| ... | ... | {len(manifest['materials']) - 80} more files |")
    return "\n".join(rows)


def seed_reference_items(manifest: dict) -> list[dict]:
    return [
        item
        for item in manifest["materials"]
        if item["kind"] in {"reference_list", "bibliography"} or item["role"] == "user_seed_literature"
    ]


def derived_word_documents(manifest: dict) -> list[dict]:
    derived = manifest.get("derived_artifacts") or {}
    return list(derived.get("word_documents") or [])


def single_file_source_note(manifest: dict) -> str:
    docs = derived_word_documents(manifest)
    if not docs:
        return "- No rich single-file Word source detected."
    lines = [
        "- Rich single-file Word source detected. The initializer extracted normalized text, reference seeds, tables, embedded image candidates, and a visual reconstruction plan under `.easysurvey/artifacts/source_materials/` and `.easysurvey/extracted_images/docx/`."
    ]
    for doc in docs:
        lines.append(
            f"  - `{doc['source_path']}`: {doc.get('reference_count', 0)} reference lines, "
            f"{doc.get('image_count', 0)} embedded image candidates, {doc.get('table_count', 0)} tables."
        )
        if doc.get("visual_reconstruction_plan_path"):
            lines.append(f"    - Reconstruction plan: `{doc['visual_reconstruction_plan_path']}`")
    return "\n".join(lines)


def render_section_plan(profile: dict, pages: int) -> str:
    sections = profile.get("sections") or []
    if not sections:
        sections = ["Introduction", "Review Methodology", "Synthesis", "Open Problems", "Conclusion"]
    page_hint = max(1, pages // max(1, len(sections)))
    lines: list[str] = []
    for idx, title in enumerate(sections, start=1):
        if ":" in title:
            name, summary = title.split(":", 1)
            heading = name.strip()
            summary = summary.strip()
        else:
            heading = title.strip()
            summary = "To be refined by the active agent."
        lines.append(f"### {idx}. {heading} (~{page_hint}p)")
        lines.append(f"- Purpose: {summary}")
        lines.append("- Required subsections:")
        lines.append(f"  - {idx}.1 Positioning and scope")
        lines.append(f"  - {idx}.2 Mechanisms, evidence, or taxonomy")
        lines.append(f"  - {idx}.3 Synthesis, limitations, and transition to the next section")
        lines.append("- Evidence expectation: cite understood literature records, not only workshop/source-material notes.")
        lines.append("")
    return "\n".join(lines).rstrip()


def write_user_reference_seeds(workspace: Path, manifest: dict) -> None:
    seeds = seed_reference_items(manifest)
    derived_docs = [doc for doc in derived_word_documents(manifest) if doc.get("references_path")]
    artifacts = workspace / "artifacts"
    if not seeds and not derived_docs:
        return
    lines = [
        "# User-Provided Reference Seeds",
        "",
        "These records were supplied by the user or found in explicit literature/reference-list files.",
        "Preserve them through screening unless a record is clearly duplicate, invalid, or outside the final scope.",
        "Expand beyond them only when the reference budget or coverage analysis requires it.",
        "",
    ]
    source_dir = Path(manifest["source_dir"])
    for item in seeds:
        rel = item["path"]
        lines.append(f"## `{rel}`")
        sample = read_text_sample(source_dir / rel, max_chars=20000).strip()
        lines.append("")
        lines.append("```text")
        lines.append(sample if sample else "[unreadable or empty]")
        lines.append("```")
        lines.append("")
    for doc in derived_docs:
        rel = doc["references_path"]
        source = doc["source_path"]
        path = workspace / rel
        sample = read_text_sample(path, max_chars=50000).strip()
        lines.append(f"## `{source}` extracted `Reference` section")
        lines.append("")
        lines.append(
            "These references were extracted from the single-file Word material and should be screened as user-supplied seed literature."
        )
        lines.append("")
        lines.append("```text")
        lines.append(sample if sample else "[reference section extraction produced no readable text]")
        lines.append("```")
        lines.append("")
    (artifacts / "user_reference_seeds.md").write_text("\n".join(lines), encoding="utf-8")


def write_artifacts(workspace: Path, manifest: dict, budget: dict) -> None:
    artifacts = workspace / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    title = budget["title"]
    pages = budget["target_pages"]
    min_refs = budget["min_references"]
    max_refs = budget["max_references"]
    max_figures = budget["max_figures"]
    max_tables = budget["max_tables"]
    profile = infer_review_profile(Path(manifest["source_dir"]), _materials_from_manifest(manifest))
    questions = "\n".join(f"{idx}. {q}" for idx, q in enumerate(profile["questions"], start=1))
    sections = render_section_plan(profile, pages)
    search_families = "\n".join(f"- {s}" for s in profile["search_families"])
    seed_note = (
        "- User-provided reference seeds were detected. Read `user_reference_seeds.md` before search/screening.\n"
        if seed_reference_items(manifest) or any(doc.get("references_path") for doc in derived_word_documents(manifest))
        else "- No explicit user reference seed list detected.\n"
    )
    source_bundle_note = single_file_source_note(manifest)

    (artifacts / "review_structure.md").write_text(
        f"""# Review Structure

## 0. Core Logic

### Working Title

{title}

- Title source: `{budget['parameter_sources']['title']}`
- Target pages: {pages}
- Reference budget: {min_refs}-{max_refs}
- Main-text figure/table caps: {max_figures} figures, {max_tables} tables

### Survey Spine

{profile["thesis"]}

The final manuscript must be written as a professional literature survey. Do not
describe the output as an EasySurvey test, a generated artifact, a workshop
exercise, or a pipeline demonstration. Workshop materials may motivate the
scope, taxonomy, and priorities, but the paper's claims must be about the
research content.

### Author Stance

{profile["stance"]}

### Contribution Claims To Refine

1. A scoped taxonomy that explains the domain in terms of mechanisms, evidence
   roles, and boundaries rather than a flat list of papers.
2. A transparent review method that records seed references, search expansion,
   inclusion/exclusion decisions, and evidence classes.
3. A synthesis that compares mechanisms, limitations, and open problems across
   literature clusters.
4. A figure/table plan that carries the argument through taxonomy diagrams,
   PRISMA flow, comparison tables, and evidence maps.

## 1. Material Inventory

{source_summary(manifest)}

{material_table(manifest)}

## 2. Seed Reference Policy

{seed_note}
User-provided references are first-class seeds, not optional suggestions. They
must be screened, understood, and represented in the database before expanding
the pool.

{source_bundle_note}

Workshop discussion may define the viewpoint, taxonomy, and emphasis, but
external research claims require literature evidence.

## 2.1 Source Alignment Policy

Before drafting, align the three user-material channels when they are present:

1. presentation slides or slide PDFs, which encode the intended storyline,
   taxonomy, and section logic;
2. workshop transcripts or meeting notes, which may contain local explanations,
   critiques, and author priorities; and
3. explicit literature lists, which define the seed bibliography to preserve and
   screen.

After screening, run or manually reproduce the source-alignment stage so the
workspace contains `artifacts/source_alignment_matrix.csv`. Each included seed
reference should record the source section, slide/transcript evidence when
available, user-understanding signal, core-reference flag, reading requirement,
and understanding basis. Non-core records may rely on abstract plus user
understanding when claims remain conservative. Core records need targeted
full-text reading or an explicit unresolved-reading note.

## 3. Candidate Review Questions

{questions}

## 4. Section-by-Section Structure

{sections}

## 5. Evidence And Reading Plan

- Download or otherwise inspect every included and user-seed reference when
  possible.
- For unavailable full text, create an online-summary understanding note from
  abstract, venue page, arXiv/DOI metadata, official project page, or reliable
  secondary source.
- Assign every included record to a section, evidence role, reading depth, and
  understanding artifact.
- Draft only after the claim-evidence matrix distinguishes literature evidence,
  workshop/context evidence, author stance, and weak or disputed claims.
- If slide/PPT/PDF decks are present, run image extraction before figure/table
  planning and reuse `.easysurvey/extracted_images/` during generation.
- If rich Word documents are present, use
  `artifacts/source_materials/<document>/material.md`,
  `artifacts/source_materials/<document>/references.md`, and
  `extracted_images/docx_visual_manifest.json` as the normalized source bundle.
  Embedded Word images are source candidates for reconstruction or LaTeX-native
  redraw; do not paste them into the manuscript without a usability decision,
  reconstruction plan, stored reconstructed output, visual-evidence row, and
  post-render review.
- For full survey drafts, keep the Introduction consolidated into 5-7
  substantive paragraphs.

## 6. Evidence Gaps To Fill

- Candidate literature records need to be searched, screened, read, and assigned.
- User seed references need preservation decisions and reading notes.
- Claim-evidence matrix needs literature support before drafting.
- Subsection-level prose map needs paragraph roles, citations, and visual/table anchors.
- Final section structure needs a `structure_material_alignment.md` row for each
  final section before drafting.
- Slide or Word visual candidates need extraction, provenance classification,
  reconstruction planning, stored output paths, and rendered-page review before
  any material-derived figure is retained.
""",
        encoding="utf-8",
    )

    (artifacts / "prisma_protocol.md").write_text(
        f"""# PRISMA-Style Screening Protocol

Review title: {title}

This is a PRISMA-ScR-inspired protocol by default, not a claim of formal PRISMA
compliance.

## Budget

- Minimum references: {min_refs}
- Maximum references: {max_refs}

## Seed Reference Rule

If `user_reference_seeds.md` exists, screen those records first. Keep all
user-provided references unless a record is a duplicate, invalid, unreachable
with no usable metadata, or clearly outside the final scope. Expansion search
should fill coverage gaps rather than replace the supplied corpus.

## Screening Stages

1. Title and abstract screening.
2. Full-text eligibility.
3. Full-text or online-source understanding note.
4. Synthesis assignment.

## Inclusion Criteria

- Supports the survey thesis, taxonomy, method boundary, figure/table, or
  section-level synthesis.
- Provides literature evidence, related-survey positioning, benchmark context,
  or practice evidence clearly marked as such.

## Exclusion Criteria

- Adjacent work with no direct relevance to the review questions.
- Purely generic background that does not affect the synthesis.
- Duplicate, inaccessible, or unreliable records.
""",
        encoding="utf-8",
    )

    (artifacts / "literature_search_plan.md").write_text(
        f"""# Literature Search Plan

## Search Targets

{search_families}

Practice documentation should be used only when it supports deployed-tooling
context.

## Seed Handling

Start from `user_reference_seeds.md` when present. Use expansion search to cover
missing clusters, methods, benchmarks, critiques, or recent work required by the
review questions and reference budget.

## Budget Guidance

Collect enough candidates to confidently cite {min_refs}-{max_refs} final
references. Keep reserves separate from included records.
""",
        encoding="utf-8",
    )

    (artifacts / "reference_understanding_plan.md").write_text(
        f"""# Reference Understanding Plan

## Goal

Every included or user-seed reference must be understood before it is cited in
the draft.

Understanding is not only abstract lookup. For workshop-style inputs, combine:

- user understanding from the slide deck's structure and literature placement;
- transcript details about specific papers, open questions, or critiques;
- scholarly abstracts or metadata for ordinary included records; and
- targeted full-text reading for core references that carry the survey's main
  taxonomy, framework, or argumentative turns.

## Seed References

{seed_note}
Screen seed references first, then create paper notes for retained records.

## Paper Notes Directory

Use:

```text
artifacts/paper_notes/<citation_key>.md
```

Each note should include bibliographic identity, access status, contribution,
method/system, evidence type, relevant findings, limitations, section
assignment, and safe-citation guidance.

## Access Status Values

- `downloaded`: full text was downloaded or supplied by the user.
- `online_only`: full text was unavailable, but reliable online abstract or
  official metadata was read.
- `metadata_only`: only metadata was available; use only for positioning.
- `unavailable`: do not include in final references without user override.

## Budget Guidance

Prioritize user seeds and central cluster representatives before expanding
beyond {max_refs} candidates.

## Source Alignment Artifact

Create `artifacts/source_alignment_matrix.csv` before drafting. Use
`scripts/align_source_understanding.py <workspace>` when a screening database is
available, then refine the generated alignment manually or with the active
agent.
""",
        encoding="utf-8",
    )

    (artifacts / "claim_evidence_matrix.md").write_text(
        """# Claim-Evidence Matrix

| Claim ID | Claim | Section | Literature Evidence | Workshop Evidence | Risk | Drafting Note |
|---|---|---|---|---|---|---|
| C1 | To be refined after screening and reading notes. | TBD | TBD | provided materials | weak | Do not draft as final until literature evidence is assigned and understood. |
""",
        encoding="utf-8",
    )

    (artifacts / "prose_plan_paragraph_map.md").write_text(
        """# Prose Plan and Paragraph Map

| Paragraph ID | Section | Role | Main Claim | Citations | Figure/Table | Evidence Status |
|---|---|---|---|---|---|---|
| P1.1 | Introduction | motivation | To be refined from review structure. | TBD | none | weak |
| P1.2 | Introduction | contribution framing | State the survey spine without mentioning EasySurvey, testing, or workshop mechanics. | TBD | `fig:review-framework` | weak |

Introduction budget: consolidate the final Introduction into 5-7 substantive
paragraphs for a full survey. Merge adjacent one-role paragraphs during drafting
instead of preserving a sparse planning list.
""",
        encoding="utf-8",
    )

    (artifacts / "structure_material_alignment.md").write_text(
        """# Structure-Material Alignment Map

Each final section needs one approved row before drafting. Use this artifact to
show how the manuscript outline follows the supplied materials, especially slide
decks/PPT PDFs, transcripts, `literatures.md`, and `source_alignment_matrix.csv`.
Slides and transcripts can justify scope, order, emphasis, figures, and open
questions; literature claims still require screened scholarly references.

| Survey section | PPT/material source | Alignment use in outline | Evidence artifacts | Review status |
|---|---|---|---|---|
| TBD | TBD from provided materials | TBD | TBD | planned |
""",
        encoding="utf-8",
    )

    (artifacts / "figure_table_manifest.md").write_text(
        f"""# Figure/Table Manifest

Main-text caps: {max_figures} figures, {max_tables} tables.

Every retained figure/table must also have a matching row in
`visual_evidence_map.md`. Do not draft visuals from generic intuition; derive
their structure from the provided materials, extracted slide candidates, and the
source-alignment artifacts.

| ID | Label | Type | Target Section | Purpose | Evidence source | Review status |
|---|---|---|---|---|---|---|
| F1 | `fig:review-framework` | figure | Introduction | Mechanism-aware survey framework or taxonomy, not a decorative loop. | source materials + extracted_images when present + claim-evidence matrix | planned |
| F2 | `fig:prisma-flow` | figure | Review methodology | PRISMA-style flow with real screening counts. | screening database | planned |
| T1 | `tab:literature-map` | table | Literature synthesis | Map included literature to review axes, evidence role, and reading depth. | source-alignment matrix + screening database | planned |
| T2 | `tab:comparison-axes` | table | Technical synthesis | Compare representative systems across mechanism, autonomy, evidence, and limitation axes. | claim-evidence matrix + paper notes | planned |
""",
        encoding="utf-8",
    )

    (artifacts / "visual_evidence_map.md").write_text(
        """# Visual Evidence Map

Each generated figure/table needs one approved row. `Material source` must point
to provided materials or material-derived alignment artifacts, such as the slide
deck, `extracted_images` candidate id, transcript, `literatures.md`, or
`source_alignment_matrix.csv`.

| Artifact label | Material source | Evidence from materials | Design implication | Review status |
|---|---|---|---|---|
| `fig:review-framework` | TBD from provided materials | TBD | TBD | planned |
| `tab:literature-map` | TBD from provided materials | TBD | TBD | planned |
""",
        encoding="utf-8",
    )

    (artifacts / "artifact_review_log.md").write_text(
        """# Artifact Review Log

Use this log before final drafting and again after drafting. A full survey
should have at least two passes covering `review_structure.md`,
`structure_material_alignment.md`, `claim_evidence_matrix.md`, `prose_plan_paragraph_map.md`,
`figure_table_manifest.md`, and `visual_evidence_map.md`.

## Pass 1

### Structure
TBD

### Evidence
TBD

### Figures
TBD

### Tables
TBD

### Revision actions
TBD
""",
        encoding="utf-8",
    )

    (artifacts / "review_iteration_log.md").write_text(
        f"""# Review Iteration Log

## Iteration 1

### Breadth

Initial scaffold only. Literature breadth is not yet sufficient for a qualified
survey.

### Depth

Initial scaffold only. Mechanism-level synthesis must be expanded before final
drafting.

### Evidence

No screened literature records have been assigned yet.

### Revision actions

- Populate screening database.
- Expand claim-evidence matrix.
- Draft section-level prose from screened evidence.
""",
        encoding="utf-8",
    )

    (artifacts / "revision_log.md").write_text(
        f"""# Revision Log

- {manifest['created_at']}: initialized EasySurvey workspace.
""",
        encoding="utf-8",
    )
    write_user_reference_seeds(workspace, manifest)


def write_latex_scaffold(workspace: Path, budget: dict) -> None:
    latex = workspace / "latex"
    sections = latex / "sections"
    figures = latex / "figures"
    tables = latex / "tables"
    for path in (sections, figures, tables):
        path.mkdir(parents=True, exist_ok=True)

    (latex / "main.tex").write_text(
        rf"""\documentclass{{article}}
\usepackage{{graphicx}}
\usepackage{{booktabs}}
\usepackage{{hyperref}}
\title{{{budget['title']}}}
\author{{}}
\date{{}}
\begin{{document}}
\maketitle
\begin{{abstract}}
Draft abstract to be written after the claim-evidence matrix is complete.
\end{{abstract}}
\input{{sections/introduction}}
\bibliographystyle{{plain}}
\bibliography{{references}}
\end{{document}}
""",
        encoding="utf-8",
    )
    (sections / "introduction.tex").write_text(
        "% Draft introduction to be generated by the active agent.\n",
        encoding="utf-8",
    )
    (latex / "references.bib").write_text("", encoding="utf-8")


def _materials_from_manifest(manifest: dict):
    from easysurvey_common import Material

    return [
        Material(
            path=item["path"],
            kind=item["kind"],
            role=item["role"],
            size_bytes=int(item.get("size_bytes", 0)),
            sha256=str(item.get("sha256", "")),
        )
        for item in manifest.get("materials", [])
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("materials_dir")
    parser.add_argument("--out")
    parser.add_argument("--title")
    parser.add_argument("--pages", type=int)
    parser.add_argument("--min-refs", type=int, dest="min_refs")
    parser.add_argument("--max-refs", type=int, dest="max_refs")
    parser.add_argument("--max-figures", type=int)
    parser.add_argument("--max-tables", type=int)
    parser.add_argument("--review-type")
    args = parser.parse_args()

    source_dir = Path(args.materials_dir).expanduser().resolve()
    if not source_dir.is_dir():
        raise SystemExit(f"materials_dir is not a directory: {source_dir}")

    workspace = Path(args.out).expanduser().resolve() if args.out else source_dir / ".easysurvey"
    workspace.mkdir(parents=True, exist_ok=True)

    materials = scan_materials(source_dir)
    derived_artifacts = extract_docx_sources(source_dir, workspace, materials)
    manifest = {
        "schema_version": 1,
        "source_dir": str(source_dir),
        "workspace": str(workspace),
        "created_at": utc_now(),
        "materials": [item.to_dict() for item in materials],
        "derived_artifacts": derived_artifacts,
        "templates": [
            item.to_dict()
            for item in materials
            if item.kind in {"latex_template_zip", "latex"} or item.role == "template"
        ],
    }
    budget = normalize_budget(args, source_dir, materials)

    write_json(workspace / "manifest.json", manifest)
    write_json(workspace / "budget.json", budget)
    write_artifacts(workspace, manifest, budget)
    write_latex_scaffold(workspace, budget)
    db_path = write_screening_database(workspace / "artifacts" / "screening_database.xlsx")

    print(f"workspace: {workspace}")
    print(f"manifest: {workspace / 'manifest.json'}")
    print(f"budget: {workspace / 'budget.json'}")
    print(f"screening_database: {db_path}")
    print(f"title: {budget['title']} ({budget['parameter_sources']['title']})")


if __name__ == "__main__":
    main()
