#!/usr/bin/env python3
"""Extract cached slide visual candidates for EasySurvey workspaces."""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # pragma: no cover - import failure is reported at runtime.
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]

from easysurvey_common import scan_materials, sha256_file, utc_now, write_json


EXTRACTOR_VERSION = "4"
DEFAULT_MAX_FINAL_IMAGES = 6

AUTHOR_SUMMARY_TOKENS = (
    "overview",
    "summary",
    "timeline",
    "workflow",
    "process",
    "framework",
    "taxonomy",
    "roadmap",
    "comparison",
    "\u603b\u7ed3",
    "\u4e00\u89c8",
    "\u8def\u7ebf",
    "\u6d41\u7a0b",
    "\u9636\u6bb5",
    "\u6f14\u5316",
    "\u7ef4\u5ea6",
    "\u6838\u5fc3\u95ee\u9898",
    "\u6761\u4ef6",
)

BORROWED_FIGURE_TOKENS = (
    "doi:",
    "arxiv",
    "proceedings",
    "conference",
    "journal",
    "nature",
    "science",
    "figure",
    "fig.",
    "et al.",
    "https://",
)

SUBPART_TOKENS = (
    "overview",
    "summary",
    "workflow",
    "process",
    "roadmap",
    "timeline",
    "\u603b\u7ed3",
    "\u603b\u4f53",
    "\u8def\u7ebf",
    "\u6d41\u7a0b",
    "\u9636\u6bb5",
    "\u6838\u5fc3\u95ee\u9898",
    "\u7ef4\u5ea6",
)


@dataclass(frozen=True)
class SlideDeck:
    rel_path: str
    abs_path: Path
    sha256: str
    page_count: int


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    source_file: str
    page: int
    source_crop_path: str
    recreated_path: str
    prompt_path: str
    additional_asset_paths: tuple[str, ...]
    tikz_source_paths: tuple[str, ...]
    table_source_paths: tuple[str, ...]
    asset_strategy: str
    classification: str
    reuse_policy: str
    importance_score: int
    target_section: str
    selection_role: str
    selection_rationale: str
    reasons: tuple[str, ...]
    title: str
    text_excerpt: str


