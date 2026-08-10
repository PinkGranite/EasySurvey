#!/usr/bin/env python3
"""Verify an EasySurvey workspace and write audit_report.md."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from easysurvey_common import read_json


REQUIRED_ARTIFACTS = [
    "review_structure.md",
    "prisma_protocol.md",
    "literature_search_plan.md",
    "reference_understanding_plan.md",
    "claim_evidence_matrix.md",
    "prose_plan_paragraph_map.md",
    "structure_material_alignment.md",
    "figure_table_manifest.md",
    "visual_evidence_map.md",
    "artifact_review_log.md",
    "review_iteration_log.md",
    "revision_log.md",
]

MATERIAL_EVIDENCE_TOKENS = (
    "slide",
    "slides",
    "ppt",
    "transcript",
    "literatures.md",
    "extracted_images",
    "extracted image",
    "literature list",
    "reference list",
    "source_alignment_matrix",
    "source alignment",
    "source material",
    "user material",
    "provided material",
    "deck",
)


def citation_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for match in re.finditer(r"\\cite\w*\*?(?:\[[^\]]*\])*\{([^}]*)\}", text, re.DOTALL):
        for key in match.group(1).replace("\n", "").split(","):
            key = key.strip()
            if key:
                keys.add(key)
    return keys


def bib_keys(text: str) -> set[str]:
    return set(re.findall(r"@\w+\s*\{\s*([^,\s]+)", text))


def citation_dump_paragraphs(text: str) -> list[str]:
    dumps: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        if r"\cite" not in paragraph:
            continue
        cite_groups = re.findall(r"\\cite\w*\*?(?:\[[^\]]*\])*\{([^}]*)\}", paragraph, re.DOTALL)
        key_count = 0
        for group in cite_groups:
            key_count += len([key for key in group.replace("\n", "").split(",") if key.strip()])
        if len(cite_groups) > 4 or key_count > 12:
            dumps.append(" ".join(paragraph.split()))
    return dumps


def body_page_count(workspace: Path) -> int | None:
    latex = workspace / "latex"
    if not latex.exists():
        return None
    for aux in sorted(latex.rglob("*.aux")):
        text = aux.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"\\newlabel\{easysurvey:end-body\}\{\{[^}]*\}\{(\d+)\}", text)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                return None
    return None


def read_screening_database(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    xlsx = path / "artifacts" / "screening_database.xlsx"
    csv_path = path / "artifacts" / "screening_database.csv"
    if xlsx.exists():
        try:
            from openpyxl import load_workbook  # type: ignore

            wb = load_workbook(xlsx, read_only=True, data_only=True)
            ws = wb["Records"]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return [], [], "xlsx"
            headers = [str(value or "") for value in rows[0]]
            records = [
                {headers[idx]: str(value or "") for idx, value in enumerate(row)}
                for row in rows[1:]
            ]
            return headers, records, "xlsx"
        except Exception:
            return [], [], "xlsx-unreadable"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = list(reader.fieldnames or [])
            return headers, list(reader), "csv"
    return [], [], "missing"


def count_screening_records(path: Path) -> tuple[int, str]:
    _, rows, kind = read_screening_database(path)
    return len(rows), kind


def latex_text(workspace: Path) -> str:
    latex = workspace / "latex"
    if not latex.exists():
        return ""
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in latex.rglob("*.tex"))


def figure_table_labels_from_latex(workspace: Path) -> set[str]:
    labels: set[str] = set()
    latex = workspace / "latex"
    if not latex.exists():
        return labels
    for path in latex.rglob("*.tex"):
        text = path.read_text(encoding="utf-8", errors="replace")
        labels.update(re.findall(r"\\label\{((?:fig|tab):[^}]+)\}", text))
    return labels


def figure_table_labels_from_manifest(workspace: Path) -> set[str]:
    manifest_path = workspace / "artifacts" / "figure_table_manifest.md"
    if not manifest_path.exists():
        return set()
    text = manifest_path.read_text(encoding="utf-8", errors="replace")
    labels = set(re.findall(r"`((?:fig|tab):[^`]+)`", text))
    labels.update(re.findall(r"\b((?:fig|tab):[A-Za-z0-9_.:-]+)", text))
    return labels


def normalize_markdown_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def read_markdown_table(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    rows: list[dict[str, str]] = []
    header: list[str] | None = None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not (line.startswith("|") and line.endswith("|")):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells):
            continue
        if header is None:
            header = [normalize_markdown_header(cell) for cell in cells]
            continue
        if len(cells) < len(header):
            cells.extend([""] * (len(header) - len(cells)))
        rows.append({header[idx]: cells[idx] for idx in range(len(header))})
    return rows


def table_value(row: dict[str, str], *names: str) -> str:
    for name in names:
        value = row.get(name)
        if value is not None:
            return value.strip()
    return ""


def review_structure_section_titles(workspace: Path) -> list[str]:
    """Extract the final numbered survey sections when review_structure records them."""
    path = workspace / "artifacts" / "review_structure.md"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        r"^##\s+Submission-Oriented Structure\s*$\n(?P<body>.*?)(?=^##\s+|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not match:
        return []
    titles: list[str] = []
    for line in match.group("body").splitlines():
        item = re.match(r"\s*\d+\.\s+(.+?)\s*$", line)
        if item:
            titles.append(item.group(1))
    return titles


def normalize_section_title(value: str) -> str:
    value = value.strip().strip("`")
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def contains_material_evidence_token(value: str) -> bool:
    lowered = value.lower()
    return any(token in lowered for token in MATERIAL_EVIDENCE_TOKENS)


def manifest_has_slide_deck(manifest: dict) -> bool:
    materials = manifest.get("materials", []) if isinstance(manifest, dict) else []
    return any(item.get("kind") == "slide_deck" for item in materials)


def extraction_manifest_exists(workspace: Path, manifest: dict) -> bool:
    if (workspace / "extracted_images" / "extraction_manifest.json").exists():
        return True
    source_dir = manifest.get("source_dir", "") if isinstance(manifest, dict) else ""
    if not source_dir:
        return False
    source_path = Path(source_dir)
    if not source_path.is_absolute():
        source_path = workspace / source_path
    return (source_path / ".easysurvey" / "extracted_images" / "extraction_manifest.json").exists()


def is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    return lowered in {"", "tbd", "todo", "none", "n/a", "na", "generic"} or "to be refined" in lowered


def abstract_text(text: str) -> str:
    match = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", text, re.DOTALL)
    if match:
        return match.group(1)
    match = re.search(r"\\abstract\{([^}]*)\}", text, re.DOTALL)
    return match.group(1) if match else ""


def normalized_paragraphs(text: str) -> list[str]:
    paragraphs: list[str] = []
    for raw in re.split(r"\n\s*\n+", text):
        cleaned = re.sub(r"\\cite\w*\*?(?:\[[^\]]*\])*\{[^}]*\}", "", raw)
        cleaned = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?(?:\{([^}]*)\})?", r"\1", cleaned)
        cleaned = re.sub(r"[^a-zA-Z0-9 ]+", " ", cleaned).lower()
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned.split()) >= 35:
            paragraphs.append(cleaned)
    return paragraphs


def repeated_paragraphs(text: str) -> list[str]:
    counts: dict[str, int] = {}
    for paragraph in normalized_paragraphs(text):
        counts[paragraph] = counts.get(paragraph, 0) + 1
    return sorted(paragraph for paragraph, count in counts.items() if count > 1)


def prose_paragraphs(block: str) -> list[str]:
    """Return substantive prose paragraphs from a LaTeX section body."""
    paragraphs: list[str] = []
    command_only = re.compile(
        r"^\\(?:input|label|begin|end|caption|centering|small|footnotesize|subsection|subsubsection)\b"
    )
    for raw in re.split(r"\n\s*\n+", block):
        chunk = raw.strip()
        if not chunk:
            continue
        lines = []
        for line in chunk.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("%"):
                continue
            if command_only.match(stripped) and len(stripped.split()) <= 8:
                continue
            lines.append(stripped)
        cleaned = " ".join(lines).strip()
        if not cleaned:
            continue
        cleaned = re.sub(r"\\cite\w*\*?(?:\[[^\]]*\])*\{[^}]*\}", "", cleaned)
        cleaned = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?(?:\{([^}]*)\})?", r"\1", cleaned)
        if len(re.findall(r"[A-Za-z0-9]+", cleaned)) >= 35:
            paragraphs.append(cleaned)
    return paragraphs


def latex_command_arg(text: str, command: str) -> str:
    match = re.search(rf"\\{re.escape(command)}(?:\[[^\]]*\])?\{{([^}}]*)\}}", text, re.DOTALL)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


def included_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [row for row in rows if row.get("final_decision", "").strip().lower() == "include"]


def section_blocks(tex_text: str) -> list[tuple[str, str]]:
    matches = list(re.finditer(r"\\section\{([^}]*)\}", tex_text))
    blocks: list[tuple[str, str]] = []
    for idx, match in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(tex_text)
        blocks.append((match.group(1), tex_text[match.end() : end]))
    return blocks


def introduction_paragraph_count(tex_text: str) -> int | None:
    for section_title, block in section_blocks(tex_text):
        if section_title.strip().lower() == "introduction":
            return len(prose_paragraphs(block))
    return None


def section_allowed_roles(title: str) -> set[str] | None:
    normalized = title.strip().lower()
    if normalized in {
        "introduction",
        "review method and corpus construction",
        "review method and evidence base",
        "research agenda and conclusion",
    }:
        return None
    if "taxonomy" in normalized:
        return {"domain_systems", "research_agents", "human_collaboration", "evaluation", "harness", "governance"}
    if "core mechanisms" in normalized or "mechanisms:" in normalized:
        return {"ideation", "research_agents", "domain_systems", "harness", "evaluation"}
    if "evaluation, infrastructure, and failure modes" in normalized:
        return {
            "domain_systems",
            "evaluation",
            "governance",
            "harness",
            "human_collaboration",
            "peer_review",
            "research_agents",
        }
    if "cross-cutting synthesis" in normalized:
        return None
    if "core technologies" in normalized:
        return {"ideation", "research_agents", "domain_systems", "harness", "evaluation", "governance"}
    if "benchmarks, human-ai relations, and scientific infrastructure" in normalized:
        return {
            "domain_systems",
            "evaluation",
            "governance",
            "harness",
            "human_collaboration",
            "peer_review",
            "research_agents",
        }
    if "evaluation" in normalized or "evidence" in normalized or "domain constraints" in normalized:
        return {"evaluation", "research_agents", "domain_systems", "governance", "peer_review"}
    if "human" in normalized or "peer review" in normalized or "infrastructure" in normalized:
        return {"human_collaboration", "peer_review", "governance", "research_agents"}
    return None


def verify_submission_ready(
    workspace: Path,
    errors: list[str],
    warnings: list[str],
    db_headers: list[str],
    db_rows: list[dict[str, str]],
    ref_count: int,
    *,
    final_submit_ready: bool = False,
) -> None:
    """Apply professional-submission checks beyond workflow completeness."""
    tex_text = latex_text(workspace)
    refs_path = workspace / "latex" / "references.bib"
    refs_text = refs_path.read_text(encoding="utf-8", errors="replace") if refs_path.exists() else ""
    budget = read_json(workspace / "budget.json") if (workspace / "budget.json").exists() else {}
    metadata_path = workspace / "submission_metadata.json"

    placeholder_tokens = [
        "Example Seed Corpus",
        "Seed literature record",
        "targeted seed evidence",
        "metadata-level notes",
        "metadata level notes",
        "review workspace",
        "workflow validation",
    ]
    for token in placeholder_tokens:
        if token.lower() in refs_text.lower() or token.lower() in tex_text.lower():
            errors.append(f"submission mode: placeholder or workflow language remains: {token!r}")

    synthesis_smells = [
        "the screened corpus is used as follows",
        "the corpus coverage is as follows",
        "corpus evidence map",
        "evidence roles used in this review",
        "records support claims about",
        "these roles matter because the reviewed literature",
        "evidence is represented by",
        "category-by-category bibliography",
    ]
    tex_lower = tex_text.lower()
    for phrase in synthesis_smells:
        if phrase in tex_lower:
            errors.append(
                f"submission mode: manuscript contains citation-inventory prose instead of synthesis: {phrase!r}"
            )
    for paragraph in citation_dump_paragraphs(tex_text)[:5]:
        errors.append(f"submission mode: citation-dump paragraph detected: {paragraph[:160]}...")

    figures = workspace / "latex" / "figures"
    tables = workspace / "latex" / "tables"
    taxonomy_path = figures / "taxonomy_flow.tex"
    if taxonomy_path.exists():
        taxonomy_text = taxonomy_path.read_text(encoding="utf-8", errors="replace").lower()
        simple_taxonomy_markers = [
            "domain tools",
            "research\\\\copilots",
            "closed-loop\\\\research agents",
            "scientific\\\\infrastructure",
        ]
        if all(marker in taxonomy_text for marker in simple_taxonomy_markers):
            errors.append("submission mode: taxonomy figure is a simplistic linear box chain")
    corpus_profile_path = tables / "corpus_profile.tex"
    if corpus_profile_path.exists():
        corpus_profile = corpus_profile_path.read_text(encoding="utf-8", errors="replace").lower()
        if "function in the survey" in corpus_profile and "evidence role" in corpus_profile:
            errors.append("submission mode: corpus table only lists cluster/function/evidence role")
    if isinstance(budget.get("target_pages"), int) and budget["target_pages"] >= 12:
        if r"\input{tables/mechanism_matrix}" not in tex_text:
            errors.append("submission mode: full-length survey is missing a mechanism/evidence matrix table")

    title = latex_command_arg(tex_text, "title")
    author = latex_command_arg(tex_text, "author")
    if not title:
        errors.append("submission mode: missing LaTeX title")
    if not author:
        errors.append("submission mode: missing LaTeX author block")
    if "anonymous authors" not in author.lower() and " and " not in author.lower() and "," not in author:
        warnings.append("submission mode: author block may be incomplete for journal submission")
    if "textbf{Keywords:" not in tex_text and r"\keywords{" not in tex_text:
        errors.append("submission mode: missing keywords front matter")
    if not metadata_path.exists():
        errors.append("submission mode: missing submission_metadata.json")
        metadata = {}
    else:
        metadata = read_json(metadata_path)
        if not metadata.get("keywords"):
            errors.append("submission mode: submission_metadata.json missing keywords")
        if not metadata.get("article_type"):
            errors.append("submission mode: submission_metadata.json missing article_type")
        if final_submit_ready:
            if metadata.get("author_mode") == "anonymous_review_draft":
                errors.append("final-submit mode: anonymous_review_draft author_mode is not final submit-ready")
            if metadata.get("declarations_require_author_confirmation"):
                errors.append("final-submit mode: author-owned declarations still require confirmation")
            for field in (
                "author",
                "data_availability",
                "competing_interests",
                "funding",
                "author_contributions",
                "acknowledgements",
            ):
                if not str(metadata.get(field, "")).strip():
                    errors.append(f"final-submit mode: submission_metadata.json missing {field!r}")
    has_author_placeholder = "to be supplied by the submitting author" in tex_text.lower() or bool(
        metadata.get("declarations_require_author_confirmation")
    )
    if has_author_placeholder:
        if final_submit_ready:
            errors.append("final-submit mode: author-owned declaration placeholders remain")
        else:
            warnings.append("submission mode: author-owned declaration fields still require submitting-author confirmation")
    if final_submit_ready and "anonymous authors" in author.lower():
        errors.append("final-submit mode: anonymous author block remains")

    section_count = tex_text.count(r"\section{")
    subsection_count = tex_text.count(r"\subsection{")
    target_pages = budget.get("target_pages")
    max_subsections = 18
    if isinstance(target_pages, int) and target_pages >= 18:
        max_subsections = 26
    elif isinstance(target_pages, int) and target_pages <= 12:
        max_subsections = 12
    if section_count < 5:
        errors.append(f"submission mode: manuscript has only {section_count} sections")
    if section_count > 10:
        errors.append(f"submission mode: manuscript has {section_count} sections; expected a focused journal structure")
    if subsection_count > max_subsections:
        errors.append(
            f"submission mode: manuscript has {subsection_count} subsections; expected at most {max_subsections}"
        )
    intro_count = introduction_paragraph_count(tex_text)
    if intro_count is not None and intro_count > 7:
        errors.append(
            "submission mode: Introduction has "
            f"{intro_count} substantive paragraphs; expected at most 7 consolidated paragraphs"
        )

    repeats = repeated_paragraphs(tex_text)
    for paragraph in repeats[:5]:
        errors.append(f"submission mode: repeated long paragraph detected: {paragraph[:120]}...")
    if len(repeats) > 5:
        errors.append(f"submission mode: {len(repeats) - 5} additional repeated long paragraphs detected")

    cited = citation_keys(tex_text)
    bib = bib_keys(refs_text)
    if bib:
        unused = sorted(bib - cited)
        if len(unused) > max(3, len(bib) // 5):
            warnings.append(
                f"submission mode: {len(unused)} bibliography entries are not cited in the manuscript; "
                "unused .bib records are allowed, but the rendered bibliography will include only cited references"
            )
    if cited and ref_count and len(cited) < min(ref_count, 40):
        warnings.append(
            f"submission mode: manuscript cites {len(cited)} unique references; check whether coverage is broad enough"
        )

    required_submission_fields = {
        "metadata_source",
        "active_search_query",
        "metadata_url",
        "abstract_or_summary",
        "evidence_claim",
        "claim_boundary",
        "manuscript_use",
    }
    missing_submission_fields = sorted(required_submission_fields - set(db_headers))
    for field in missing_submission_fields:
        errors.append(f"submission mode: screening database missing {field!r} column")

    support_map = workspace / "artifacts" / "citation_support_map.md"
    if not support_map.exists():
        errors.append("submission mode: missing citation_support_map.md")
        support_text = ""
    else:
        support_text = support_map.read_text(encoding="utf-8", errors="replace")

    active_rows = included_rows(db_rows)
    if not active_rows:
        errors.append("submission mode: no included records")
        return

    weak_depth = {"", "targeted", "metadata", "metadata_only", "seed_only", "online_only"}
    weak_status = {"", "unavailable", "online_only", "seed_only"}
    understood = 0
    active_searched = 0
    evidence_claims: list[str] = []
    claim_boundaries: list[str] = []
    for idx, row in enumerate(active_rows, start=1):
        depth = row.get("evidence_reading_depth", "").strip().lower()
        status = row.get("full_text_status", "").strip().lower()
        metadata_source = row.get("metadata_source", "").strip().lower()
        metadata_url = row.get("metadata_url", "").strip()
        query = row.get("active_search_query", "").strip()
        summary = row.get("abstract_or_summary", "").strip()
        evidence_claim = row.get("evidence_claim", "").strip()
        boundary = row.get("claim_boundary", "").strip()
        manuscript_use_value = row.get("manuscript_use", "").strip()
        citation_key = row.get("citation_key", "").strip()
        if depth not in weak_depth and ("abstract" in depth or "full" in depth or "verified" in depth):
            understood += 1
        if metadata_source and metadata_source not in {"seed", "user_seed"} and query and metadata_url:
            active_searched += 1
        if evidence_claim:
            evidence_claims.append(evidence_claim)
        if boundary:
            claim_boundaries.append(boundary)
        if depth in weak_depth:
            errors.append(f"submission mode: included record {idx} has weak reading depth: {depth!r}")
        if status in weak_status:
            errors.append(f"submission mode: included record {idx} has weak full_text_status: {status!r}")
        if not metadata_url:
            errors.append(f"submission mode: included record {idx} missing metadata_url")
        if not summary or len(summary) < 120:
            errors.append(f"submission mode: included record {idx} missing substantive abstract_or_summary")
        if not evidence_claim or len(evidence_claim) < 60:
            errors.append(f"submission mode: included record {idx} missing substantive evidence_claim")
        if not boundary or len(boundary) < 60:
            errors.append(f"submission mode: included record {idx} missing substantive claim_boundary")
        if not manuscript_use_value:
            errors.append(f"submission mode: included record {idx} missing manuscript_use")
        if citation_key and support_text and citation_key not in support_text:
            errors.append(f"submission mode: citation_support_map.md missing citation key {citation_key!r}")
        artifact = row.get("understanding_artifact", "").strip()
        if artifact:
            artifact_path = Path(artifact)
            if not artifact_path.is_absolute():
                artifact_path = workspace / artifact_path
            if artifact_path.exists():
                note_text = artifact_path.read_text(encoding="utf-8", errors="replace")
                for token in ("## Supported Use", "## Claim Boundary", "## Use In Survey"):
                    if token not in note_text:
                        errors.append(
                            f"submission mode: understanding artifact for record {idx} missing {token!r}"
                        )
    required_understood = max(1, int(0.85 * len(active_rows)))
    if understood < required_understood:
        errors.append(
            f"submission mode: only {understood}/{len(active_rows)} included records have abstract/full-text understanding depth"
        )
    if active_searched < int(0.75 * len(active_rows)):
        errors.append(
            f"submission mode: only {active_searched}/{len(active_rows)} included records have active-search metadata"
        )
    if len(active_rows) >= 10:
        unique_claims = len(set(evidence_claims))
        unique_boundaries = len(set(claim_boundaries))
        min_unique = int(0.75 * len(active_rows))
        if unique_claims < min_unique:
            errors.append(
                "submission mode: citation support is too generic; "
                f"only {unique_claims}/{len(active_rows)} included records have distinct evidence_claim values"
            )
        if unique_boundaries < min_unique:
            errors.append(
                "submission mode: citation boundaries are too generic; "
                f"only {unique_boundaries}/{len(active_rows)} included records have distinct claim_boundary values"
            )

    role_by_key = {
        row.get("citation_key", "").strip(): row.get("evidence_role", "").strip()
        for row in active_rows
        if row.get("citation_key", "").strip()
    }
    for section_title, block in section_blocks(tex_text):
        allowed = section_allowed_roles(section_title)
        if allowed is None:
            continue
        for key in sorted(citation_keys(block)):
            role = role_by_key.get(key)
            if role and role not in allowed:
                errors.append(
                    "submission mode: citation role mismatch in "
                    f"section {section_title!r}: {key} has role {role!r}, allowed {sorted(allowed)}"
                )


def read_source_alignment_matrix(workspace: Path) -> tuple[list[str], list[dict[str, str]], str]:
    csv_path = workspace / "artifacts" / "source_alignment_matrix.csv"
    if not csv_path.exists():
        return [], [], "missing"
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader), "csv"


def verify_publication_ready(
    workspace: Path,
    errors: list[str],
    warnings: list[str],
    manifest: dict,
    db_rows: list[dict[str, str]],
) -> None:
    """Apply a content-quality gate for publishable survey drafts."""
    materials = manifest.get("materials", []) if isinstance(manifest, dict) else []
    has_slide = any(item.get("kind") == "slide_deck" for item in materials)
    has_transcript = any(item.get("kind") == "transcript" for item in materials)
    has_refs = any(
        item.get("kind") in {"reference_list", "bibliography"}
        or item.get("role") in {"user_seed_literature", "literature_records"}
        for item in materials
    )

    headers, rows, kind = read_source_alignment_matrix(workspace)
    if kind == "missing":
        errors.append("publication mode: missing source_alignment_matrix.csv")
        return
    if not rows:
        errors.append("publication mode: source_alignment_matrix.csv has no rows")
        return

    required_fields = {
        "citation_key",
        "title",
        "evidence_role",
        "source_section",
        "alignment_status",
        "user_understanding",
        "core_reference",
        "reading_requirement",
        "understanding_basis",
        "core_pdf_path",
    }
    missing_alignment_fields = sorted(required_fields - set(headers))
    for field in missing_alignment_fields:
        errors.append(f"publication mode: source_alignment_matrix.csv missing {field!r} column")
    if missing_alignment_fields:
        return

    included = included_rows(db_rows)
    included_keys = {
        row.get("citation_key", "").strip()
        for row in included
        if row.get("citation_key", "").strip()
    }
    aligned_keys = {
        row.get("citation_key", "").strip()
        for row in rows
        if row.get("citation_key", "").strip()
    }
    missing_keys = sorted(included_keys - aligned_keys)
    for key in missing_keys[:10]:
        errors.append(f"publication mode: included citation {key!r} is missing from source_alignment_matrix.csv")
    if len(missing_keys) > 10:
        errors.append(f"publication mode: {len(missing_keys) - 10} more included citations lack source alignment")

    user_material_basis = 0
    weak_alignment = 0
    core_rows: list[dict[str, str]] = []
    core_with_full_text = 0
    row_by_key = {row.get("citation_key", "").strip(): row for row in included}
    for idx, row in enumerate(rows, start=1):
        key = row.get("citation_key", "").strip()
        source_section = row.get("source_section", "").strip()
        status = row.get("alignment_status", "").strip().lower()
        understanding = row.get("user_understanding", "").strip()
        basis = row.get("understanding_basis", "").strip().lower()
        requirement = row.get("reading_requirement", "").strip().lower()
        is_core = row.get("core_reference", "").strip().lower() in {"yes", "true", "1"}
        if "user_material" in basis or "user understanding" in requirement or understanding:
            user_material_basis += 1
        if has_refs and not source_section:
            errors.append(f"publication mode: aligned row {idx} missing source_section")
        if not understanding or len(understanding) < 100:
            errors.append(f"publication mode: aligned row {idx} missing substantive user_understanding")
        if status in {"", "weak_or_unaligned", "unaligned"}:
            weak_alignment += 1
        if is_core:
            core_rows.append(row)
            pdf_rel = row.get("core_pdf_path", "").strip()
            pdf_exists = bool(pdf_rel and (workspace / pdf_rel).exists())
            full_basis = "full_text" in basis or "full text" in basis
            db_depth = row_by_key.get(key, {}).get("evidence_reading_depth", "").lower()
            if "core" not in requirement:
                errors.append(f"publication mode: core row {idx} missing core reading requirement")
            if pdf_exists and (full_basis or "full" in db_depth):
                core_with_full_text += 1
            else:
                errors.append(
                    "publication mode: core reference "
                    f"{key or idx!r} lacks targeted full-text/deep-reading evidence"
                )

        artifact = row_by_key.get(key, {}).get("understanding_artifact", "").strip()
        if artifact:
            note_path = Path(artifact)
            if not note_path.is_absolute():
                note_path = workspace / note_path
            if note_path.exists():
                note_text = note_path.read_text(encoding="utf-8", errors="replace")
                for token in ("## Source Alignment", "## User Understanding From Materials"):
                    if token not in note_text:
                        errors.append(
                            f"publication mode: understanding artifact for {key!r} missing {token!r}"
                        )
                if is_core and "## Core Reading Requirement" not in note_text:
                    errors.append(
                        f"publication mode: core understanding artifact for {key!r} missing core-reading section"
                    )

    if has_slide and weak_alignment > max(2, len(rows) // 10):
        errors.append(
            f"publication mode: {weak_alignment}/{len(rows)} references have weak source alignment despite slide materials"
        )
    if has_transcript and user_material_basis < int(0.80 * len(rows)):
        errors.append(
            "publication mode: too few references combine literature evidence with user-material understanding "
            f"({user_material_basis}/{len(rows)})"
        )

    min_core = min(len(rows), max(6, int(0.10 * len(rows))))
    if len(core_rows) < min_core:
        errors.append(
            f"publication mode: only {len(core_rows)} core references marked; expected at least {min_core}"
        )
    if core_rows and core_with_full_text < len(core_rows):
        warnings.append(
            f"publication mode: {core_with_full_text}/{len(core_rows)} core references have verified full-text artifacts"
        )

    for artifact_name, required_tokens in {
        "core_reference_reading_plan.md": ["Core references selected", "Full-text artifact"],
        "source_alignment_matrix.md": ["Source Alignment Matrix", "Workshop materials provide storyline"],
    }.items():
        artifact_path = workspace / "artifacts" / artifact_name
        if not artifact_path.exists():
            errors.append(f"publication mode: missing artifact: {artifact_name}")
            continue
        text = artifact_path.read_text(encoding="utf-8", errors="replace")
        for token in required_tokens:
            if token not in text:
                errors.append(f"publication mode: {artifact_name} missing {token!r}")

    review_log = workspace / "artifacts" / "review_iteration_log.md"
    if review_log.exists():
        review_text = review_log.read_text(encoding="utf-8", errors="replace").lower()
        if (
            "source alignment" not in review_text
            and "source grounding" not in review_text
            and "source-grounding" not in review_text
        ):
            errors.append(
                "publication mode: review_iteration_log.md missing "
                "'source alignment'/'source grounding' review evidence"
            )
        if "core reference" not in review_text:
            errors.append("publication mode: review_iteration_log.md missing 'core reference' review evidence")


def verify_artifact_review_loop(workspace: Path, errors: list[str], *, mode: str) -> None:
    """Require review evidence for structure, evidence, and visual artifacts."""
    path = workspace / "artifacts" / "artifact_review_log.md"
    if not path.exists():
        errors.append(f"{mode} mode: missing artifact_review_log.md")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    lowered = text.lower()
    pass_count = len(re.findall(r"^##\s+(?:pass|iteration)\s+\d+", text, re.MULTILINE | re.IGNORECASE))
    if pass_count < 2:
        errors.append(f"{mode} mode: artifact_review_log.md must contain at least 2 artifact review passes")
    for token in (
        "review_structure.md",
        "structure_material_alignment.md",
        "claim_evidence_matrix.md",
        "prose_plan_paragraph_map.md",
        "figure_table_manifest.md",
        "visual_evidence_map.md",
    ):
        if token not in text:
            errors.append(f"{mode} mode: artifact_review_log.md missing review target {token!r}")
    for section in ("Structure", "Evidence", "Figures", "Tables", "Revision actions"):
        if section.lower() not in lowered:
            errors.append(f"{mode} mode: artifact_review_log.md missing {section!r} review evidence")
    if "approved" not in lowered and "accepted" not in lowered:
        errors.append(f"{mode} mode: artifact_review_log.md has no approved/accepted review outcome")
    for placeholder in ("tbd", "unchecked", "not reviewed"):
        if placeholder in lowered:
            errors.append(f"{mode} mode: artifact_review_log.md contains unresolved placeholder {placeholder!r}")


def verify_visual_evidence_map(workspace: Path, errors: list[str], *, mode: str) -> None:
    """Require material-derived evidence for every generated figure/table."""
    actual_labels = figure_table_labels_from_latex(workspace)
    manifest_labels = figure_table_labels_from_manifest(workspace)
    labels_to_check = actual_labels or manifest_labels
    if not labels_to_check:
        return

    path = workspace / "artifacts" / "visual_evidence_map.md"
    if not path.exists():
        errors.append(f"{mode} mode: missing visual_evidence_map.md")
        return

    rows = read_markdown_table(path)
    if not rows:
        errors.append(f"{mode} mode: visual_evidence_map.md has no parseable evidence table")
        return

    rows_by_label: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        label = table_value(row, "artifact_label", "label", "latex_label").strip("` ")
        if label:
            rows_by_label.setdefault(label, []).append(row)

    missing_from_manifest = sorted(actual_labels - manifest_labels)
    for label in missing_from_manifest:
        errors.append(f"{mode} mode: generated visual/table label {label!r} is missing from figure_table_manifest.md")

    for label in sorted(labels_to_check):
        label_rows = rows_by_label.get(label, [])
        if not label_rows:
            errors.append(f"{mode} mode: visual_evidence_map.md missing row for {label!r}")
            continue
        for row_idx, row in enumerate(label_rows, start=1):
            source = table_value(row, "material_source", "source_material", "source", "provided_material")
            evidence = table_value(
                row,
                "evidence_from_materials",
                "material_evidence",
                "provided_material_evidence",
                "evidence",
            )
            implication = table_value(row, "design_implication", "visual_decision", "table_decision", "encoding")
            status = table_value(row, "review_status", "status", "artifact_review_status").lower()
            row_label = f"{label!r} row {row_idx}"
            if is_placeholder(source) or not contains_material_evidence_token(source):
                errors.append(
                    f"{mode} mode: visual_evidence_map.md {row_label} lacks a provided-material source"
                )
            if is_placeholder(evidence) or len(evidence) < 40:
                errors.append(
                    f"{mode} mode: visual_evidence_map.md {row_label} lacks substantive material evidence"
                )
            if is_placeholder(implication) or len(implication) < 35:
                errors.append(
                    f"{mode} mode: visual_evidence_map.md {row_label} lacks a substantive design implication"
                )
            if "approved" not in status and "accepted" not in status:
                errors.append(
                    f"{mode} mode: visual_evidence_map.md {row_label} lacks approved review status"
                )


def verify_structure_material_alignment(workspace: Path, errors: list[str], *, mode: str) -> None:
    """Require section-level alignment between the final outline and user materials."""
    path = workspace / "artifacts" / "structure_material_alignment.md"
    if not path.exists():
        errors.append(f"{mode} mode: missing structure_material_alignment.md")
        return

    rows = read_markdown_table(path)
    if not rows:
        errors.append(f"{mode} mode: structure_material_alignment.md has no parseable alignment table")
        return

    sections_seen: list[str] = []
    for row_idx, row in enumerate(rows, start=1):
        section = table_value(row, "survey_section", "section", "manuscript_section")
        source = table_value(row, "ppt_material_source", "material_source", "source", "provided_material")
        alignment = table_value(
            row,
            "alignment_use_in_outline",
            "alignment_use",
            "outline_alignment",
            "material_evidence",
            "evidence_from_materials",
        )
        evidence = table_value(row, "evidence_artifacts", "artifact_evidence", "evidence")
        status = table_value(row, "review_status", "status", "alignment_status").lower()
        row_label = f"row {row_idx}"
        if is_placeholder(section):
            errors.append(f"{mode} mode: structure_material_alignment.md {row_label} missing survey section")
        else:
            sections_seen.append(normalize_section_title(section))
        if is_placeholder(source) or not contains_material_evidence_token(source):
            errors.append(
                f"{mode} mode: structure_material_alignment.md {row_label} lacks a provided-material source"
            )
        if is_placeholder(alignment) or len(alignment) < 50:
            errors.append(
                f"{mode} mode: structure_material_alignment.md {row_label} lacks substantive outline alignment"
            )
        if is_placeholder(evidence) or len(evidence) < 40:
            errors.append(
                f"{mode} mode: structure_material_alignment.md {row_label} lacks reviewable evidence artifacts"
            )
        if "approved" not in status and "accepted" not in status and "aligned" not in status:
            errors.append(
                f"{mode} mode: structure_material_alignment.md {row_label} lacks approved alignment status"
            )

    expected_sections = review_structure_section_titles(workspace)
    for expected in expected_sections:
        normalized = normalize_section_title(expected)
        if normalized and normalized not in sections_seen:
            errors.append(
                f"{mode} mode: structure_material_alignment.md missing final section {expected!r}"
            )


def docx_candidate_ids_from_visual_map(workspace: Path) -> set[str]:
    path = workspace / "artifacts" / "visual_evidence_map.md"
    if not path.exists():
        return set()
    text = path.read_text(encoding="utf-8", errors="replace")
    return set(re.findall(r"\bdocx\d+_i\d+\b", text))


def visual_reconstruction_candidates(workspace: Path) -> dict[str, dict]:
    candidates: dict[str, dict] = {}
    source_materials = workspace / "artifacts" / "source_materials"
    for manifest_path in source_materials.glob("*/visual_reconstruction_manifest.json"):
        manifest = read_json(manifest_path)
        for row in manifest.get("candidates", []) if isinstance(manifest, dict) else []:
            candidate_id = str(row.get("candidate_id", "")).strip()
            if candidate_id:
                copied = dict(row)
                copied["_manifest_path"] = str(manifest_path.relative_to(workspace))
                candidates[candidate_id] = copied
    return candidates


def verify_word_visual_reconstruction(workspace: Path, errors: list[str], *, mode: str) -> None:
    """Require retained Word-derived visuals to have reconstruction evidence."""
    used_ids = docx_candidate_ids_from_visual_map(workspace)
    if not used_ids:
        return
    candidates = visual_reconstruction_candidates(workspace)
    if not candidates:
        errors.append(
            f"{mode} mode: visual_evidence_map.md uses Word image candidates but no visual_reconstruction_manifest.json exists"
        )
        return
    for candidate_id in sorted(used_ids):
        row = candidates.get(candidate_id)
        if not row:
            errors.append(
                f"{mode} mode: visual_evidence_map.md uses {candidate_id} but reconstruction manifest has no matching candidate"
            )
            continue
        usability = str(row.get("usability_status", "")).strip().lower()
        strategy = str(row.get("reconstruction_strategy") or row.get("recommended_strategy") or "").strip()
        review = str(row.get("review_status", "")).strip().lower()
        manuscript_paths = [str(path).strip() for path in row.get("manuscript_source_paths", []) if str(path).strip()]
        output_paths = [str(path).strip() for path in row.get("reconstructed_output_paths", []) if str(path).strip()]
        visual_review = str(row.get("post_render_visual_review", "")).strip().lower()
        if not usability or usability in {"needs_agent_review", "pending", "source_only"}:
            errors.append(f"{mode} mode: {candidate_id} lacks a completed usability decision")
        if not strategy:
            errors.append(f"{mode} mode: {candidate_id} lacks a reconstruction strategy")
        if "approved" not in review and "accepted" not in review and "used" not in review:
            errors.append(f"{mode} mode: {candidate_id} lacks approved reconstruction review status")
        if not manuscript_paths:
            errors.append(f"{mode} mode: {candidate_id} lacks manuscript_source_paths")
        if not output_paths:
            errors.append(f"{mode} mode: {candidate_id} lacks reconstructed_output_paths")
        if visual_review and "pass" not in visual_review and "approved" not in visual_review:
            errors.append(f"{mode} mode: {candidate_id} post-render visual review is not approved/pass")
        for path_value in manuscript_paths + output_paths:
            path = Path(path_value)
            if not path.is_absolute():
                path = workspace / path
            if not path.exists():
                errors.append(f"{mode} mode: {candidate_id} reconstruction path does not exist: {path_value}")


def verify(
    workspace: Path,
    *,
    strict: bool = False,
    submission_ready: bool = False,
    final_submit_ready: bool = False,
    publication_ready: bool = False,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    manifest_path = workspace / "manifest.json"
    budget_path = workspace / "budget.json"
    if not manifest_path.exists():
        errors.append("missing manifest.json")
        manifest = {}
    else:
        manifest = read_json(manifest_path)
    if not budget_path.exists():
        errors.append("missing budget.json")
        budget = {}
    else:
        budget = read_json(budget_path)

    title = str(budget.get("title") or "").strip()
    if not title:
        errors.append("budget title is empty")
    if "parameter_sources" not in budget:
        errors.append("budget missing parameter_sources")

    for name in REQUIRED_ARTIFACTS:
        path = workspace / "artifacts" / name
        if not path.exists():
            errors.append(f"missing artifact: {name}")
        elif path.stat().st_size == 0:
            errors.append(f"empty artifact: {name}")

    db_headers, db_rows, db_kind = read_screening_database(workspace)
    db_count = len(db_rows)
    if db_kind == "missing":
        errors.append("missing screening database")
    elif db_kind.endswith("unreadable"):
        errors.append("screening database unreadable")
    elif db_count == 0:
        warnings.append("screening database has no records yet")

    latex = workspace / "latex"
    main_tex = latex / "main.tex"
    refs = latex / "references.bib"
    if not main_tex.exists():
        errors.append("missing latex/main.tex")
    if not refs.exists():
        errors.append("missing latex/references.bib")
    ref_count = 0
    if refs.exists():
        ref_count = len(bib_keys(refs.read_text(encoding="utf-8", errors="replace")))
    if main_tex.exists() and refs.exists():
        tex_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in latex.rglob("*.tex"))
        unresolved = sorted(citation_keys(tex_text) - bib_keys(refs.read_text(encoding="utf-8", errors="replace")))
        for key in unresolved:
            errors.append(f"unresolved citation key: {key}")

    templates = manifest.get("templates") if isinstance(manifest, dict) else []
    if templates and not (workspace / "template_profile.json").exists():
        warnings.append("template detected but template_profile.json is not present")

    source_dir = Path(str(manifest.get("source_dir", ""))) if isinstance(manifest, dict) else Path()
    if source_dir and str(source_dir) != "." and not source_dir.exists():
        errors.append(f"source_dir does not exist: {source_dir}")

    min_refs = budget.get("min_references")
    max_refs = budget.get("max_references")
    if isinstance(min_refs, int) and isinstance(max_refs, int) and min_refs > max_refs:
        errors.append("min_references is greater than max_references")
    if final_submit_ready:
        submission_ready = True
    if publication_ready:
        submission_ready = True

    if strict or submission_ready:
        if isinstance(min_refs, int) and ref_count < min_refs:
            errors.append(f"strict mode: references.bib has {ref_count} entries, below min_references={min_refs}")
        if isinstance(max_refs, int) and ref_count > max_refs:
            errors.append(f"strict mode: references.bib has {ref_count} entries, above max_references={max_refs}")
        if db_count == 0:
            errors.append("strict mode: screening database has no records")
        required_db_fields = {"full_text_status", "understanding_artifact", "user_seed_priority"}
        if db_count > 0:
            missing_fields = sorted(required_db_fields - set(db_headers))
            for field in missing_fields:
                errors.append(f"strict mode: screening database missing {field!r} column")
            if not missing_fields:
                seed_rows = [
                    row
                    for row in db_rows
                    if row.get("final_decision", "").strip().lower() == "include"
                    or row.get("user_seed_priority", "").strip().lower() in {"required_seed", "optional_seed"}
                ]
                for idx, row in enumerate(seed_rows, start=1):
                    artifact = row.get("understanding_artifact", "").strip()
                    status = row.get("full_text_status", "").strip()
                    if not artifact:
                        errors.append(f"strict mode: included/seed record {idx} missing understanding_artifact")
                    if not status:
                        errors.append(f"strict mode: included/seed record {idx} missing full_text_status")
                    elif status == "unavailable":
                        errors.append(f"strict mode: included/seed record {idx} has unavailable full_text_status")
                    if artifact:
                        artifact_path = Path(artifact)
                        if not artifact_path.is_absolute():
                            artifact_path = workspace / artifact_path
                        if not artifact_path.exists():
                            errors.append(f"strict mode: understanding artifact does not exist: {artifact}")
        if not (workspace / "latex" / "main.pdf").exists() and not (workspace / "output" / "review.pdf").exists():
            errors.append("strict mode: no compiled review PDF found")
        tex_text = latex_text(workspace)
        abstract = abstract_text(tex_text).lower()
        banned_phrases = [
            "easysurvey test",
            "full-length easysurvey test",
            "smoke-test",
            "smoke test",
            "test exercises",
            "generated review",
            "generated artifact",
            "pipeline demonstration",
        ]
        for phrase in banned_phrases:
            if phrase in abstract or phrase in tex_text.lower():
                errors.append(f"strict mode: manuscript contains workflow/test phrase: {phrase!r}")
        body_pages = body_page_count(workspace)
        target_pages = budget.get("target_pages")
        if isinstance(target_pages, int):
            if body_pages is None:
                errors.append("strict mode: missing easysurvey:end-body page label in compiled aux")
            elif body_pages < target_pages:
                errors.append(f"strict mode: body has {body_pages} pages before references, below target_pages={target_pages}")
            if target_pages >= 12 and tex_text.count(r"\subsection{") < 4:
                errors.append("strict mode: full-length survey needs at least 4 LaTeX subsections")
        review_log = workspace / "artifacts" / "review_iteration_log.md"
        if review_log.exists():
            review_text = review_log.read_text(encoding="utf-8", errors="replace")
            iteration_count = len(re.findall(r"^## Iteration\s+\d+", review_text, re.MULTILINE))
            if iteration_count < 2:
                errors.append("strict mode: review_iteration_log.md must contain at least 2 iterations")
            for token in (
                "Breadth",
                "Structure",
                "Depth",
                "Evidence",
                "Reference understanding",
                "Visuals",
                "Revision actions",
            ):
                if token not in review_text:
                    errors.append(f"strict mode: review_iteration_log.md missing {token!r} section")

    if strict or submission_ready or publication_ready:
        mode = "strict" if strict else "publication" if publication_ready else "submission"
        verify_artifact_review_loop(workspace, errors, mode=mode)
        verify_structure_material_alignment(workspace, errors, mode=mode)
        verify_visual_evidence_map(workspace, errors, mode=mode)
        verify_word_visual_reconstruction(workspace, errors, mode=mode)
        if manifest_has_slide_deck(manifest) and not extraction_manifest_exists(workspace, manifest):
            warnings.append(
                f"{mode} mode: slide deck materials present but extracted_images/extraction_manifest.json is missing"
            )

    if submission_ready:
        verify_submission_ready(
            workspace,
            errors,
            warnings,
            db_headers,
            db_rows,
            ref_count,
            final_submit_ready=final_submit_ready,
        )

    if publication_ready:
        verify_publication_ready(workspace, errors, warnings, manifest, db_rows)

    return errors, warnings


def write_report(workspace: Path, errors: list[str], warnings: list[str]) -> None:
    lines = ["# EasySurvey Audit Report", ""]
    lines.append(f"Status: {'PASS' if not errors else 'FAIL'}")
    lines.append("")
    lines.append("## Errors")
    if errors:
        lines.extend(f"- {item}" for item in errors)
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Warnings")
    if warnings:
        lines.extend(f"- {item}" for item in warnings)
    else:
        lines.append("- none")
    lines.append("")
    (workspace / "audit_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--submission-ready", action="store_true")
    parser.add_argument("--final-submit-ready", action="store_true")
    parser.add_argument("--publication-ready", action="store_true")
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    if not workspace.is_dir():
        raise SystemExit(f"workspace is not a directory: {workspace}")
    errors, warnings = verify(
        workspace,
        strict=args.strict,
        submission_ready=args.submission_ready,
        final_submit_ready=args.final_submit_ready,
        publication_ready=args.publication_ready,
    )
    write_report(workspace, errors, warnings)
    print(f"audit_report: {workspace / 'audit_report.md'}")
    print(f"status: {'PASS' if not errors else 'FAIL'}")
    if errors:
        for item in errors:
            print(f"error: {item}")
        raise SystemExit(1)
    for item in warnings:
        print(f"warning: {item}")


if __name__ == "__main__":
    main()
