# EasySurvey

EasySurvey is an agent-native workflow for turning a free-form directory of
research materials into a structured, auditable academic literature review. It
provides reusable skills for Codex/OMX and Claude Code plus deterministic local
scripts for intake, workspace initialization, extraction, and verification.

EasySurvey is not a standalone text-generation CLI. The Python scripts create
and validate the review workspace; the active Codex or Claude agent performs the
literature search, reference understanding, synthesis, drafting, and review by
following the repository's skills.

## What it produces

Given a directory containing notes, papers, slides, transcripts, references, or
a single rich `material.docx`, EasySurvey can guide an agent through:

- material intake and title synthesis;
- review structure and PRISMA-style protocol design;
- seed-reference preservation, literature expansion, and screening;
- source alignment and claim-evidence synthesis;
- slide and Word visual extraction, reconstruction, and provenance review;
- figure/table planning and LaTeX drafting;
- iterative content and visual review;
- basic, strict, publication, and final-submission verification.

Generated work stays under `<materials_dir>/.easysurvey/` by default. The input
materials are not copied into this repository.

## Requirements

Core workspace initialization and verification require:

- Python 3.10 or newer;
- Codex/OMX or Claude Code for the agent-driven stages;
- no API key or repository-specific model configuration.

Optional capabilities require additional local tools:

| Capability | Optional dependency |
|---|---|
| Write `screening_database.xlsx` | `openpyxl`; otherwise EasySurvey writes CSV |
| Recreate or inspect raster visual assets | Pillow (`PIL`) |
| Read and render PDF slide decks | Poppler commands: `pdfinfo`, `pdftotext`, `pdftoppm` |
| Render TikZ/LaTeX table previews or compile a manuscript | A TeX installation with `pdflatex` |

PowerPoint and Keynote files are classified during intake, but the deterministic
slide-image extractor currently consumes PDF decks. Export `.ppt`, `.pptx`, or
`.key` decks to PDF before running the `extract-images` stage.

## Quick start

Clone the repository first:

```bash
git clone https://github.com/PinkGranite/EasySurvey.git
cd EasySurvey
```

### Codex or OMX

Install the repository's skills into the Codex user skill directory:

```bash
python3 scripts/export_codex_skills.py --dry-run
python3 scripts/export_codex_skills.py
```

The default target is `~/.agents/skills`. Pass `--target <directory>` to install
elsewhere. Codex normally detects skill changes automatically; restart it if the
new skills do not appear.

Then invoke the top-level skill:

```text
$easysurvey /absolute/path/to/materials --stage all
```

