"""Shared helpers for EasySurvey scripts."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_BUDGET = {
    "target_pages": 8,
    "min_references": 15,
    "max_references": 40,
    "max_figures": 3,
    "max_tables": 4,
    "review_type": "auto",
}

TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".rst"}
WORD_EXTENSIONS = {".docx"}
SLIDE_EXTENSIONS = {".ppt", ".pptx", ".key"}
PDF_EXTENSIONS = {".pdf"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"}
DATA_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls", ".json", ".yaml", ".yml"}
LATEX_EXTENSIONS = {".tex", ".cls", ".sty", ".bst", ".bib"}
TEMPLATE_EXTENSIONS = {".zip"}

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


@dataclass
class Material:
    path: str
    kind: str
    role: str
    size_bytes: int
    sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "kind": self.kind,
            "role": self.role,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
        }


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def classify_file(path: Path) -> tuple[str, str]:
    name = path.name.lower()
    suffix = path.suffix.lower()

    if suffix in WORD_EXTENSIONS:
        if any(token in name for token in ("material", "materials", "workshop", "tw")):
            return "word_document", "single_file_source"
        if any(token in name for token in ("literature", "literatures", "reference", "references", "bibliography")):
            return "word_document", "user_seed_literature"
        return "word_document", "source_material"
    if suffix in PDF_EXTENSIONS:
        if any(token in name for token in ("slide", "ppt", "workshop", "tw")):
            return "slide_deck", "structure_context"
        return "pdf", "source_material"
    if suffix in SLIDE_EXTENSIONS:
        return "slide_deck", "structure_context"
    if suffix in TEXT_EXTENSIONS:
        if any(token in name for token in ("literature", "literatures", "reference", "references", "bibliography")):
            return "reference_list", "user_seed_literature"
        if any(token in name for token in ("transcript", "transcription", "record")):
            return "transcript", "workshop_discussion"
        if "readme" in name:
            return "readme", "orientation"
        return "note", "source_material"
    if suffix == ".bib":
        return "bibliography", "literature_records"
    if suffix in IMAGE_EXTENSIONS:
        return "image", "visual_asset"
    if suffix in DATA_EXTENSIONS:
        return "data", "structured_material"
    if suffix in LATEX_EXTENSIONS:
        return "latex", "template_or_draft"
    if suffix in TEMPLATE_EXTENSIONS:
        if zip_contains_latex(path):
            return "latex_template_zip", "template"
        return "archive", "source_material"
    return "unknown", "source_material"


def zip_contains_latex(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as zf:
            return any(Path(name).suffix.lower() in LATEX_EXTENSIONS for name in zf.namelist())
    except zipfile.BadZipFile:
        return False


def scan_materials(source_dir: Path) -> list[Material]:
    materials: list[Material] = []
    for path in sorted(source_dir.rglob("*")):
        if not path.is_file():
            continue
        if any(part.startswith(".easysurvey") for part in path.parts):
            continue
        if ".git" in path.parts:
            continue
        kind, role = classify_file(path)
        materials.append(
            Material(
                path=rel_posix(path, source_dir),
                kind=kind,
                role=role,
                size_bytes=path.stat().st_size,
                sha256=sha256_file(path),
            )
        )
    return materials


def _docx_text_from_element(element: ET.Element) -> str:
    parts: list[str] = []
    for node in element.iter():
        if node.tag == f"{{{W_NS}}}t":
            parts.append(node.text or "")
        elif node.tag == f"{{{W_NS}}}tab":
            parts.append("\t")
        elif node.tag in {f"{{{W_NS}}}br", f"{{{W_NS}}}cr"}:
            parts.append("\n")
    return "".join(parts)


def extract_docx_text(path: Path) -> str:
    """Extract a deterministic plain-text view from a Word document.

    The core workflow must not require a user-authored schema or external API.
    This intentionally uses only the OOXML zip/XML representation so `.docx`
    materials can seed titles, outlines, references, and source alignment even
    when optional Word libraries are unavailable.
    """
    try:
        with zipfile.ZipFile(path) as zf:
            document_xml = zf.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile):
        return ""

    try:
        root = ET.fromstring(document_xml)
    except ET.ParseError:
        return ""

    body = root.find(f".//{{{W_NS}}}body")
    if body is None:
        return ""

    lines: list[str] = []
    for child in body:
        if child.tag == f"{{{W_NS}}}p":
            text = re.sub(r"[ \t]+", " ", _docx_text_from_element(child)).strip()
            if text:
                lines.append(text)
        elif child.tag == f"{{{W_NS}}}tbl":
            rows: list[str] = []
            for row in child.findall(f".//{{{W_NS}}}tr"):
                cells = [
                    re.sub(r"[ \t]+", " ", _docx_text_from_element(cell)).strip()
                    for cell in row.findall(f"./{{{W_NS}}}tc")
                ]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                lines.extend(rows)
    return "\n".join(lines)


def read_text_sample(path: Path, max_chars: int = 12000) -> str:
    if path.suffix.lower() in WORD_EXTENSIONS:
        return extract_docx_text(path)[:max_chars]
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:max_chars]
    except OSError:
        return ""


def synthesize_title(source_dir: Path, materials: list[Material]) -> str:
    text = ""
    for item in materials:
        if item.kind in {"transcript", "note", "readme", "word_document"}:
            text += "\n" + read_text_sample(source_dir / item.path, max_chars=8000)
    lower = text.lower()
    if "agentic multimodal intelligence" in lower or "多模态行动智能" in text:
        return "Agentic Multimodal Intelligence: A Literature Survey"
    if "ai scientist" in lower or "autonomous research" in lower:
        return "AI Scientists and Autonomous Research Systems: A Literature Survey"
    if "spatial intelligence" in lower and "world model" in lower:
        return "Spatial Intelligence and World Models: A Literature Review"
    if materials:
        stem = Path(materials[0].path).stem.replace("_", " ").replace("-", " ").strip()
        stem = re.sub(r"\s+", " ", stem)
        if stem:
            return f"{stem.title()}: A Literature Review"
    return f"{source_dir.name.replace('_', ' ').replace('-', ' ').title()}: A Literature Review"


def infer_review_profile(source_dir: Path, materials: list[Material]) -> dict[str, Any]:
    """Infer a lightweight review stance from local text materials."""
    text = ""
    for item in materials:
        if item.kind in {"transcript", "note", "readme", "word_document"}:
            text += "\n" + read_text_sample(source_dir / item.path, max_chars=40000)
    lower = text.lower()

    if "agentic multimodal intelligence" in lower or "多模态行动智能" in text:
        return {
            "stance": (
                "Single-file workshop-material survey on the shift from multimodal "
                "understanding models toward agentic systems that observe, plan, "
                "act, verify, and improve in digital and physical environments."
            ),
            "thesis": (
                "Agentic multimodal intelligence should be reviewed as a systems "
                "transition: foundation models, environments, tools, memory, "
                "feedback, and harnesses jointly determine whether multimodal "
                "models can move from perception to reliable action."
            ),
            "questions": [
                "How are agentic multimodal foundation models changing the boundary between perception, reasoning, and action?",
                "What infrastructure turns multimodal model capability into stable multi-step agent behavior?",
                "How do physical-world and digital-world agent systems differ in action representation, verification, latency, and safety constraints?",
                "Which evaluation and training loops are needed to measure and improve process-level multimodal agency?",
            ],
            "sections": [
                "Introduction: from multimodal perception to action-oriented intelligence",
                "Agentic multimodal foundation models and unified representation",
                "General multimodal agent systems: benchmarks, environments, harnesses, and training loops",
                "Physical-world agents: VLA, world-action models, robotics, and embodied control",
                "Digital-world agents: GUI, Web, voice, simulation, and workflow harnesses",
                "Cross-cutting synthesis: action semantics, verification, memory, feedback, and safety",
                "Open problems and future research agenda",
                "Conclusion",
            ],
            "search_families": [
                "agentic multimodal large language models and GUI-capable MLLMs",
                "omnimodal and unified-token multimodal foundation models",
                "multimodal agent benchmarks, environments, and process-aware evaluation",
                "vision-language-action models, world-action models, and embodied agents",
                "GUI, Web, voice, and operating-system agents",
                "harnesses, verifiers, memory, online reinforcement learning, and data flywheels for agents",
            ],
        }

    if "ai scientist" in lower or "autonomous research" in lower:
        return {
            "stance": (
                "Workshop-informed conceptual survey on the shift from scientific "
                "tools and research copilots toward end-to-end autonomous research "
                "systems."
            ),
            "thesis": (
                "AI Scientist systems should be reviewed as long-horizon closed-loop "
                "research systems: they combine ideation, experiment execution, "
                "memory/self-evolution, domain-specific breakthroughs, evaluation, "
                "and human oversight rather than a single tool capability."
            ),
            "questions": [
                "How did AI-for-science systems evolve from tools to copilots to autonomous research agents?",
                "What core mechanisms enable long-running AI Scientist workflows?",
                "Which breakthrough cases demonstrate end-to-end research capability across domains?",
                "How should humans collaborate with, supervise, and evaluate AI Scientist systems?",
            ],
            "sections": [
                "Introduction: why AI Scientist systems became timely in 2025-2026",
                "Background: from scientific tools to research copilots and autonomous scientists",
                "Review methodology and literature boundary",
                "Core mechanisms: ideation, automatic experiments, harnesses, memory, and self-evolution",
                "Breakthrough cases across machine learning, data science, mathematics, and natural science",
                "Evaluation and benchmark shifts toward executable research capability",
                "Human-AI collaboration, oversight, and effects on the scientific community",
                "Open problems and future directions",
                "Conclusion",
            ],
            "search_families": [
                "AI Scientist and autonomous research system surveys",
                "scientific ideation and literature-structured hypothesis generation",
                "automatic experiment execution and code optimization agents",
                "long-horizon agent memory, self-evolution, and research harnesses",
                "AI co-scientist, virtual lab, and domain breakthrough case studies",
                "benchmarks for executable scientific discovery and research agents",
            ],
        }

    return {
        "stance": (
            "Focused literature review derived from the provided materials and refined by the active agent."
        ),
        "thesis": "To be refined by the active agent after reading the materials.",
        "questions": [
            "What research area and technical transition do the materials identify?",
            "What literature families are needed to support the survey's taxonomy?",
            "Where do the materials suggest gaps, disagreements, or future directions?",
        ],
        "sections": [
            "Introduction and motivation",
            "Background and scope",
            "Review methodology",
            "Core technical taxonomy",
            "Representative literature synthesis",
            "Open problems and future directions",
            "Conclusion",
        ],
        "search_families": [
            "related surveys",
            "core technical papers",
            "benchmarks and evaluation papers",
            "practice evidence where relevant",
        ],
    }


def normalize_budget(args: Any, source_dir: Path, materials: list[Material]) -> dict[str, Any]:
    budget: dict[str, Any] = {}
    sources: dict[str, str] = {}

    title = getattr(args, "title", None)
    if title:
        budget["title"] = str(title)
        sources["title"] = "user"
    else:
        budget["title"] = synthesize_title(source_dir, materials)
        sources["title"] = "synthesized"

    mapping = {
        "target_pages": "pages",
        "min_references": "min_refs",
        "max_references": "max_refs",
        "max_figures": "max_figures",
        "max_tables": "max_tables",
        "review_type": "review_type",
    }
    for key, attr in mapping.items():
        value = getattr(args, attr, None)
        if value is None:
            budget[key] = DEFAULT_BUDGET[key]
            sources[key] = "default"
        else:
            budget[key] = value
            sources[key] = "user"

    budget["parameter_sources"] = sources
    return budget


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_screening_database(path: Path) -> str:
    headers = [
        "id",
        "title",
        "year",
        "authors",
        "venue_or_source",
        "source_url",
        "record_type",
        "search_query",
        "screening_decision",
        "final_decision",
        "exclusion_code",
        "exclusion_reason",
        "section_assignment",
        "evidence_role",
        "evidence_reading_depth",
        "full_text_status",
        "understanding_artifact",
        "user_seed_priority",
        "evidence_risk",
        "citation_key",
        "source_section",
        "source_alignment_status",
        "user_understanding_signal",
        "core_reference",
        "reading_requirement",
        "understanding_basis",
        "core_pdf_path",
        "notes",
    ]
    try:
        from openpyxl import Workbook  # type: ignore

        wb = Workbook()
        ws = wb.active
        ws.title = "Records"
        ws.append(headers)
        guide = wb.create_sheet("Coding_Guide")
        guide.append(["field", "description"])
        guide.append(["final_decision", "include, exclude, reserve, maybe"])
        guide.append(["full_text_status", "downloaded, online_only, metadata_only, unavailable"])
        guide.append(["understanding_artifact", "path to notes for every included or user-seed record"])
        guide.append(["user_seed_priority", "required_seed, optional_seed, expanded"])
        guide.append(["evidence_risk", "strong, recommended, weak, disputed, practice-only"])
        guide.append(["source_alignment_status", "how PPT/transcript/reference-list materials align to this record"])
        guide.append(["core_reference", "yes/no; core records need targeted full-text or agent deep reading"])
        guide.append(["understanding_basis", "abstract/full-text/metadata plus user-material understanding basis"])
        wb.save(path)
        return str(path)
    except Exception:
        csv_path = path.with_suffix(".csv")
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
        return str(csv_path)
