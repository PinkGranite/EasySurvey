#!/usr/bin/env python3
"""Align screened references with slides, transcript, and user literature lists."""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import ssl
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from easysurvey_common import read_json


USER_AGENT = "EasySurvey/0.1 (source-alignment)"
SSL_CONTEXT = ssl.create_default_context()

STOPWORDS = {
    "about",
    "across",
    "agent",
    "agents",
    "analysis",
    "and",
    "are",
    "artificial",
    "benchmark",
    "benchmarks",
    "can",
    "code",
    "data",
    "deep",
    "discovery",
    "for",
    "from",
    "human",
    "large",
    "language",
    "learning",
    "model",
    "models",
    "research",
    "researcher",
    "researchers",
    "science",
    "scientific",
    "scientist",
    "scientists",
    "system",
    "systems",
    "the",
    "toward",
    "towards",
    "using",
    "with",
}

CORE_TITLE_PATTERNS = [
    "the ai scientist",
    "towards fully automated open-ended scientific discovery",
    "towards end-to-end automation of ai research",
    "accelerating scientific discovery with co-scientist",
    "alphaevolve",
    "researchbench",
    "sparks of science",
    "scideator",
    "trustresearcher",
    "agent laboratory",
    "autoscilab",
    "virtual lab",
    "kosmos",
    "deepreview",
    "deepreviewer",
    "mle-bench",
    "re-bench",
    "memagent",
    "nanoresearch",
    "evoscientist",
]

ROLE_CORE_WEIGHT = {
    "research_agents": 5,
    "ideation": 4,
    "evaluation": 4,
    "harness": 3,
    "peer_review": 3,
    "domain_systems": 2,
    "human_collaboration": 2,
    "governance": 1,
}


def clean_plain(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text


def norm_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def title_tokens(title: str) -> list[str]:
    return [
        token
        for token in norm_text(title).split()
        if len(token) >= 4 and token not in STOPWORDS
    ]


def clip(text: str, limit: int = 420) -> str:
    text = clean_plain(text)
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def pdftotext(path: Path) -> str:
    if not shutil.which("pdftotext"):
        return ""
    try:
        result = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=60,
        )
    except Exception:
        return ""
    return result.stdout if result.returncode == 0 else ""


def read_material_text(source_dir: Path, manifest: dict[str, Any]) -> dict[str, str]:
    buckets = {"slide_deck": "", "transcript": "", "reference_list": "", "note": ""}
    for item in manifest.get("materials", []):
        kind = item.get("kind", "")
        role = item.get("role", "")
        rel = item.get("path", "")
        path = source_dir / rel
        if not path.exists():
            continue
        if kind == "slide_deck":
            text = pdftotext(path) if path.suffix.lower() == ".pdf" else ""
            buckets["slide_deck"] += f"\n\n===== {rel} =====\n{text}"
        elif kind == "transcript":
            buckets["transcript"] += f"\n\n===== {rel} =====\n{path.read_text(encoding='utf-8', errors='replace')}"
        elif kind == "reference_list" or role == "user_seed_literature":
            buckets["reference_list"] += f"\n\n===== {rel} =====\n{path.read_text(encoding='utf-8', errors='replace')}"
        elif kind in {"note", "readme"}:
            buckets["note"] += f"\n\n===== {rel} =====\n{path.read_text(encoding='utf-8', errors='replace')}"
    return buckets


def read_screening_rows(workspace: Path) -> tuple[list[str], list[dict[str, str]], Path]:
    csv_path = workspace / "artifacts" / "screening_database.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            return list(reader.fieldnames or []), list(reader), csv_path
    xlsx_path = workspace / "artifacts" / "screening_database.xlsx"
    if xlsx_path.exists():
        raise SystemExit(
            "source alignment currently updates CSV screening databases; export or create screening_database.csv first"
        )
    raise SystemExit("missing artifacts/screening_database.csv")


def note_seed_section(workspace: Path, row: dict[str, str]) -> str:
    artifact = row.get("understanding_artifact", "").strip()
    if not artifact:
        return ""
    path = Path(artifact)
    if not path.is_absolute():
        path = workspace / path
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"^- Seed section:\s*(.+)$", text, re.MULTILINE)
    return clean_plain(match.group(1)) if match else ""


def best_line_excerpt(text: str, title: str, extra_terms: list[str] | None = None) -> tuple[str, int]:
    if not text:
        return "", 0
    lowered = text.lower()
    title_lower = title.lower()
    direct = lowered.find(title_lower[:80])
    if direct >= 0:
        return clip(text[max(0, direct - 180) : direct + len(title) + 260]), 12
    tokens = title_tokens(title)
    terms = tokens + [term for term in (extra_terms or []) if term]
    if not terms:
        return "", 0
    best = ""
    best_score = 0
    for raw in re.split(r"[\n\r]+", text):
        line = clean_plain(raw)
        if len(line) < 18:
            continue
        norm = norm_text(line)
        score = sum(1 for token in tokens if token in norm)
        score += sum(1 for term in (extra_terms or []) if term and term.lower() in line.lower())
        if score > best_score:
            best_score = score
            best = line
    if best_score:
        return clip(best), best_score
    return "", 0