Codex skills can be invoked explicitly with `$` or selected from `/skills`; see
the [official Codex skills documentation](https://developers.openai.com/codex/skills).

### Claude Code

Build the local plugin from the source `commands/` and `skills/` directories:

```bash
python3 scripts/export_claude_plugin.py
claude --plugin-dir ./plugins/claude
```

The generated `plugins/claude/` directory is a disposable build artifact and is
ignored by Git. Inside that Claude Code session, run the namespaced command:

```text
/easysurvey:easysurvey /absolute/path/to/materials --stage all
```

Use `/reload-plugins` after rebuilding during an active session. See the
[official Claude Code plugin documentation](https://code.claude.com/docs/en/plugins)
for plugin loading and namespacing behavior.

### Deterministic scripts only

To inspect and initialize a workspace without running the agent-driven stages:

```bash
python3 scripts/init_workspace.py /absolute/path/to/materials
python3 scripts/verify_workspace.py /absolute/path/to/materials/.easysurvey
```

This creates the workspace skeleton and performs a basic integrity check. It
does not search the literature or write the completed review by itself.

## Preparing the materials directory

No input manifest is required. Put the available source files in one directory;
subdirectories are scanned recursively.

| Input | Typical role |
|---|---|
| `.docx` | Rich source document; `material.docx` can provide outline, prose, references, tables, and embedded visuals |
| `.pdf` | Paper, source document, or slide deck when its filename indicates slides/workshop context |
| `.ppt`, `.pptx`, `.key` | Slide/context material; export to PDF for deterministic visual extraction |
| `.txt`, `.md`, `.markdown`, `.rst` | Notes, transcripts, orientation, or reference lists |
| `.bib` | Seed bibliography |
| `.csv`, `.tsv`, `.xlsx`, `.xls`, `.json`, `.yaml`, `.yml` | Structured research material |
| `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.bmp`, `.svg` | Visual source material |
| `.tex`, `.cls`, `.sty`, `.bst` | Existing draft or LaTeX template support |
| `.zip` containing LaTeX files | Journal or conference template |

Files named like `literatures.md`, `references.md`, `bibliography.*`, or a
BibTeX file are treated as user-supplied seed literature and screened before the
agent expands the reference pool. Transcripts and workshop notes are treated as
author/workshop context, not as literature evidence.

A minimal materials directory can contain only one file:

```text
materials/
└── material.docx
```

## Command shape and defaults

The agent entry points accept the same arguments:

```text
easysurvey <materials_dir> [--title "..."] [--pages N]
  [--min-refs N] [--max-refs N]
  [--max-figures N] [--max-tables N]
  [--review-type auto|conceptual_survey|scoping_review|systematic_review|narrative_review]
  [--out <workspace_dir>]
  [--stage structure|protocol|search|screen|align|synthesize|extract-images|artifacts|artifact-review|draft|review|audit|all]
```

`materials_dir` is required; every other parameter is optional.

| Option | Default | Meaning |
|---|---:|---|
| `--title` | synthesized | Working review title |
| `--pages` | `8` | Target page budget |
| `--min-refs` | `15` | Minimum included references |
| `--max-refs` | `40` | Maximum included references |
| `--max-figures` | `3` | Figure budget, not a quota |
| `--max-tables` | `4` | Table budget, not a quota |
| `--review-type` | `auto` | Review methodology |
| `--out` | `<materials_dir>/.easysurvey` | Workspace directory |
| `--stage` | `all` | Last stage to execute |

Example with a separate workspace:

```text
$easysurvey /data/project-materials \
  --out /data/project-review \
  --title "Agentic Multimodal Systems" \
  --pages 12 --min-refs 30 --max-refs 60 --stage all
```

## Workflow stages

Workspace intake always runs first. The top-level agent skill then executes the
named stages in order and stops after the requested `--stage`:

| Stage | Main result |
|---|---|
| intake | Scan materials, normalize budgets, extract rich Word content, and initialize the workspace |
| `structure` | Define scope, thesis, review questions, section hierarchy, and evidence gaps |
| `protocol` | Create the PRISMA-style search and screening protocol |
| `search` | Preserve seed references and expand only for coverage or budget gaps |
| `screen` | Record include/exclude decisions, evidence roles, depth, and risks |
| `align` | Align slides, transcripts, seed literature, and core-reading priorities |
| `synthesize` | Build the claim-evidence matrix and paragraph map |
| `extract-images` | Cache and quality-check selected slide/Word visual candidates |
| `artifacts` | Plan argument-carrying figures and tables with evidence provenance |
| `artifact-review` | Review structure, evidence, visual plans, and reconstruction records |
| `draft` | Adapt the LaTeX template and draft the literature review |
| `review` | Iterate breadth, depth, citations, structure, and rendered visuals |
| `audit` | Run the final workflow audit |
| `all` | Continue through all stages and strict verification |

The review loop is intentionally evidence-first: user materials establish scope
and framing, literature supports literature claims, and core references receive
deeper reading than ordinary background records.

## Workspace layout

The exact contents grow as stages complete, but the main structure is:

```text
<workspace>/
├── manifest.json
├── budget.json
├── template_profile.json              # when a LaTeX template is used
├── artifacts/
│   ├── review_structure.md
│   ├── prisma_protocol.md
│   ├── screening_database.csv|xlsx
│   ├── source_alignment_matrix.csv
│   ├── claim_evidence_matrix.md
│   ├── prose_plan_paragraph_map.md
│   ├── figure_table_manifest.md
│   ├── visual_evidence_map.md
│   ├── artifact_review_log.md
│   └── paper_notes/
├── extracted_images/
├── latex/
│   ├── main.tex
│   ├── references.bib
│   ├── sections/
│   ├── figures/
│   └── tables/
├── output/
│   └── review.pdf
└── audit_report.md
```

Not every file exists immediately after initialization. A newly initialized
workspace may pass the basic verifier with warnings because screening, search,
drafting, or author-owned declarations are not complete yet.

## Verification levels

Run the verifier against the workspace, not the materials directory:

```bash
python3 scripts/verify_workspace.py /path/to/workspace
python3 scripts/verify_workspace.py /path/to/workspace --strict
python3 scripts/verify_workspace.py /path/to/workspace --submission-ready
python3 scripts/verify_workspace.py /path/to/workspace --publication-ready
python3 scripts/verify_workspace.py /path/to/workspace --final-submit-ready
```

| Mode | Intended guarantee |
|---|---|
| basic | Workspace layout, core files, budgets, and basic consistency |
| `--strict` | Full workflow artifacts, structure, screening, citations, visual evidence, and review-loop completeness |
| `--submission-ready` | Journal-candidate structure, front matter, citation support, placeholder rejection, and submission metadata |
| `--publication-ready` | Stronger source alignment, reference understanding, core-reading evidence, and content-quality gates |
| `--final-submit-ready` | Final author metadata and declarations are complete; anonymous or unresolved author-owned fields become errors |

Warnings identify incomplete but recoverable work. Errors mean the requested
readiness claim is not yet supported and should not be reported as passing.

## Script reference

All scripts are deterministic and local unless a flag explicitly requests a
network action such as downloading core PDFs.

| Script | Purpose |
|---|---|
| `scan_materials.py <materials_dir>` | Print the classified material manifest |
| `init_workspace.py <materials_dir> [options]` | Initialize or refresh the EasySurvey workspace |
| `extract_docx_material.py <path>` | Extract normalized text, references, tables, and embedded Word visuals |
| `extract_slide_images.py <path>` | Select, render, reconstruct, and quality-check PDF slide visuals |
| `align_source_understanding.py <workspace>` | Align material channels and plan core-reference reading |
| `inspect_latex_template.py <template>` | Inspect a LaTeX directory or zip and write a template profile |
| `verify_workspace.py <workspace> [readiness flag]` | Validate the workspace at the requested readiness level |
| `export_codex_skills.py [--target ...]` | Install the source skills for Codex/OMX |
| `export_claude_plugin.py [--out ...]` | Build a Claude Code plugin directory from source |

Use `python3 <script> --help` for the exact CLI accepted by an individual
script.

## Instructions for an LLM or coding agent

When operating this repository or an EasySurvey workspace:

1. Do not ask the user to author a manifest or schema; scan the directory.
2. Run `init_workspace.py` before later stages.
3. Read `manifest.json`, `budget.json`, `artifacts/review_structure.md`, and any
   seed-reference artifacts before planning search or drafting.
4. Treat slides, transcripts, and notes as framing/context unless a claim is
   independently supported by literature.
5. Preserve user-supplied references first and record screening decisions.
6. Do not draft claims from a citation whose paper note does not support them.
7. Use only visual artifacts with recorded material provenance and passed
   quality review.
8. Render and inspect affected PDF pages before claiming visual readiness.
9. Run the verifier at the readiness level being claimed; do not equate a basic
   pass with publication or final-submission readiness.
10. Keep generated files inside the workspace unless the user explicitly asks
    for another output location.

The detailed execution contract lives in `skills/easysurvey/SKILL.md`; the
stage-specific skills under `skills/` are the authoritative workflow guidance.

## Troubleshooting

### The initial verifier warns that the screening database is empty

This is expected immediately after initialization. Run the search and screening
stages before using `--strict` or a publication-readiness mode.

### `screening_database.xlsx` was not created

Install `openpyxl`, or use the generated CSV file. The workflow does not require
Excel format.

### Slide extraction reports a missing command

Install a local Poppler toolchain and confirm `pdfinfo`, `pdftotext`, and
`pdftoppm` are available on `PATH`. Export non-PDF slide decks to PDF first.

### Visual reconstruction reports that Pillow or `pdflatex` is missing

Install Pillow for raster operations and a TeX distribution for TikZ/LaTeX
rendering. Basic intake and verification can still run without those optional
visual stages.

### A strict or publication check fails after basic verification passes

The modes make different claims. Read the reported errors, complete the missing
artifacts or evidence, append the required review pass, and rerun the same mode.

## Privacy and repository hygiene

- Core scripts do not read API configuration or require secrets.
- Agent-driven literature search may use the host agent's approved web tools;
  EasySurvey does not embed provider credentials.
- Materials and generated reviews remain in the selected workspace by default.
- `.easysurvey/`, experiments, runtime state, caches, temporary renders,
  credentials, and generated plugin bundles are ignored by Git.
- Do not force-add ignored workspaces, transcripts, downloaded papers, generated
  PDFs, or local credentials to this repository.

Before publishing repository changes, inspect the exact staged set:

```bash
git status --short --ignored
git diff --cached --stat
git diff --cached --check
git ls-files -ci --exclude-standard
```

The source of truth is `commands/*.md`, `skills/*/SKILL.md`, and `scripts/*.py`.
Generated Claude plugin files under `plugins/claude/` must be rebuilt, not
hand-edited or committed.

## Development

Run the public regression suite and the required workspace smoke test:

```bash
python3 -m py_compile scripts/*.py
python3 -m unittest discover -s tests -p 'test_easysurvey_workflow.py'

materials_dir="$(mktemp -d)"
python3 scripts/init_workspace.py "$materials_dir"
python3 scripts/verify_workspace.py "$materials_dir/.easysurvey"
```

The repository is licensed under Apache-2.0; see `LICENSE`.