def run_text(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout


def require_tool(name: str) -> None:
    if shutil.which(name) is None:
        raise SystemExit(f"required command not found: {name}")


def pdf_page_count(path: Path) -> int:
    output = run_text(["pdfinfo", str(path)])
    for line in output.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    raise SystemExit(f"could not determine page count: {path}")


def pdf_page_texts(path: Path, page_count: int) -> list[str]:
    output = run_text(["pdftotext", "-layout", str(path), "-"])
    pages = output.split("\f")
    if pages and pages[-1].strip() == "":
        pages = pages[:-1]
    if len(pages) < page_count:
        pages.extend([""] * (page_count - len(pages)))
    return pages[:page_count]


def line_title(text: str) -> str:
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if line:
            return line[:160]
    return ""


def detect_part_boundaries(page_texts: list[str]) -> list[dict[str, Any]]:
    boundaries: list[dict[str, Any]] = []
    pattern = re.compile(r"^\s*Part\s*([0-9]+)\s*[:\uff1a]\s*(.*)", re.IGNORECASE | re.MULTILINE)
    for idx, text in enumerate(page_texts, start=1):
        title = line_title(text)
        match = pattern.search(text[:800])
        if not match:
            continue
        boundaries.append(
            {
                "page": idx,
                "part": int(match.group(1)),
                "title": title or match.group(0).strip(),
            }
        )
    return boundaries


def has_any_token(text: str, tokens: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(token.lower() in lowered for token in tokens)


def detect_subpart_pages(page_texts: list[str]) -> list[int]:
    pages: list[int] = []
    for idx, text in enumerate(page_texts, start=1):
        title = line_title(text)
        if has_any_token(title, SUBPART_TOKENS):
            pages.append(idx)
    return pages


def add_window(
    page_reasons: dict[int, set[str]],
    start: int,
    end: int,
    reason: str,
    page_count: int,
) -> None:
    start = max(1, start)
    end = min(page_count, end)
    for page in range(start, end + 1):
        page_reasons.setdefault(page, set()).add(reason)


def select_candidate_pages(
    page_texts: list[str],
    *,
    opening_pages: int = 6,
    part_window: int = 4,
    subpart_window: int = 2,
) -> tuple[dict[int, set[str]], list[dict[str, Any]]]:
    page_count = len(page_texts)
    page_reasons: dict[int, set[str]] = {}
    add_window(page_reasons, 1, opening_pages, "deck_opening", page_count)

    boundaries = detect_part_boundaries(page_texts)
    starts = [item["page"] for item in boundaries]
    for idx, start in enumerate(starts):
        add_window(page_reasons, start, start + part_window - 1, "part_start_window", page_count)
        if idx > 0:
            previous_start = starts[idx - 1]
            add_window(page_reasons, start - part_window, start - 1, "previous_part_end_window", page_count)
            if start - previous_start > 2 * part_window:
                midpoint = (previous_start + start) // 2
                if has_any_token(page_texts[midpoint - 1][:1200], AUTHOR_SUMMARY_TOKENS):
                    add_window(page_reasons, midpoint, midpoint + subpart_window - 1, "midpart_summary_window", page_count)
    if starts:
        add_window(page_reasons, page_count - part_window + 1, page_count, "deck_end_window", page_count)

    for page in detect_subpart_pages(page_texts):
        add_window(page_reasons, page, page + subpart_window - 1, "subpart_title_window", page_count)

    return page_reasons, boundaries


def classify_candidate(text: str, reasons: set[str]) -> tuple[str, str, int]:
    author_signal = has_any_token(text, AUTHOR_SUMMARY_TOKENS)
    borrowed_signal = has_any_token(text, BORROWED_FIGURE_TOKENS) or bool(re.search(r"\[[0-9]{1,3}\]", text))
    has_part_reason = any("part_" in reason or "subpart" in reason for reason in reasons)

    score = 20
    if has_part_reason:
        score += 25
    if "deck_opening" in reasons:
        score += 10
    if author_signal:
        score += 35
    if borrowed_signal:
        score -= 15

    if author_signal and borrowed_signal:
        classification = "mixed_author_synthesis"
        reuse_policy = "redraw_author_structure_without_borrowed_panels"
        score += 5
    elif author_signal or has_part_reason:
        classification = "author_composed"
        reuse_policy = "redraw_in_english"
    elif borrowed_signal:
        classification = "borrowed_paper_figure"
        reuse_policy = "exclude_direct_reuse"
        score -= 30
    else:
        classification = "decorative_or_transition"
        reuse_policy = "inspect_before_use"
        score -= 10

    return classification, reuse_policy, max(0, min(100, score))


def target_section_for_page(page: int, boundaries: list[dict[str, Any]]) -> str:
    current: dict[str, Any] | None = None
    for boundary in boundaries:
        if boundary["page"] <= page:
            current = boundary
        else:
            break
    if current is None:
        return "Introduction or background"
    part = current.get("part")
    if part == 1:
        return "Core technologies"
    if part == 2:
        return "Breakthrough cases"
    if part == 3:
        return "Human-AI collaboration and governance"
    if part == 4:
        return "Demo or supplement"
    return "Survey structure"


def survey_role_for_candidate(title: str, text: str, page: int) -> tuple[str, int, str]:
    lowered = f"{title}\n{text}".lower()
    if "\u53d1\u5c55\u65f6\u95f4\u7ebf" in title or "timeline" in lowered:
        return (
            "background_timeline",
            98,
            "Gives the survey a compact chronology across scientific tools, research copilots, and autonomous scientists.",
        )
    if "\u4ece\u5de5\u5177" in title or "scientific tools" in lowered and "research copilots" in lowered:
        return (
            "autonomy_taxonomy",
            97,
            "Defines the central taxonomy from scientific tools to copilots to AI Scientist systems.",
        )
    if "\u6838\u5fc3\u95ee\u9898" in title:
        return (
            "survey_questions",
            89,
            "Maps workshop questions to the survey's three major narrative blocks.",
        )
    if "ai scientist\u6574\u4f53" in title.lower() or "\u6838\u5fc3\u6280\u672f\u6d41\u7a0b" in title:
        return (
            "core_workflow",
            96,
            "Summarizes the core AI Scientist workflow from ideation to experimentation to long-horizon research.",
        )
    if "ideation\u603b\u4f53\u8def\u7ebf" in title.lower():
        return (
            "ideation_pipeline",
            95,
            "Captures the ideation section's progressive pipeline from material selection to evaluation.",
        )
    if "workflow" in title.lower() and page < 87:
        return (
            "experiment_workflow",
            86,
            "Supports the core-mechanism discussion of planning, execution, analysis, reflection, and looping.",
        )
    if "breakthrough\u603b\u7ed3" in title.lower():
        return (
            "breakthrough_synthesis",
            94,
            "Condenses the breakthrough-case section into depth and breadth axes.",
        )
    if "\u4eba\u673a\u4ea4\u4e92\u7684\u9636\u6bb5\u6f14\u53d8" in title or "\u4eba\u673a\u5173\u7cfb\u7684\u9636\u6bb5\u6f14\u53d8" in title:
        return (
            "human_ai_evolution",
            94,
            "Summarizes the human-AI collaboration section's shift from offloading to co-creation.",
        )
    if "summary" in title.lower() or "\u603b\u7ed3" in title:
        return (
            "section_summary",
            75,
            "A section summary candidate; useful only if it adds a distinct survey argument.",
        )
    return (
        "supporting_candidate",
        40,
        "Selected by extraction heuristics but not a primary survey-spine visual.",
    )


ROLE_ORDER = {
    "background_timeline": 0,
    "autonomy_taxonomy": 1,
    "core_workflow": 2,
    "ideation_pipeline": 3,
    "breakthrough_synthesis": 4,
    "human_ai_evolution": 5,
    "survey_questions": 6,
    "experiment_workflow": 7,
    "section_summary": 8,
    "supporting_candidate": 9,
}


def select_final_candidates(candidates: list[Candidate], max_final_images: int) -> list[Candidate]:
    """Choose a small, survey-aligned final candidate set."""
    if max_final_images <= 0:
        max_final_images = DEFAULT_MAX_FINAL_IMAGES
    usable = [
        candidate
        for candidate in candidates
        if candidate.classification in {"author_composed", "mixed_author_synthesis"}
        and candidate.selection_role != "supporting_candidate"
    ]
    usable.sort(
        key=lambda item: (
            ROLE_ORDER.get(item.selection_role, 99),
            -item.importance_score,
            item.page,
        )
    )
    selected: list[Candidate] = []
    used_roles: set[str] = set()
    for candidate in usable:
        if candidate.selection_role in used_roles:
            continue
        selected.append(candidate)
        used_roles.add(candidate.selection_role)
        if len(selected) >= max_final_images:
            return selected
    for candidate in usable:
        if candidate in selected:
            continue
        selected.append(candidate)
        if len(selected) >= max_final_images:
            return selected
    return selected


def asset_strategy_for_role(role: str) -> str:
    if role == "background_timeline":
        return "direct_original_crop"
    if role == "autonomy_taxonomy":
        return "latex_table"
    if role == "breakthrough_synthesis":
        return "split_tikz"
    if role == "human_ai_evolution":
        return "split_tikz_table"
    if role in {"core_workflow", "ideation_pipeline"}:
        return "tikz_redraw"
    return "english_redraw"


def reuse_policy_for_asset_strategy(base_policy: str, asset_strategy: str) -> str:
    if asset_strategy == "direct_original_crop":
        return "preserve_complete_author_crop"
    if asset_strategy == "compact_redraw":
        return "compact_redraw_core_only"
    if asset_strategy == "latex_table":
        return "latex_table"
    if asset_strategy == "split_tikz":
        return "split_tikz_redraw"
    if asset_strategy == "split_tikz_table":
        return "split_tikz_and_latex_table"
    if asset_strategy == "tikz_redraw":
        return "tikz_redraw"
    return base_policy


def preferred_manuscript_format(candidate: Candidate) -> str:
    if candidate.asset_strategy == "latex_table":
        return "latex_table_source"
    if candidate.asset_strategy == "split_tikz_table":
        return "tikz_source_and_latex_table_source"
    if candidate.asset_strategy in {"split_tikz", "tikz_redraw"}:
        return "tikz_source"
    if candidate.asset_strategy == "direct_original_crop":
        return "png_direct_crop"
    return "png_redraw"


def manuscript_source_paths(candidate: Candidate) -> tuple[str, ...]:
    if candidate.asset_strategy == "latex_table":
        return candidate.table_source_paths
    if candidate.asset_strategy == "split_tikz_table":
        return candidate.tikz_source_paths + candidate.table_source_paths
    if candidate.asset_strategy in {"split_tikz", "tikz_redraw"}:
        return candidate.tikz_source_paths
    return (candidate.recreated_path,) + candidate.additional_asset_paths


def semantic_items_for_role(role: str) -> list[str]:
    items = {
        "background_timeline": [
            "AlphaFold2",
            "Elicit",
            "Galactica",
            "GNoME",
            "FunSearch",
            "AlphaGeometry",
            "AlphaFold 3",
            "AlphaProof",
            "AlphaProteo",
            "Deep Research",
            "AlphaEvolve",
            "Claude Code",
            "OpenAI Agents SDK",
            "OpenAI Codex CLI",
            "OpenAI Codex",
            "OpenClaw",
            "ChemCrow",
            "The AI Scientist v1",
            "AutoSciLab",
            "Agent Laboratory",
            "Google AI co-scientist",
            "The AI Scientist-v2",
            "AI-Researcher",
            "Virtual Lab",
            "Kosmos",
            "SciSciGPT",
            "Aletheia",
            "Scientific Tools",
            "Research Copilots",
            "Autonomous Scientists",
            "2021",
            "2022",
            "2023",
            "2024",
            "2025",
            "2026",
        ],
        "autonomy_taxonomy": [
            "Core role",
            "Human",
            "Execution",
            "Feedback",
            "Bottleneck",
            "Examples",
            "Scientific tools",
            "Research copilots",
            "AI Scientists",
            "AlphaFold",
            "Deep Research",
            "Nano Banana",
            "Claude Code",
            "Codex",
            "GitHub Copilot",
            "AI co-scientist",
            "The AI Scientist",
            "Kosmos",
            "Aletheia",
        ],
        "core_workflow": [
            "Ideation",
            "select materials",
            "structure knowledge",
            "generate hypotheses",
            "Automated experimentation",
            "design experiments",
            "run code/simulations",
            "analyze results",
            "Long-horizon research",
            "decompose tasks",
            "call tools",
            "plan with memory",
        ],
        "ideation_pipeline": [
            "Material selection",
            "Literature",
            "data",
            "priors",
            "Capability internalization",
            "SFT",
            "RL",
            "Human-AI interaction",
            "feedback",
            "co-creation",
            "Ideation evaluation",
            "Novelty",
            "feasibility",
            "choose materials",
            "internalize ideation capability",
            "jointly screen and evaluate",
        ],
        "breakthrough_synthesis": [
            "Depth",
            "Breadth",
            "MathQA",
            "GSM8K",
            "MATH",
            "AIME",
            "IMO",
            "FrontierMath",
            "Erdos Problem",
            "MBPP",
            "LiveCodeBench",
            "BigCodeBench",
            "RepoBench",
            "SWE-bench",
            "EXP-Bench",
            "AIRS-Bench",
            "Robin",
            "Virtual Lab",
            "SPARK",
            "EMSeek",
            "RoboChem-Flex",
            "BioProAgent",
            "Self-driving Lab",
            "2013-2015",
            "2016-2019",
            "2020-2022",
            "2023-2024",
            "2025-now",
        ],
        "human_ai_evolution": [
            "Human-led task completion",
            "Collaboration and beyond",
            "Problem and goal",
            "Workflow allocation",
            "Evidence production",
            "Control and responsibility",
            "Copilot",
            "Offloading",
            "Collaboration",
            "Autonomy",
        ],
    }
    return items.get(role, [])


def content_bbox(image: Any) -> tuple[int, int, int, int] | None:
    mask = image.convert("L").point(lambda pixel: 0 if pixel > 248 else 255)
    return mask.getbbox()


def assess_single_asset_quality(candidate: Candidate, source_crop_path: Path, asset_path: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": passed, "detail": detail})

    add("asset_exists", asset_path.exists(), str(asset_path))
    add("source_crop_exists", source_crop_path.exists(), str(source_crop_path))
    if not asset_path.exists():
        return {"status": "FAIL", "checks": checks}

    image = Image.open(asset_path).convert("RGB")
    width, height = image.size
    add("readable_dimensions", width >= 300 and height >= 250, f"{width}x{height}")
    bbox = content_bbox(image)
    add("nonblank_content", bbox is not None, f"bbox={bbox}")

    if bbox is not None:
        left, top, right, bottom = bbox
        margins = {
            "left": left,
            "top": top,
            "right": width - right,
            "bottom": height - bottom,
        }
        if candidate.asset_strategy == "direct_original_crop":
            source_size = Image.open(source_crop_path).size if source_crop_path.exists() else None
            add("direct_crop_used", source_size == image.size, f"asset={image.size}, source={source_size}")
        else:
            not_slide_canvas = not (width >= 1550 and height >= 850)
            add("figure_only_canvas", not_slide_canvas, f"{width}x{height}")
            max_x_margin = max(90, int(width * 0.12))
            max_y_margin = max(65, int(height * 0.16))
            compact = (
                margins["left"] <= max_x_margin
                and margins["right"] <= max_x_margin
                and margins["top"] <= max_y_margin
                and margins["bottom"] <= max_y_margin
            )
            add("bounded_outer_whitespace", compact, str(margins))

    semantic_items = semantic_items_for_role(candidate.selection_role)
    min_items = {
        "background_timeline": 30,
        "autonomy_taxonomy": 17,
        "core_workflow": 12,
        "ideation_pipeline": 14,
        "breakthrough_synthesis": 24,
        "human_ai_evolution": 10,
    }.get(candidate.selection_role, 4)
    add(
        "semantic_inventory_declared",
        len(semantic_items) >= min_items,
        f"{len(semantic_items)} declared items; minimum {min_items}",
    )

    status = "PASS" if all(check["passed"] for check in checks) else "FAIL"
    return {
        "status": status,
        "asset_path": str(asset_path),
        "asset_strategy": candidate.asset_strategy,
        "semantic_items": semantic_items,
        "checks": checks,
    }


def assess_candidate_quality(candidate: Candidate, source_crop_path: Path, asset_paths: Path | list[Path]) -> dict[str, Any]:
    paths = [asset_paths] if isinstance(asset_paths, Path) else list(asset_paths)
    reports = [assess_single_asset_quality(candidate, source_crop_path, path) for path in paths]
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": passed, "detail": detail})

    add("asset_count", len(paths) >= 1, str(len(paths)))
    if candidate.asset_strategy in {"split_tikz", "split_tikz_table"}:
        add("split_assets_present", len(paths) >= 2, f"{len(paths)} assets")
    if candidate.asset_strategy in {"split_tikz", "tikz_redraw", "split_tikz_table"}:
        add("tikz_sources_present", bool(candidate.tikz_source_paths), ";".join(candidate.tikz_source_paths))
    if candidate.asset_strategy in {"latex_table", "split_tikz_table"}:
        add("table_sources_present", bool(candidate.table_source_paths), ";".join(candidate.table_source_paths))
    for index, report in enumerate(reports, start=1):
        add(f"asset_{index}_quality", report["status"] == "PASS", report["asset_path"])

    status = "PASS" if all(check["passed"] for check in checks) and all(report["status"] == "PASS" for report in reports) else "FAIL"
    if len(reports) == 1:
        return {
            **reports[0],
            "status": status,
            "checks": reports[0]["checks"] + checks,
            "asset_reports": reports,
        }
    return {
        "status": status,
        "asset_strategy": candidate.asset_strategy,
        "semantic_items": semantic_items_for_role(candidate.selection_role),
        "checks": checks,
        "asset_reports": reports,
    }


def render_page(pdf_path: Path, page: int, dpi: int, output_png: Path) -> None:
    output_png.parent.mkdir(parents=True, exist_ok=True)
    output_base = output_png.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-singlefile",
            "-r",
            str(dpi),
            "-f",
            str(page),
            "-l",
            str(page),
            str(pdf_path),
            str(output_base),
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def require_pillow() -> None:
    if Image is None or ImageDraw is None or ImageFont is None:
        raise SystemExit("Pillow is required to create recreated image assets")


def font(size: int, *, bold: bool = False):
    require_pillow()
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf" if bold else "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def text_width(draw: Any, text: str, fnt: Any) -> int:
    left, _, right, _ = draw.textbbox((0, 0), text, font=fnt)
    return right - left


def wrap_text(draw: Any, text: str, fnt: Any, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = word if not current else f"{current} {word}"
        if text_width(draw, test, fnt) <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_centered(draw: Any, box: tuple[int, int, int, int], text: str, fnt: Any, fill: str = "#111827") -> None:
    x0, y0, x1, y1 = box
    lines = wrap_text(draw, text, fnt, max(20, x1 - x0 - 24))
    line_h = fnt.size + 8
    total_h = line_h * len(lines)
    y = y0 + ((y1 - y0) - total_h) // 2
    for line in lines:
        w = text_width(draw, line, fnt)
        draw.text((x0 + ((x1 - x0) - w) // 2, y), line, font=fnt, fill=fill)
        y += line_h


def draw_title(draw: Any, title: str, subtitle: str | None = None) -> None:
    draw.text((56, 36), title, font=font(42, bold=True), fill="#0f2f6f")
    draw.line((56, 96, 1540, 96), fill="#0f2f6f", width=5)
    draw.line((0, 96, 85, 96), fill="#c40012", width=6)
    if subtitle:
        draw.text((58, 112), subtitle, font=font(24), fill="#4b5563")


def draw_arrow(draw: Any, start: tuple[int, int], end: tuple[int, int], fill: str = "#64748b", width: int = 6) -> None:
    draw.line((start, end), fill=fill, width=width)
    x0, y0 = start
    x1, y1 = end
    if abs(y1 - y0) > abs(x1 - x0):
        if y1 >= y0:
            points = [(x1, y1), (x1 - 13, y1 - 22), (x1 + 13, y1 - 22)]
        else:
            points = [(x1, y1), (x1 - 13, y1 + 22), (x1 + 13, y1 + 22)]
    elif x1 >= x0:
        points = [(x1, y1), (x1 - 22, y1 - 13), (x1 - 22, y1 + 13)]
    else:
        points = [(x1, y1), (x1 + 22, y1 - 13), (x1 + 22, y1 + 13)]
    draw.polygon(points, fill=fill)


def new_canvas() -> tuple[Any, Any]:
    require_pillow()
    image = Image.new("RGB", (1600, 900), "#ffffff")
    return image, ImageDraw.Draw(image)


def save_image(image: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def tex_escape(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
    return "".join(replacements.get(char, char) for char in text)


def tikz_include_source(body: str) -> str:
    return r"""% Include with \input{...}. Requires: \usepackage{tikz} and \usetikzlibrary{arrows.meta,calc,positioning}.
\definecolor{surveyblue}{HTML}{0F2F6F}
\definecolor{surveyred}{HTML}{C40012}
\definecolor{lightblue}{HTML}{EEF6FF}
\definecolor{lightgreen}{HTML}{EEFDF9}
\definecolor{softrow}{HTML}{E9EFF6}
\definecolor{softrowalt}{HTML}{F3F6FA}
""" + body + "\n"


def tikz_document(include_source: str) -> str:
    return r"""\documentclass[tikz,border=6pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{xcolor}
\usetikzlibrary{arrows.meta,calc,positioning}
\hyphenpenalty=10000
\exhyphenpenalty=10000
\sloppy
\begin{document}
""" + include_source + "\n\\end{document}\n"


def render_tikz(tex_path: Path, png_path: Path, body: str, *, dpi: int = 220) -> None:
    require_tool("pdflatex")
    require_tool("pdftoppm")
    tex_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    include_source = tikz_include_source(body)
    tex_path.write_text(include_source, encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        render_tex = Path(tmp) / "preview.tex"
        render_tex.write_text(tikz_document(include_source), encoding="utf-8")
        subprocess.run(
            [
                "pdflatex",
                "-interaction=nonstopmode",
                "-halt-on-error",
                render_tex.name,
            ],
            cwd=render_tex.parent,
            check=True,
            capture_output=True,
            text=True,
        )
        pdf_path = render_tex.with_suffix(".pdf")
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-singlefile",
                "-r",
                str(dpi),
                str(pdf_path),
                str(png_path.with_suffix("")),
            ],
            check=True,
            capture_output=True,
            text=True,
        )


def latex_table_include_source(body: str) -> str:
    return r"""% Include with \input{...}. Requires: \usepackage[table]{xcolor} and \usepackage{array}.
\begingroup
\renewcommand{\arraystretch}{1.35}
\setlength{\tabcolsep}{6pt}
\definecolor{tableblue}{HTML}{D7ECFB}
\definecolor{tablegreen}{HTML}{DCF6D5}
\definecolor{tablecream}{HTML}{F8F3E8}
\definecolor{tablepink}{HTML}{F8E8E8}
\definecolor{headblue}{HTML}{0F75BC}
\definecolor{rowa}{HTML}{E6EDF5}
\definecolor{rowb}{HTML}{F3F6FA}
""" + body + "\n\\endgroup\n"


def latex_table_document(include_source: str) -> str:
    return r"""\documentclass[border=6pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[table]{xcolor}
\usepackage{array}
\begin{document}
\sffamily
""" + include_source + "\n\\end{document}\n"


def render_latex_table(tex_path: Path, png_path: Path, body: str, *, dpi: int = 220) -> None:
    require_tool("pdflatex")
    require_tool("pdftoppm")
    tex_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    include_source = latex_table_include_source(body)
    tex_path.write_text(include_source, encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        render_tex = Path(tmp) / "preview.tex"
        render_tex.write_text(latex_table_document(include_source), encoding="utf-8")
        subprocess.run(
            [
                "pdflatex",
                "-interaction=nonstopmode",
                "-halt-on-error",
                render_tex.name,
            ],
            cwd=render_tex.parent,
            check=True,
            capture_output=True,
            text=True,
        )
        pdf_path = render_tex.with_suffix(".pdf")
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-singlefile",
                "-r",
                str(dpi),
                str(pdf_path),
                str(png_path.with_suffix("")),
            ],
            check=True,
            capture_output=True,
            text=True,
        )


def render_core_workflow_tikz(tex_path: Path, png_path: Path) -> None:
    lines = [
        r"\begin{tikzpicture}[font=\sffamily, >=Stealth]",
        r"\tikzset{stage/.style={rounded corners=7pt, line width=1.0pt}, bullet/.style={font=\sffamily\small, anchor=west}}",
        r"\draw[stage, draw=blue!70!black, fill=blue!10] (0,0) rectangle (4.4,-3.35);",
        r"\draw[stage, draw=green!55!black, fill=green!9] (6.0,0) rectangle (10.4,-3.35);",
        r"\draw[stage, draw=violet!70!black, fill=violet!10] (12.0,0) rectangle (16.4,-3.35);",
        r"\node[font=\sffamily\bfseries\Large] at (2.2,-0.55) {Ideation};",
        r"\node[bullet] at (0.70,-1.45) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}select materials};",
        r"\node[bullet] at (0.70,-1.95) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}structure knowledge};",
        r"\node[bullet] at (0.70,-2.45) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}generate hypotheses};",
        r"\node[font=\sffamily\bfseries\Large, text width=3.6cm, align=center] at (8.2,-0.65) {Automated\\experimentation};",
        r"\node[bullet] at (6.65,-1.45) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}design experiments};",
        r"\node[bullet] at (6.65,-1.95) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}run code/simulations};",
        r"\node[bullet] at (6.65,-2.45) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}analyze results};",
        r"\node[font=\sffamily\bfseries\Large, text width=3.6cm, align=center] at (14.2,-0.65) {Long-horizon\\research};",
        r"\node[bullet] at (12.65,-1.45) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}decompose tasks};",
        r"\node[bullet] at (12.65,-1.95) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}call tools};",
        r"\node[bullet] at (12.65,-2.45) {\textcolor{blue!70!black}{\large$\bullet$}\hspace{0.15cm}plan with memory};",
        r"\draw[->, line width=1.4pt, gray!75] (4.65,-1.68) -- (5.75,-1.68);",
        r"\draw[->, line width=1.4pt, gray!75] (10.65,-1.68) -- (11.75,-1.68);",
        r"\end{tikzpicture}",
    ]
    render_tikz(tex_path, png_path, "\n".join(lines))


def render_ideation_pipeline_tikz(tex_path: Path, png_path: Path) -> None:
    cards = [
        ("1", "Material selection", "Literature, data, priors", "blue"),
        ("2", "Capability internalization", "SFT / RL", "violet"),
        ("3", "Human-AI interaction", "Blank space, feedback, co-creation", "green"),
        ("4", "Ideation evaluation", "Novelty, feasibility", "orange"),
    ]
    color_map = {
        "blue": ("blue!65!black", "blue!9"),
        "violet": ("violet!70!black", "violet!9"),
        "green": ("green!55!black", "green!9"),
        "orange": ("orange!85!black", "orange!9"),
    }
    lines = [
        r"\begin{tikzpicture}[font=\sffamily, >=Stealth]",
        r"\tikzset{card/.style={rounded corners=7pt, line width=1.0pt, minimum width=3.15cm, minimum height=3.15cm, align=center}}",
    ]
    for idx, (number, title, subtitle, color_key) in enumerate(cards):
        x = idx * 4.0
        stroke, fill = color_map[color_key]
        lines.extend(
            [
                rf"\draw[card, draw={stroke}, fill={fill}] ({x:.2f},0) rectangle ({x + 3.15:.2f},-3.15);",
                rf"\node[circle, fill={stroke}, text=white, font=\sffamily\bfseries, minimum size=0.56cm, inner sep=0pt] at ({x + 0.46:.2f},0.26) {{{number}}};",
                rf"\node[font=\sffamily\bfseries\large, text={stroke}, align=center, text width=2.45cm] at ({x + 1.58:.2f},-0.88) {{{tex_escape(title)}}};",
                rf"\node[font=\sffamily\normalsize, align=center, text width=2.60cm] at ({x + 1.58:.2f},-2.18) {{{tex_escape(subtitle)}}};",
            ]
        )
        if idx < len(cards) - 1:
            lines.append(rf"\draw[->, line width=1.4pt, gray!75] ({x + 3.35:.2f},-1.58) -- ({x + 3.78:.2f},-1.58);")
    lines.append(r"\end{tikzpicture}")
    render_tikz(tex_path, png_path, "\n".join(lines))


def render_breakthrough_depth_tikz(tex_path: Path, png_path: Path) -> None:
    columns = [
        ("math", 0.0, ["MathQA", "GSM8K", "MATH", "AIME", "IMO", "FrontierMath", "Erdos Problem"]),
        ("code", 4.2, ["MBPP", "LiveCodeBench", "BigCodeBench", "RepoBench", "SWE-bench", "EXP-Bench", "AIRS-Bench"]),
        ("lab", 8.4, ["Robin", "Virtual Lab", "SPARK", "EMSeek", "RoboChem-Flex", "BioProAgent", "Self-driving Lab"]),
    ]
    lines = [
        r"\begin{tikzpicture}[font=\sffamily, >=Stealth]",
        r"\node[font=\sffamily\bfseries\Large, text=surveyred] at (4.2,0) {Depth: from benchmarks to scientific discovery};",
    ]
    for prefix, x, items in columns:
        for idx, item in enumerate(items):
            y = -0.9 - idx * 0.78
            lines.append(
                rf"\node[font=\sffamily\large, align=center] ({prefix}{idx}) at ({x:.2f},{y:.2f}) {{{tex_escape(item)}}};"
            )
            if idx > 0:
                lines.append(rf"\draw[->, surveyred, line width=1.2pt] ({prefix}{idx - 1}.south) -- ({prefix}{idx}.north);")
    lines.append(r"\end{tikzpicture}")
    render_tikz(tex_path, png_path, "\n".join(lines))


def render_breakthrough_breadth_tikz(tex_path: Path, png_path: Path) -> None:
    rows = [
        ("2013-2015", "Yeast genomics / drug screening"),
        ("2016-2019", "Organic synthesis / flow chemistry"),
        ("2020-2022", "Materials discovery / photocatalysts"),
        ("2023-2024", "Inorganic materials / nanomaterials"),
        ("2025-now", "Math, CS, protein engineering, gene editing, self-driving labs"),
    ]
    lines = [
        r"\begin{tikzpicture}[font=\sffamily, >=Stealth]",
        r"\node[font=\sffamily\bfseries\Large, text=surveyblue] at (5.7,0) {Breadth: domain expansion};",
    ]
    for idx, (year, domain) in enumerate(rows):
        y = -0.9 - idx * 1.1
        fill = "blue!6" if idx == len(rows) - 1 else "white"
        width = 11.4
        lines.append(
            rf"\draw[rounded corners=6pt, draw=blue!70!black, line width={1.0 if idx == len(rows) - 1 else 0.6}pt, fill={fill}] (0,{y:.2f}) rectangle ({width:.2f},{y - 0.92:.2f});"
        )
        lines.append(rf"\node[font=\sffamily\bfseries\large, anchor=west] at (0.45,{y - 0.46:.2f}) {{{tex_escape(year)}}};")
        lines.append(
            rf"\node[font=\sffamily\large, align=center, text width=7.5cm] at (7.05,{y - 0.46:.2f}) {{{tex_escape(domain)}}};"
        )
    lines.append(r"\end{tikzpicture}")
    render_tikz(tex_path, png_path, "\n".join(lines))


def render_human_ai_tikz(tex_path: Path, png_path: Path) -> None:
    lines = [
        r"\begin{tikzpicture}[font=\sffamily, >=Stealth]",
        r"\tikzset{panel/.style={rounded corners=8pt, line width=1.0pt}, steptxt/.style={font=\sffamily\normalsize, align=center}}",
        r"\draw[panel, draw=blue!80!black, fill=lightblue] (0,0) rectangle (7.0,-3.45);",
        r"\draw[panel, draw=teal!70!black, fill=lightgreen] (9.4,0) rectangle (16.4,-3.45);",
        r"\node[font=\sffamily\bfseries\large, text=blue!70!black] at (3.5,-0.42) {Human-led task completion};",
        r"\node[font=\sffamily\bfseries\large, text=teal!70!black] at (12.9,-0.42) {Collaboration and beyond};",
        r"\node[steptxt] (l1) at (3.5,-1.10) {Human defines problem};",
        r"\node[steptxt] (l2) at (3.5,-1.72) {AI executes bounded task};",
        r"\node[steptxt] (l3) at (3.5,-2.34) {Human reviews and accepts};",
        r"\node[font=\sffamily\bfseries\normalsize, text=blue!70!black] at (3.5,-2.88) {Copilot / Offloading};",
        r"\node[steptxt] (r1) at (12.9,-1.10) {Co-shape problem representation};",
        r"\node[steptxt] (r2) at (12.9,-1.72) {Dynamically coordinate paths};",
        r"\node[steptxt, text width=6.4cm] (r3) at (12.9,-2.52) {Explore jointly with\\human responsibility};",
        r"\node[font=\sffamily\bfseries\normalsize, text=teal!70!black] at (12.9,-3.10) {Collaboration / Autonomy};",
        r"\draw[->, line width=2.0pt, blue!75!black] (7.35,-1.42) -- (9.05,-1.42);",
        r"\node[font=\sffamily\bfseries\scriptsize, text=blue!75!black, align=center, text width=2.2cm] at (8.2,-2.50) {AI initiative rises; tighter link};",
        r"\end{tikzpicture}",
    ]
    render_tikz(tex_path, png_path, "\n".join(lines))


def table_row(cells: list[str]) -> str:
    return " & ".join(tex_escape(cell) for cell in cells) + r" \\"


def render_autonomy_taxonomy_table(tex_path: Path, png_path: Path) -> None:
    headers = ["Dimension", "Scientific tools", "Research copilots", "AI Scientists / autonomous agents"]
    rows = [
        ["Core role", "Single-point capability enhancement tool", "Collaborative assistant for human researchers", "Goal-oriented closed-loop research system"],
        ["Human", "Operator / user", "Lead / co-worker", "Supervisor / evaluator"],
        ["Execution", "Suggestions or local results", "Partial workflow completion but still human-driven", "Long-horizon closed-loop execution with live error handling"],
        ["Feedback", "One-shot input/output", "Human-feedback-driven multi-round revision", "Iteration driven by experiments, external validation, and reflection"],
        ["Bottleneck", "Fragmented capability; limited workflow understanding", "Depends on human context organization and decisions", "Ideation, long-horizon consistency, reliable verification, scientific judgment"],
        ["Examples", "AlphaFold, Deep Research, Nano Banana", "Claude Code, Codex, GitHub Copilot", "AI co-scientist, The AI Scientist, Kosmos, Aletheia"],
    ]
    body = [
        r"\small",
        r"\begin{tabular}{|>{\centering\arraybackslash}p{3.0cm}|>{\centering\arraybackslash}p{5.0cm}|>{\centering\arraybackslash}p{5.0cm}|>{\centering\arraybackslash}p{5.0cm}|}",
        r"\hline",
        r"\rowcolor{tablepink}\textbf{" + tex_escape(headers[0]) + r"} & \cellcolor{tablecream}\textbf{" + tex_escape(headers[1]) + r"} & \cellcolor{tablegreen}\textbf{" + tex_escape(headers[2]) + r"} & \cellcolor{tableblue}\textbf{" + tex_escape(headers[3]) + r"} \\",
        r"\hline",
    ]
    for row in rows:
        body.append(r"\cellcolor{tablepink}\textbf{" + tex_escape(row[0]) + r"} & \cellcolor{tablecream}" + tex_escape(row[1]) + r" & \cellcolor{tablegreen}" + tex_escape(row[2]) + r" & \cellcolor{tableblue}" + tex_escape(row[3]) + r" \\")
        body.append(r"\hline")
    body.append(r"\end{tabular}")
    render_latex_table(tex_path, png_path, "\n".join(body))


def render_human_ai_table(tex_path: Path, png_path: Path) -> None:
    headers = ["Dimension", "Human-led task completion", "Collaboration and beyond"]
    rows = [
        ["Problem and goal", "Human defines goals; AI responds within frame", "Human and AI co-shape representations, subtasks, and priorities"],
        ["Workflow allocation", "Human assigns bounded, low-risk, verifiable work", "Dynamic division of labor and path selection"],
        ["Evidence production", "AI provides suggestions, drafts, or local analysis; human validates", "Joint hypotheses, reasoning paths, counterexamples, and intermediate judgments"],
        ["Control and responsibility", "Human reviews, accepts, rejects, and bounds offloading", "Human keeps final responsibility while AI substantively shapes direction"],
    ]
    body = [
        r"\small",
        r"\begin{tabular}{|>{\centering\arraybackslash}p{3.3cm}|>{\centering\arraybackslash}p{6.2cm}|>{\centering\arraybackslash}p{6.2cm}|}",
        r"\hline",
        r"\rowcolor{headblue}\textcolor{white}{\textbf{" + tex_escape(headers[0]) + r"}} & \textcolor{white}{\textbf{" + tex_escape(headers[1]) + r"}} & \textcolor{white}{\textbf{" + tex_escape(headers[2]) + r"}} \\",
        r"\hline",
    ]
    for idx, row in enumerate(rows):
        fill = "rowa" if idx % 2 == 0 else "rowb"
        body.append(r"\rowcolor{" + fill + r"}\textbf{" + tex_escape(row[0]) + r"} & " + tex_escape(row[1]) + r" & " + tex_escape(row[2]) + r" \\")
        body.append(r"\hline")
    body.append(r"\end{tabular}")
    render_latex_table(tex_path, png_path, "\n".join(body))


def crop_box_for_role(role: str, width: int, height: int) -> tuple[int, int, int, int]:
    boxes = {
        "background_timeline": (0, int(0.11 * height), width, height),
        "autonomy_taxonomy": (35, int(0.14 * height), width - 35, height - 35),
        "survey_questions": (80, int(0.15 * height), width - 85, int(0.78 * height)),
        "core_workflow": (75, int(0.17 * height), width - 35, int(0.75 * height)),
        "ideation_pipeline": (55, int(0.20 * height), width - 70, int(0.76 * height)),
        "experiment_workflow": (110, int(0.16 * height), width - 120, int(0.44 * height)),
        "breakthrough_synthesis": (35, int(0.14 * height), width - 35, height - 35),
        "human_ai_evolution": (20, int(0.13 * height), width - 15, height - 20),
    }
    return boxes.get(role, (40, int(0.13 * height), width - 40, height - 40))


def crop_padding_for_role(role: str) -> tuple[int, int, int, int]:
    if role == "background_timeline":
        return (0, 0, 16, 18)
    return (0, 0, 0, 0)


def crop_reference(pdf_path: Path, page: int, dpi: int, role: str, output_path: Path) -> None:
    require_pillow()
    with tempfile.TemporaryDirectory() as tmp:
        page_path = Path(tmp) / "page.png"
        render_page(pdf_path, page, dpi, page_path)
        image = Image.open(page_path).convert("RGB")
        cropped = image.crop(crop_box_for_role(role, image.width, image.height))
        pad_left, pad_top, pad_right, pad_bottom = crop_padding_for_role(role)
        if pad_left or pad_top or pad_right or pad_bottom:
            padded = Image.new(
                "RGB",
                (cropped.width + pad_left + pad_right, cropped.height + pad_top + pad_bottom),
                "#ffffff",
            )
            padded.paste(cropped, (pad_left, pad_top))
            cropped = padded
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cropped.save(output_path)


def draw_card(draw: Any, box: tuple[int, int, int, int], title: str, body: list[str], color: str) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=26, fill=color, outline="#1f4f8f", width=3)
    draw_centered(draw, (x0 + 18, y0 + 18, x1 - 18, y0 + 80), title, font(28, bold=True), fill="#0f172a")
    y = y0 + 112
    for item in body:
        draw.ellipse((x0 + 35, y + 7, x0 + 48, y + 20), fill="#2563eb")
        draw.text((x0 + 62, y), item, font=font(22), fill="#1f2937")
        y += 40


def recreate_background_timeline(path: Path) -> None:
    image, draw = new_canvas()
    draw_title(draw, "AI Scientist Development Timeline", "From scientific tools to research copilots and autonomous scientists")
    bands = [
        ("Scientific tools", "#eef2ff", 150, 330),
        ("Research copilots", "#ffffff", 330, 520),
        ("Autonomous scientists", "#fff7e6", 520, 760),
    ]
    for label, color, y0, y1 in bands:
        draw.rectangle((70, y0, 1530, y1), fill=color)
        draw.text((92, y0 + 58), label, font=font(25, bold=True), fill="#0f172a")
    years = [2021, 2022, 2023, 2024, 2025, 2026]
    x_for_year = {year: 245 + idx * 245 for idx, year in enumerate(years)}
    for year, x in x_for_year.items():
        draw.line((x, 145, x, 790), fill="#cbd5e1", width=3)
        draw.text((x - 34, 795), str(year), font=font(25, bold=True), fill="#334155")
    points = [
        (2021, 205, "AlphaFold2", "Scientific tools"),
        (2023, 575, "ChemCrow", "Autonomous scientists"),
        (2024, 245, "AlphaFold 3", "Scientific tools"),
        (2024, 565, "AI Scientist v1", "Autonomous scientists"),
        (2025, 305, "Deep Research", "Scientific tools"),
        (2025, 410, "Claude Code / Codex", "Research copilots"),
        (2025, 625, "Co-scientist / AI-Researcher", "Autonomous scientists"),
        (2026, 700, "Kosmos / Aletheia", "Autonomous scientists"),
    ]
    for year, y, label, _ in points:
        x = x_for_year[year]
        draw.rounded_rectangle((x - 14, y - 14, x + 14, y + 14), radius=5, fill="#93c5fd", outline="#0f2f6f", width=4)
        label_font = font(20)
        label_x = x + 20
        if label_x + text_width(draw, label, label_font) > 1535:
            label_x = x - text_width(draw, label, label_font) - 24
        draw.text((label_x, y - 16), label, font=label_font, fill="#111827")
    save_image(image, path)


def recreate_autonomy_taxonomy(path: Path) -> None:
    require_pillow()
    image = Image.new("RGB", (1500, 585), "#ffffff")
    draw = ImageDraw.Draw(image)
    x = [8, 215, 650, 1070, 1492]
    y = [12, 74, 135, 195, 270, 355, 445, 570]
    headers = ["Dimension", "Scientific tools", "Research copilots", "AI Scientists / autonomous agents"]
    colors = ["#f8e8e8", "#f8f3e8", "#dcf6d5", "#d7ecfb"]
    for col in range(4):
        draw.rectangle((x[col], y[0], x[col + 1], y[-1]), fill=colors[col], outline="#ffffff", width=2)
        draw_centered(draw, (x[col], y[0], x[col + 1], y[1]), headers[col], font(22, bold=True))
    rows = [
        ("Core role", "Single-point capability enhancement tool", "Collaborative assistant for human researchers", "Goal-oriented closed-loop research system"),
        ("Human", "Operator / user", "Lead / co-worker", "Supervisor / evaluator"),
        ("Execution", "Suggestions or local results", "Partial workflow completion but still human-driven", "Long-horizon closed-loop execution with live error handling"),
        ("Feedback", "One-shot input/output", "Human-feedback-driven multi-round revision", "Iteration driven by experiments, external validation, and reflection"),
        ("Bottleneck", "Fragmented capability; limited workflow understanding", "Depends on human context organization and decisions", "Ideation, long-horizon consistency, reliable verification, scientific judgment"),
        ("Examples", "AlphaFold, Deep Research, Nano Banana", "Claude Code, Codex, GitHub Copilot", "AI co-scientist, The AI Scientist, Kosmos, Aletheia"),
    ]
    for ridx, row in enumerate(rows, start=1):
        for col, text in enumerate(row):
            draw.rectangle((x[col], y[ridx], x[col + 1], y[ridx + 1]), outline="#ffffff", width=2)
            draw_centered(draw, (x[col] + 8, y[ridx] + 4, x[col + 1] - 8, y[ridx + 1] - 4), text, font(18, bold=col == 0))
    save_image(image, path)


def recreate_core_workflow(path: Path) -> None:
    require_pillow()
    image = Image.new("RGB", (1368, 355), "#ffffff")
    draw = ImageDraw.Draw(image)
    cards = [
        ("Ideation", ["select materials", "structure knowledge", "generate hypotheses"], "#dff1ff"),
        ("Automated experimentation", ["design experiments", "run code/simulations", "analyze results"], "#e4f8ea"),
        ("Long-horizon research", ["decompose tasks", "call tools", "plan with memory"], "#f0e7ff"),
    ]
    boxes = [(23, 39, 358, 337), (508, 39, 847, 337), (998, 39, 1343, 337)]
    for idx, (title, body, color) in enumerate(cards):
        draw_card(draw, boxes[idx], title, body, color)
        if idx < 2:
            draw_arrow(draw, (boxes[idx][2] + 25, 188), (boxes[idx + 1][0] - 25, 188))
    save_image(image, path)


def recreate_ideation_pipeline(path: Path) -> None:
    require_pillow()
    image = Image.new("RGB", (1450, 505), "#ffffff")
    draw = ImageDraw.Draw(image)
    cards = [
        ("1", "Material selection", "Literature / data / priors", "#e0f2fe", "#0284c7"),
        ("2", "Capability internalization", "SFT / RL", "#ede9fe", "#7c3aed"),
        ("3", "Human-AI interaction", "Blanks / feedback / co-creation", "#dcfce7", "#16a34a"),
        ("4", "Ideation evaluation", "Novelty / feasibility", "#fff7ed", "#ea580c"),
    ]
    boxes = [(45, 45, 340, 265), (405, 45, 700, 265), (765, 45, 1060, 265), (1125, 45, 1420, 265)]
    for idx, (number, title, body, fill, accent) in enumerate(cards):
        box = boxes[idx]
        draw.rounded_rectangle(box, radius=22, fill=fill, outline=accent, width=3)
        draw.ellipse((box[0] + 22, box[1] + 20, box[0] + 70, box[1] + 68), fill=accent)
        draw_centered(draw, (box[0] + 22, box[1] + 20, box[0] + 70, box[1] + 68), number, font(20, bold=True), "#ffffff")
        draw_centered(draw, (box[0] + 24, box[1] + 78, box[2] - 24, box[1] + 148), title, font(23, bold=True), accent)
        body_font = font(19)
        body_lines = wrap_text(draw, body, body_font, box[2] - box[0] - 58)
        body_y = box[1] + 150
        for line in body_lines:
            line_w = text_width(draw, line, body_font)
            draw.text((box[0] + ((box[2] - box[0]) - line_w) // 2, body_y), line, font=body_font, fill="#334155")
            body_y += body_font.size + 7
        if idx < 3:
            draw_arrow(draw, (box[2] + 18, 155), (boxes[idx + 1][0] - 18, 155))
    draw.rounded_rectangle((190, 350, 1260, 430), radius=22, fill="#ffffff", outline="#cbd5e1", width=3)
    draw_centered(
        draw,
        (215, 350, 1235, 430),
        "Core: choose materials first -> internalize ideation capability -> jointly screen and evaluate.",
        font(22),
        "#334155",
    )
    save_image(image, path)


def recreate_breakthrough_synthesis(path: Path) -> None:
    require_pillow()
    image = Image.new("RGB", (1500, 690), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.text((45, 28), "Depth: from benchmarks to scientific discovery", font=font(27, bold=True), fill="#c40012")
    columns = [
        ["MathQA", "GSM8K", "MATH", "AIME", "IMO", "FrontierMath", "Erdos Problem"],
        ["MBPP", "LiveCodeBench", "BigCodeBench", "RepoBench", "SWE-bench", "EXP-Bench", "AIRS-Bench"],
        ["Robin", "Virtual Lab", "SPARK", "EMSeek", "RoboChem-Flex", "BioProAgent", "Self-driving Lab"],
    ]
    x_positions = [120, 315, 540]
    for col, x in zip(columns, x_positions):
        y = 95
        for idx, item in enumerate(col):
            draw_centered(draw, (x - 90, y, x + 90, y + 34), item, font(20))
            if idx < len(col) - 1:
                draw_arrow(draw, (x, y + 39), (x, y + 70), fill="#ef4444", width=5)
            y += 72
    draw.text((785, 28), "Breadth: domain expansion", font=font(27, bold=True), fill="#0f2f6f")
    draw_centered(
        draw,
        (1100, 18, 1475, 82),
        "Experiments become easier to structure and quantify",
        font(21),
        "#2563eb",
    )
    timeline = [
        ("2013-2015", "Yeast genomics / drug screening"),
        ("2016-2019", "Organic synthesis / flow chemistry"),
        ("2020-2022", "Materials discovery / photocatalysts"),
        ("2023-2024", "Inorganic materials / nanomaterials"),
        ("2025-now", "Math, CS, protein engineering, gene editing, self-driving labs"),
    ]
    y = 110
    for idx, (year, domain) in enumerate(timeline):
        fill = "#eff6ff" if idx == 4 else "#ffffff"
        draw.rounded_rectangle((765, y - 12, 1470, y + 52), radius=12, fill=fill, outline="#3b82f6", width=2 if idx == 4 else 1)
        draw.text((795, y), year, font=font(22, bold=True), fill="#111827")
        draw_centered(draw, (985, y - 5, 1450, y + 45), domain, font(20), "#111827")
        y += 82
    draw_centered(
        draw,
        (740, 575, 1475, 660),
        "Research objects move from standardized, high-throughput domains to broader disciplines, complex workflows, and more diverse task forms.",
        font(22, bold=True),
        "#2563eb",
    )
    draw_centered(
        draw,
        (35, 595, 650, 670),
        "Difficulty rises as cases move from benchmarks toward open-ended scientific discovery.",
        font(22, bold=True),
        "#c40012",
    )
    save_image(image, path)


def recreate_human_ai_evolution(path: Path) -> None:
    require_pillow()
    image = Image.new("RGB", (1500, 760), "#ffffff")
    draw = ImageDraw.Draw(image)
    left = (95, 25, 675, 330)
    right = (825, 25, 1405, 330)
    draw.rounded_rectangle(left, radius=22, fill="#eef6ff", outline="#2563eb", width=3)
    draw.rounded_rectangle(right, radius=22, fill="#eefdf9", outline="#0f766e", width=3)
    draw_centered(draw, (left[0], left[1] + 18, left[2], left[1] + 86), "Human-led task completion", font(28, bold=True), "#0f4caa")
    draw_centered(draw, (right[0], right[1] + 18, right[2], right[1] + 86), "Collaboration and beyond", font(28, bold=True), "#0f766e")
    for idx, text in enumerate(["Human defines problem", "AI executes bounded task", "Human reviews and accepts"]):
        y = left[1] + 105 + idx * 56
        draw_centered(draw, (left[0] + 150, y, left[2] - 60, y + 42), text, font(23))
        if idx < 2:
            arrow_x = left[0] + 105
            draw_arrow(draw, (arrow_x, y + 38), (arrow_x, y + 68), width=4)
    draw_centered(draw, (left[0] + 20, left[3] - 44, left[2] - 20, left[3] - 10), "Copilot / Offloading", font(20, bold=True), "#0f4caa")
    for idx, text in enumerate(["Co-shape problem representation", "Dynamically coordinate paths", "Explore jointly with human responsibility"]):
        y = right[1] + 105 + idx * 56
        draw_centered(draw, (right[0] + 150, y, right[2] - 55, y + 42), text, font(23))
        if idx < 2:
            arrow_x = right[0] + 105
            draw_arrow(draw, (arrow_x, y + 38), (arrow_x, y + 68), fill="#0f766e", width=4)
    draw_centered(draw, (right[0] + 20, right[3] - 48, right[2] - 20, right[3] - 12), "Collaboration / Autonomy", font(20, bold=True), "#0f766e")
    draw_arrow(draw, (705, 175), (795, 175), fill="#2563eb", width=8)
    draw_centered(draw, (680, 205, 820, 285), "AI initiative rises; relationship tightens", font(18, bold=True), "#2563eb")
    rows = [
        ("Problem and goal", "Human defines goals; AI responds within the given frame", "Human and AI co-shape representations, subtasks, and priorities"),
        ("Workflow allocation", "Human assigns bounded, low-risk, verifiable work", "Dynamic division of labor and path selection"),
        ("Evidence production", "AI provides suggestions, drafts, or local analysis; human validates", "Joint hypotheses, reasoning paths, counterexamples, and intermediate judgments"),
        ("Control and responsibility", "Human reviews, accepts, rejects, and bounds offloading", "Human keeps final responsibility while AI substantively shapes direction"),
    ]
    x = [35, 290, 875, 1465]
    y0 = 375
    row_h = 70
    for ridx, row in enumerate([("Dimension", "Human-led task completion", "Collaboration and beyond")] + rows):
        y = y0 + ridx * row_h
        fill = "#0f75bc" if ridx == 0 else ("#e2e8f0" if ridx % 2 else "#f1f5f9")
        for col in range(3):
            draw.rectangle((x[col], y, x[col + 1], y + row_h), fill=fill, outline="#ffffff", width=2)
            color = "#ffffff" if ridx == 0 else "#111827"
            draw_centered(draw, (x[col] + 10, y + 6, x[col + 1] - 10, y + row_h - 6), row[col], font(17, bold=(ridx == 0 or col == 0)), color)
    save_image(image, path)


RECREATORS = {
    "background_timeline": recreate_background_timeline,
    "autonomy_taxonomy": recreate_autonomy_taxonomy,
    "core_workflow": recreate_core_workflow,
    "ideation_pipeline": recreate_ideation_pipeline,
    "breakthrough_synthesis": recreate_breakthrough_synthesis,
    "human_ai_evolution": recreate_human_ai_evolution,
}


def recreate_candidate_image(candidate: Candidate, output_path: Path) -> None:
    recreator = RECREATORS.get(candidate.selection_role)
    if recreator is None:
        recreate_core_workflow(output_path)
        return
    recreator(output_path)


def create_usable_asset(
    candidate: Candidate,
    source_crop_path: Path,
    output_path: Path,
    output_dir: Path,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if candidate.asset_strategy == "direct_original_crop":
        shutil.copyfile(source_crop_path, output_path)
        return (), (), ()
    if candidate.asset_strategy == "latex_table" and candidate.selection_role == "autonomy_taxonomy":
        table_rel = f"tables/{candidate.candidate_id}_{candidate.selection_role}.tex"
        render_autonomy_taxonomy_table(output_dir / table_rel, output_path)
        return (), (), (table_rel,)
    if candidate.asset_strategy == "split_tikz" and candidate.selection_role == "breakthrough_synthesis":
        depth_tex_rel = f"tikz/{candidate.candidate_id}_{candidate.selection_role}_depth.tex"
        breadth_tex_rel = f"tikz/{candidate.candidate_id}_{candidate.selection_role}_breadth.tex"
        breadth_rel = f"recreated/{candidate.candidate_id}_{candidate.selection_role}_breadth.png"
        render_breakthrough_depth_tikz(output_dir / depth_tex_rel, output_path)
        render_breakthrough_breadth_tikz(output_dir / breadth_tex_rel, output_dir / breadth_rel)
        return (breadth_rel,), (depth_tex_rel, breadth_tex_rel), ()
    if candidate.asset_strategy == "split_tikz_table" and candidate.selection_role == "human_ai_evolution":
        upper_tex_rel = f"tikz/{candidate.candidate_id}_{candidate.selection_role}_upper.tex"
        table_tex_rel = f"tables/{candidate.candidate_id}_{candidate.selection_role}_table.tex"
        table_png_rel = f"recreated/{candidate.candidate_id}_{candidate.selection_role}_table.png"
        render_human_ai_tikz(output_dir / upper_tex_rel, output_path)
        render_human_ai_table(output_dir / table_tex_rel, output_dir / table_png_rel)
        return (table_png_rel,), (upper_tex_rel,), (table_tex_rel,)
    if candidate.asset_strategy == "tikz_redraw" and candidate.selection_role == "core_workflow":
        tex_rel = f"tikz/{candidate.candidate_id}_{candidate.selection_role}.tex"
        render_core_workflow_tikz(output_dir / tex_rel, output_path)
        return (), (tex_rel,), ()
    if candidate.asset_strategy == "tikz_redraw" and candidate.selection_role == "ideation_pipeline":
        tex_rel = f"tikz/{candidate.candidate_id}_{candidate.selection_role}.tex"
        render_ideation_pipeline_tikz(output_dir / tex_rel, output_path)
        return (), (tex_rel,), ()
    if candidate.asset_strategy == "tikz_redraw" and candidate.selection_role == "human_ai_evolution":
        tex_rel = f"tikz/{candidate.candidate_id}_{candidate.selection_role}.tex"
        render_human_ai_tikz(output_dir / tex_rel, output_path)
        return (), (tex_rel,), ()
    recreate_candidate_image(candidate, output_path)
    return (), (), ()


def recreation_prompt(candidate: Candidate) -> str:
    if candidate.asset_strategy == "direct_original_crop":
        primary_request = (
            "Use the complete original author-composed figure crop directly. "
            "Do not simplify or redraw it, because the dense timeline labels are the evidence."
        )
    elif candidate.asset_strategy == "compact_redraw":
        primary_request = (
            "Redraw only the core diagram content as a compact English figure. "
            "Remove slide title, subtitle, comments, footers, and other presentation chrome."
        )
    elif candidate.asset_strategy == "latex_table":
        primary_request = (
            "Represent this taxonomy or comparison visual as a reusable LaTeX table, "
            "with the rendered PNG used only as a preview for planning and quality checks."
        )
    elif candidate.asset_strategy == "split_tikz":
        primary_request = (
            "Split the source visual into separate TikZ-backed figure assets when it contains distinct visual arguments. "
            "Keep arrows aligned with their text chains and retain each generated .tex source."
        )
    elif candidate.asset_strategy == "split_tikz_table":
        primary_request = (
            "Split the source visual into a TikZ-backed conceptual figure and a separate LaTeX table. "
            "Keep the figure focused on the core visual relationship and move comparison rows into the table source."
        )
    elif candidate.asset_strategy == "tikz_redraw":
        primary_request = (
            "Recreate the structured visual as a TikZ-backed English figure. "
            "Use aligned arrows, reusable .tex source, and figure-only framing without slide chrome."
        )
    else:
        primary_request = "Recreate the author-supplied slide visual as a clean English academic survey figure."
    return f"""# Recreate Extracted Visual Candidate

Use case: productivity-visual / scientific-educational
Source: {candidate.source_file}, page {candidate.page}
Candidate: {candidate.candidate_id}
Survey role: {candidate.selection_role}
Reuse policy: {candidate.reuse_policy}
Asset strategy: {candidate.asset_strategy}

Primary request:
{primary_request}

Source title:
{candidate.title}

Source text excerpt:
{candidate.text_excerpt}

Design constraints:
- Do not paste the original PPT slide or paper screenshots.
- Translate or rewrite Chinese labels in English.
- Preserve the conceptual structure that supports the survey argument.
- Use professional readable typography, high contrast, and a white background.
- Avoid decorative slide chrome, page numbers, workshop-only wording, and borrowed paper panels.

Selection rationale:
{candidate.selection_rationale}
"""


def candidate_excerpt(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned[:500]


def collect_pdf_decks(source_dir: Path) -> list[SlideDeck]:
    decks: list[SlideDeck] = []
    for item in scan_materials(source_dir):
        if item.kind != "slide_deck":
            continue
        abs_path = source_dir / item.path
        if abs_path.suffix.lower() != ".pdf":
            continue
        decks.append(
            SlideDeck(
                rel_path=item.path,
                abs_path=abs_path,
                sha256=item.sha256,
                page_count=pdf_page_count(abs_path),
            )
        )
    return decks


def read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def source_from_manifest(workspace: Path) -> Path | None:
    manifest = read_json_if_exists(workspace / "manifest.json")
    if not manifest:
        return None
    value = str(manifest.get("source_dir") or "")
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.exists() else None


def resolve_source_and_workspace(input_path: Path, workspace_arg: str | None) -> tuple[Path, Path]:
    input_path = input_path.expanduser().resolve()
    if workspace_arg:
        workspace = Path(workspace_arg).expanduser().resolve()
        source = source_from_manifest(workspace) or input_path
        return source, workspace
    if (input_path / "manifest.json").exists():
        workspace = input_path
        source = source_from_manifest(workspace) or workspace.parent
        return source, workspace
    if (input_path / ".easysurvey" / "manifest.json").exists():
        return input_path, input_path / ".easysurvey"
    return input_path, input_path / ".easysurvey"


def is_cache_valid(
    manifest_path: Path,
    fingerprints: list[dict[str, Any]],
    settings: dict[str, Any],
) -> bool:
    existing = read_json_if_exists(manifest_path)
    if not existing:
        return False
    if existing.get("extractor_version") != EXTRACTOR_VERSION:
        return False
    if existing.get("source_fingerprints") != fingerprints:
        return False
    if existing.get("settings") != settings:
        return False
    root = manifest_path.parent
    quality_report = existing.get("quality_report_path")
    if quality_report and not (root / quality_report).exists():
        return False
    for candidate in existing.get("candidates", []):
        if candidate.get("quality_gate", {}).get("status") != "PASS":
            return False
        for key in ("source_crop_path", "recreated_path", "prompt_path"):
            rel = candidate.get(key)
            if rel and not (root / rel).exists():
                return False
        for key in ("additional_asset_paths", "tikz_source_paths", "table_source_paths"):
            for rel in candidate.get(key, []) or []:
                if rel and not (root / rel).exists():
                    return False
    return True


def write_candidates_csv(path: Path, candidates: list[Candidate]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "candidate_id",
                "source_file",
                "page",
                "source_crop_path",
                "recreated_path",
                "additional_asset_paths",
                "prompt_path",
                "tikz_source_paths",
                "table_source_paths",
                "preferred_manuscript_format",
                "manuscript_source_paths",
                "asset_strategy",
                "classification",
                "reuse_policy",
                "importance_score",
                "target_section",
                "selection_role",
                "selection_rationale",
                "reasons",
                "title",
                "text_excerpt",
            ],
        )
        writer.writeheader()
        for candidate in candidates:
            row = candidate.__dict__.copy()
            row["reasons"] = ";".join(candidate.reasons)
            row["additional_asset_paths"] = ";".join(candidate.additional_asset_paths)
            row["tikz_source_paths"] = ";".join(candidate.tikz_source_paths)
            row["table_source_paths"] = ";".join(candidate.table_source_paths)
            row["preferred_manuscript_format"] = preferred_manuscript_format(candidate)
            row["manuscript_source_paths"] = ";".join(manuscript_source_paths(candidate))
            writer.writerow(row)


def write_index(
    path: Path,
    candidates: list[Candidate],
    source_dir: Path,
    quality_results: dict[str, dict[str, Any]],
) -> None:
    lines = [
        "# Extracted Slide Visual Candidates",
        "",
        f"Source directory: `{source_dir}`",
        "",
        "The extractor ranks a larger slide pool but writes only the final",
        "survey-aligned visual set. Final assets may be complete original crops",
        "for dense author-composed figures or compact English redraws for simpler",
        "process diagrams; source crops are retained for audit.",
        "",
    ]
    for candidate in sorted(candidates, key=lambda item: (ROLE_ORDER.get(item.selection_role, 99), item.page)):
        lines.extend(
            [
                f"## {candidate.candidate_id}",
                "",
                f"- Source: `{candidate.source_file}`, page {candidate.page}",
                f"- Survey role: `{candidate.selection_role}`",
                f"- Asset strategy: `{candidate.asset_strategy}`",
                f"- Classification: `{candidate.classification}`",
                f"- Reuse policy: `{candidate.reuse_policy}`",
                f"- Quality gate: `{quality_results.get(candidate.candidate_id, {}).get('status', 'UNKNOWN')}`",
                f"- Importance score: {candidate.importance_score}",
                f"- Target section: {candidate.target_section}",
                f"- Reasons: {', '.join(candidate.reasons)}",
                f"- Selection rationale: {candidate.selection_rationale}",
                "",
                f"![usable {candidate.candidate_id}]({candidate.recreated_path})",
                "",
                f"Primary usable asset: `{candidate.recreated_path}`",
                "",
                f"Preferred manuscript format: `{preferred_manuscript_format(candidate)}`",
                "",
                "Preferred manuscript source:",
                "",
                *[f"- `{path}`" for path in manuscript_source_paths(candidate)],
                "",
                f"Audit source crop: `{candidate.source_crop_path}`",
                "",
                f"Prompt/spec: `{candidate.prompt_path}`",
                "",
            ]
        )
        for asset_path in candidate.additional_asset_paths:
            lines.extend(
                [
                    f"![usable split {candidate.candidate_id}]({asset_path})",
                    "",
                    f"Additional usable asset: `{asset_path}`",
                    "",
                ]
            )
        if candidate.tikz_source_paths:
            lines.extend(
                [
                    "TikZ source:",
                    "",
                    *[f"- `{path}`" for path in candidate.tikz_source_paths],
                    "",
                ]
            )
        if candidate.table_source_paths:
            lines.extend(
                [
                    "LaTeX table source:",
                    "",
                    *[f"- `{path}`" for path in candidate.table_source_paths],
                    "",
                ]
            )
    path.write_text("\n".join(lines), encoding="utf-8")


def extract(args: argparse.Namespace) -> dict[str, Any]:
    require_tool("pdfinfo")
    require_tool("pdftotext")
    require_tool("pdftoppm")

    source_dir, workspace = resolve_source_and_workspace(Path(args.path), args.workspace)
    if not source_dir.is_dir():
        raise SystemExit(f"source directory is not a directory: {source_dir}")
    output_dir = Path(args.out).expanduser().resolve() if args.out else workspace / "extracted_images"
    output_dir.mkdir(parents=True, exist_ok=True)

    decks = collect_pdf_decks(source_dir)
    settings = {
        "opening_pages": args.opening_pages,
        "part_window": args.part_window,
        "subpart_window": args.subpart_window,
        "dpi": args.dpi,
        "max_final_images": args.max_final_images,
        "selection": "rank slide pool, then write <= max_final_images quality-gated usable visual assets",
    }
    fingerprints = [
        {"path": deck.rel_path, "sha256": deck.sha256, "pages": deck.page_count}
        for deck in decks
    ]
    manifest_path = output_dir / "extraction_manifest.json"
    if not args.force and is_cache_valid(manifest_path, fingerprints, settings):
        existing = read_json_if_exists(manifest_path) or {}
        print(f"status: cached")
        print(f"extracted_images: {output_dir}")
        print(f"candidates: {len(existing.get('candidates', []))}")
        return existing

    for directory_name in ("slides", "source_crops", "recreated", "prompts", "tikz", "tables"):
        directory = output_dir / directory_name
        if directory.exists():
            shutil.rmtree(directory)
    (output_dir / "source_crops").mkdir(parents=True, exist_ok=True)
    (output_dir / "recreated").mkdir(parents=True, exist_ok=True)
    (output_dir / "prompts").mkdir(parents=True, exist_ok=True)
    (output_dir / "tikz").mkdir(parents=True, exist_ok=True)
    (output_dir / "tables").mkdir(parents=True, exist_ok=True)

    candidate_pool: list[Candidate] = []
    deck_summaries: list[dict[str, Any]] = []
    deck_by_path = {deck.rel_path: deck for deck in decks}
    for deck_index, deck in enumerate(decks, start=1):
        page_texts = pdf_page_texts(deck.abs_path, deck.page_count)
        page_reasons, boundaries = select_candidate_pages(
            page_texts,
            opening_pages=args.opening_pages,
            part_window=args.part_window,
            subpart_window=args.subpart_window,
        )
        selected_pages = sorted(page_reasons)
        for page in selected_pages:
            text = page_texts[page - 1] if page <= len(page_texts) else ""
            classification, reuse_policy, score = classify_candidate(text, page_reasons[page])
            role, role_score, rationale = survey_role_for_candidate(line_title(text), text, page)
            asset_strategy = asset_strategy_for_role(role)
            final_score = max(score, role_score)
            candidate_pool.append(
                Candidate(
                    candidate_id=f"deck{deck_index:02d}_p{page:03d}",
                    source_file=deck.rel_path,
                    page=page,
                    source_crop_path="",
                    recreated_path="",
                    prompt_path="",
                    additional_asset_paths=(),
                    tikz_source_paths=(),
                    table_source_paths=(),
                    asset_strategy=asset_strategy,
                    classification=classification,
                    reuse_policy=reuse_policy_for_asset_strategy(reuse_policy, asset_strategy),
                    importance_score=final_score,
                    target_section=target_section_for_page(page, boundaries),
                    selection_role=role,
                    selection_rationale=rationale,
                    reasons=tuple(sorted(page_reasons[page])),
                    title=line_title(text),
                    text_excerpt=candidate_excerpt(text),
                )
            )
        deck_summaries.append(
            {
                "path": deck.rel_path,
                "pages": deck.page_count,
                "part_boundaries": boundaries,
                "candidate_pool_pages": selected_pages,
            }
        )

    selected_candidates: list[Candidate] = []
    quality_results: dict[str, dict[str, Any]] = {}
    for candidate in select_final_candidates(candidate_pool, args.max_final_images):
        deck = deck_by_path[candidate.source_file]
        crop_rel = f"source_crops/{candidate.candidate_id}_crop.png"
        asset_role_suffix = (
            f"{candidate.selection_role}_depth"
            if candidate.asset_strategy == "split_tikz" and candidate.selection_role == "breakthrough_synthesis"
            else candidate.selection_role
        )
        recreated_rel = f"recreated/{candidate.candidate_id}_{asset_role_suffix}.png"
        prompt_rel = f"prompts/{candidate.candidate_id}_{candidate.selection_role}.md"
        source_crop_path = output_dir / crop_rel
        crop_reference(deck.abs_path, candidate.page, args.dpi, candidate.selection_role, source_crop_path)
        recreated_path = output_dir / recreated_rel
        additional_asset_paths, tikz_source_paths, table_source_paths = create_usable_asset(
            candidate,
            source_crop_path,
            recreated_path,
            output_dir,
        )
        (output_dir / prompt_rel).write_text(recreation_prompt(candidate), encoding="utf-8")
        final_candidate = Candidate(
            candidate_id=candidate.candidate_id,
            source_file=candidate.source_file,
            page=candidate.page,
            source_crop_path=crop_rel,
            recreated_path=recreated_rel,
            prompt_path=prompt_rel,
            additional_asset_paths=additional_asset_paths,
            tikz_source_paths=tikz_source_paths,
            table_source_paths=table_source_paths,
            asset_strategy=candidate.asset_strategy,
            classification=candidate.classification,
            reuse_policy=candidate.reuse_policy,
            importance_score=candidate.importance_score,
            target_section=candidate.target_section,
            selection_role=candidate.selection_role,
            selection_rationale=candidate.selection_rationale,
            reasons=candidate.reasons,
            title=candidate.title,
            text_excerpt=candidate.text_excerpt,
        )
        selected_candidates.append(final_candidate)
        quality_results[final_candidate.candidate_id] = assess_candidate_quality(
            final_candidate,
            source_crop_path,
            [recreated_path] + [output_dir / rel_path for rel_path in additional_asset_paths],
        )

    write_candidates_csv(output_dir / "candidates.csv", selected_candidates)
    write_json(output_dir / "quality_report.json", quality_results)
    failed_quality = [
        f"{candidate_id}: {result}"
        for candidate_id, result in quality_results.items()
        if result.get("status") != "PASS"
    ]
    if failed_quality:
        raise SystemExit("quality gate failed for selected images:\n" + "\n".join(failed_quality))
    write_index(output_dir / "index.md", selected_candidates, source_dir, quality_results)
    manifest = {
        "schema_version": 1,
        "extractor_version": EXTRACTOR_VERSION,
        "created_at": utc_now(),
        "source_dir": str(source_dir),
        "workspace": str(workspace),
        "output_dir": str(output_dir),
        "source_fingerprints": fingerprints,
        "settings": settings,
        "heuristics": {
            "goal": "Cache a small set of usable visual candidates before survey generation.",
            "selection_logic": [
                "scan deck text and select a larger candidate pool from openings, part starts, part ends, and summary/title pages",
                "rank candidates by survey role, not by slide order alone",
                "keep at most max_final_images candidates",
                "save a complete source crop for audit and a usable final asset for downstream survey use",
            ],
            "reuse_policy": {
                "author_composed": "use a complete original crop for dense author-made figures or a compact redraw for simple diagrams",
                "preserve_complete_author_crop": "final asset is a complete crop of a dense author-created visual",
                "compact_redraw_core_only": "final asset is a redraw of only the core diagram without slide chrome",
                "latex_table": "final asset is rendered from retained LaTeX table source",
                "split_tikz_redraw": "final assets are split TikZ-backed redraws from one selected source visual",
                "split_tikz_and_latex_table": "final assets are split into a TikZ-backed visual and a LaTeX table",
                "tikz_redraw": "final asset is rendered from retained TikZ source",
                "mixed_author_synthesis": "reuse author structure only; remove borrowed panels",
                "borrowed_paper_figure": "exclude direct reuse; cite source instead",
                "decorative_or_transition": "inspect before use",
            },
        },
        "decks": deck_summaries,
        "candidate_pool_count": len(candidate_pool),
        "final_candidate_count": len(selected_candidates),
        "max_final_images": args.max_final_images,
        "quality_report_path": "quality_report.json",
        "candidates": [
            candidate.__dict__
            | {
                "reasons": list(candidate.reasons),
                "preferred_manuscript_format": preferred_manuscript_format(candidate),
                "manuscript_source_paths": list(manuscript_source_paths(candidate)),
                "quality_gate": quality_results.get(candidate.candidate_id, {}),
            }
            for candidate in selected_candidates
        ],
    }
    write_json(manifest_path, manifest)
    print("status: extracted")
    print(f"extracted_images: {output_dir}")
    print(f"decks: {len(decks)}")
    print(f"candidate_pool: {len(candidate_pool)}")
    print(f"candidates: {len(selected_candidates)}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="materials directory or EasySurvey workspace")
    parser.add_argument("--workspace", help="workspace to use when PATH is a materials directory")
    parser.add_argument("--out", help="override extracted_images output directory")
    parser.add_argument("--force", action="store_true", help="ignore cache and re-render selected pages")
    parser.add_argument("--opening-pages", type=int, default=6)
    parser.add_argument("--part-window", type=int, default=4)
    parser.add_argument("--subpart-window", type=int, default=2)
    parser.add_argument("--dpi", type=int, default=120)
    parser.add_argument(
        "--max-final-images",
        type=int,
        default=DEFAULT_MAX_FINAL_IMAGES,
        help="maximum quality-gated usable visual candidates to write",
    )
    parser.add_argument(
        "--max-candidates",
        type=int,
        help="deprecated alias for --max-final-images",
    )
    args = parser.parse_args()
    if args.max_candidates is not None:
        args.max_final_images = args.max_candidates
    extract(args)


if __name__ == "__main__":
    main()