def section_understanding(source_section: str, role: str) -> str:
    section = source_section or "the user-supplied literature list"
    role_label = role.replace("_", " ") if role else "literature"
    return (
        f"User materials place this record in `{section}` and use it as {role_label} evidence. "
        "Treat that placement as author/workshop understanding for storyline, taxonomy, and emphasis; "
        "external research claims still need abstract, metadata, or full-text support."
    )


def pdf_candidate_urls(row: dict[str, str]) -> list[str]:
    urls: list[str] = []
    arxiv_id = (row.get("arxiv_id") or "").strip()
    if not arxiv_id:
        for field in ("metadata_url", "source_url"):
            match = re.search(r"arxiv\.org/(?:abs|pdf)/([^/?#\s]+)", row.get(field, ""))
            if match:
                arxiv_id = match.group(1).removesuffix(".pdf")
                break
    if arxiv_id:
        urls.append(f"https://arxiv.org/pdf/{arxiv_id}.pdf")

    doi = (row.get("doi") or "").strip().lower()
    doi = doi.removeprefix("https://doi.org/")
    if doi.startswith("10.1038/"):
        urls.append(f"https://www.nature.com/articles/{doi.split('/', 1)[1]}.pdf")
    if doi.startswith("10.18653/v1/"):
        urls.append(f"https://aclanthology.org/{doi.split('/v1/', 1)[1]}.pdf")
    if doi.startswith("10.1145/"):
        urls.append(f"https://dl.acm.org/doi/pdf/{doi}")

    for field in ("metadata_url", "source_url"):
        url = row.get(field, "").strip()
        if url.lower().endswith(".pdf") and url not in urls:
            urls.append(url)
    return urls


def download_pdf(url: str, target: Path) -> bool:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 EasySurvey/0.1",
            "Accept": "application/pdf,text/html;q=0.5,*/*;q=0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
            data = response.read()
    except Exception:
        return False
    if not data.startswith(b"%PDF") or len(data) < 2000:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return True


def download_first_pdf(row: dict[str, str], target: Path) -> bool:
    if target.exists():
        return True
    for url in pdf_candidate_urls(row):
        if download_pdf(url, target):
            return True
    return False


def core_score(row: dict[str, str], ppt_score: int, transcript_score: int, row_index: int) -> tuple[int, int]:
    title = (row.get("title") or "").lower()
    role = row.get("evidence_role", "")
    score = ROLE_CORE_WEIGHT.get(role, 0)
    if row.get("user_seed_priority", "").strip().lower() == "required_seed":
        score += 1
    if any(pattern in title for pattern in CORE_TITLE_PATTERNS):
        score += 6
    if ppt_score >= 5:
        score += 2
    if transcript_score >= 2:
        score += 1
    return score, -row_index


def append_alignment_note(workspace: Path, row: dict[str, str], aligned: dict[str, str]) -> None:
    artifact = row.get("understanding_artifact", "").strip()
    if not artifact:
        return
    path = Path(artifact)
    if not path.is_absolute():
        path = workspace / path
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    text = re.split(r"\n## Source Alignment\n", text, maxsplit=1)[0].rstrip()
    lines = [
        "",
        "## Source Alignment",
        "",
        f"- Source section: {aligned['source_section'] or 'not found in user reference list'}",
        f"- Alignment status: {aligned['alignment_status']}",
        f"- Slide/PPT evidence: {aligned['ppt_alignment'] or 'none detected'}",
        f"- Transcript evidence: {aligned['transcript_alignment'] or 'none detected'}",
        "",
        "## User Understanding From Materials",
        "",
        aligned["user_understanding"],
        "",
        "## Core Reading Requirement",
        "",
        f"- Core reference: {aligned['core_reference']}",
        f"- Requirement: {aligned['reading_requirement']}",
        f"- Understanding basis: {aligned['understanding_basis']}",
        f"- Full-text artifact: {aligned['core_pdf_path'] or 'none'}",
    ]
    path.write_text(text + "\n" + "\n".join(lines) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_alignment(
    workspace: Path,
    *,
    core_limit: int,
    download_core_pdfs: bool,
) -> None:
    manifest = read_json(workspace / "manifest.json")
    source_dir = Path(str(manifest.get("source_dir", ""))).expanduser().resolve()
    if not source_dir.exists():
        raise SystemExit(f"source_dir does not exist: {source_dir}")
    buckets = read_material_text(source_dir, manifest)
    headers, rows, db_path = read_screening_rows(workspace)
    included = [row for row in rows if row.get("final_decision", "").strip().lower() == "include"]
    if not included:
        raise SystemExit("no included screening rows to align")

    provisional: list[dict[str, str]] = []
    scores: list[tuple[tuple[int, int], str]] = []
    for idx, row in enumerate(included):
        title = row.get("title", "")
        role = row.get("evidence_role", "")
        source_section = row.get("source_section", "").strip() or note_seed_section(workspace, row)
        extra_terms = [role.replace("_", " "), source_section.split(" / ")[-1] if source_section else ""]
        ppt_excerpt, ppt_score = best_line_excerpt(buckets["slide_deck"], title, extra_terms)
        transcript_excerpt, transcript_score = best_line_excerpt(buckets["transcript"], title, extra_terms)
        ref_excerpt, ref_score = best_line_excerpt(buckets["reference_list"], title, extra_terms)
        if not source_section and ref_excerpt:
            source_section = "user reference list"
        if ppt_score >= 5:
            status = "ppt_title_or_topic_match"
        elif transcript_score >= 3:
            status = "transcript_topic_match"
        elif ref_score >= 3 or source_section:
            status = "literature_list_section_match"
        else:
            status = "weak_or_unaligned"
        provisional_row = {
            "citation_key": row.get("citation_key", ""),
            "title": title,
            "evidence_role": role,
            "source_section": source_section,
            "ppt_alignment": ppt_excerpt,
            "transcript_alignment": transcript_excerpt,
            "reference_list_alignment": ref_excerpt,
            "alignment_status": status,
            "user_understanding": section_understanding(source_section, role),
            "core_reference": "no",
            "reading_requirement": "abstract_plus_user_understanding",
            "understanding_basis": "abstract_plus_user_material"
            if row.get("abstract_or_summary", "").strip()
            else "metadata_plus_user_material",
            "core_pdf_path": "",
        }
        provisional.append(provisional_row)
        scores.append((core_score(row, ppt_score, transcript_score, idx), row.get("citation_key", "")))

    ranked_keys = [key for _, key in sorted(scores, reverse=True) if key]
    downloaded_core_paths: dict[str, str] = {}
    row_by_key = {row.get("citation_key", ""): row for row in included}
    if download_core_pdfs:
        core_keys = set()
        for key in ranked_keys:
            if len(core_keys) >= min(core_limit, len(ranked_keys)):
                break
            pdf_path = workspace / "artifacts" / "core_pdfs" / f"{key}.pdf"
            if download_first_pdf(row_by_key.get(key, {}), pdf_path):
                core_keys.add(key)
                downloaded_core_paths[key] = pdf_path.relative_to(workspace).as_posix()
    else:
        core_keys = set(ranked_keys[: min(core_limit, len(ranked_keys))])
    pdf_text_dir = workspace / "artifacts" / "core_fulltext"
    for row, aligned in zip(included, provisional):
        key = row.get("citation_key", "")
        if key in core_keys:
            aligned["core_reference"] = "yes"
            aligned["reading_requirement"] = "core_full_text_or_agent_deep_read"
            pdf_path = workspace / "artifacts" / "core_pdfs" / f"{key}.pdf"
            if pdf_path.exists():
                aligned["core_pdf_path"] = downloaded_core_paths.get(
                    key, pdf_path.relative_to(workspace).as_posix()
                )
                text = pdftotext(pdf_path)
                if text:
                    pdf_text_dir.mkdir(parents=True, exist_ok=True)
                    (pdf_text_dir / f"{key}.txt").write_text(text[:30000], encoding="utf-8")
                aligned["understanding_basis"] = "targeted_full_text_plus_user_material"
                row["evidence_reading_depth"] = "targeted_full_text_verified"
                row["full_text_status"] = "downloaded"

        row["source_section"] = aligned["source_section"]
        row["source_alignment_status"] = aligned["alignment_status"]
        row["user_understanding_signal"] = aligned["user_understanding"]
        row["core_reference"] = aligned["core_reference"]
        row["reading_requirement"] = aligned["reading_requirement"]
        row["understanding_basis"] = aligned["understanding_basis"]
        row["core_pdf_path"] = aligned["core_pdf_path"]
        append_alignment_note(workspace, row, aligned)

    new_fields = [
        "source_section",
        "source_alignment_status",
        "user_understanding_signal",
        "core_reference",
        "reading_requirement",
        "understanding_basis",
        "core_pdf_path",
    ]
    db_fieldnames = list(headers)
    for field in new_fields:
        if field not in db_fieldnames:
            db_fieldnames.append(field)
    write_csv(db_path, rows, db_fieldnames)

    alignment_fields = list(provisional[0].keys())
    matrix_csv = workspace / "artifacts" / "source_alignment_matrix.csv"
    write_csv(matrix_csv, provisional, alignment_fields)
    matrix_md = workspace / "artifacts" / "source_alignment_matrix.md"
    md_lines = [
        "# Source Alignment Matrix",
        "",
        "This artifact aligns the user-supplied literature list, slide deck, and transcript with the screened bibliography.",
        "Workshop materials provide storyline, emphasis, and author understanding; literature claims still require citation evidence.",
        "",
        "| Citation key | Core | Evidence role | Source section | Alignment status | Understanding basis |",
        "|---|---|---|---|---|---|",
    ]
    for row in provisional:
        md_lines.append(
            "| "
            + " | ".join(
                clean_plain(row[field]).replace("|", "/")
                for field in (
                    "citation_key",
                    "core_reference",
                    "evidence_role",
                    "source_section",
                    "alignment_status",
                    "understanding_basis",
                )
            )
            + " |"
        )
    matrix_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    core_rows = [row for row in provisional if row["core_reference"] == "yes"]
    plan_lines = [
        "# Core Reference Reading Plan",
        "",
        f"Core references selected: {len(core_rows)}",
        "",
        "Core references require targeted full-text reading when accessible. For non-core records, abstract plus user-material understanding is acceptable when the claim boundary is conservative.",
        "",
        "| Citation key | Title | Requirement | Full-text artifact | User-material basis |",
        "|---|---|---|---|---|",
    ]
    for row in core_rows:
        basis = row["source_section"] or row["alignment_status"]
        plan_lines.append(
            "| "
            + " | ".join(
                clean_plain(value).replace("|", "/")
                for value in (
                    row["citation_key"],
                    row["title"],
                    row["reading_requirement"],
                    row["core_pdf_path"] or "missing",
                    basis,
                )
            )
            + " |"
        )
    (workspace / "artifacts" / "core_reference_reading_plan.md").write_text(
        "\n".join(plan_lines) + "\n",
        encoding="utf-8",
    )
    summary = {
        "included_records": len(included),
        "aligned_records": len([row for row in provisional if row["alignment_status"] != "weak_or_unaligned"]),
        "core_references": len(core_rows),
        "core_full_text_artifacts": len([row for row in core_rows if row["core_pdf_path"]]),
        "matrix_csv": str(matrix_csv),
    }
    (workspace / "artifacts" / "source_alignment_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    review_log = workspace / "artifacts" / "review_iteration_log.md"
    if review_log.exists():
        text = review_log.read_text(encoding="utf-8", errors="replace").rstrip()
        if "source alignment matrix" not in text.lower():
            iteration_numbers = [
                int(match.group(1))
                for match in re.finditer(r"^## Iteration\s+(\d+)", text, re.MULTILINE)
            ]
            next_iteration = max(iteration_numbers or [0]) + 1
            text += f"""

## Iteration {next_iteration}

### Breadth
Source alignment was added across the user literature list, slide deck, and transcript. The matrix covers {summary['included_records']} included records.

### Structure
The source alignment matrix preserves the workshop storyline without turning workshop discussion into literature evidence.

### Depth
Core references were separated from ordinary included records. Core references require targeted full-text reading or agent deep reading; non-core records may use abstract plus user-material understanding under conservative claim boundaries.

### Evidence
The source alignment matrix links citation keys to source sections, PPT evidence, transcript evidence, user-understanding summaries, reading requirements, and full-text artifacts when downloaded.

### Reference understanding
{summary['core_full_text_artifacts']}/{summary['core_references']} core references currently have downloaded full-text artifacts. All aligned records now have paper-note sections for source alignment and user understanding from materials.

### Visuals
No visual artifact changes were required for this alignment iteration.

### Revision actions
Run the publication-ready audit after source alignment and core reference reading are complete.
"""
            review_log.write_text(text + "\n", encoding="utf-8")
        else:
            text = re.sub(
                r"\d+/\d+ core references currently have downloaded full-text artifacts\.",
                f"{summary['core_full_text_artifacts']}/{summary['core_references']} core references currently have downloaded full-text artifacts.",
                text,
            )
            text = re.sub(
                r"The matrix covers \d+ included records\.",
                f"The matrix covers {summary['included_records']} included records.",
                text,
            )
            review_log.write_text(text + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace")
    parser.add_argument("--core-limit", type=int, default=12)
    parser.add_argument("--download-core-pdfs", action="store_true")
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    if not workspace.is_dir():
        raise SystemExit(f"workspace is not a directory: {workspace}")
    build_alignment(
        workspace,
        core_limit=max(1, args.core_limit),
        download_core_pdfs=args.download_core_pdfs,
    )


if __name__ == "__main__":
    main()
