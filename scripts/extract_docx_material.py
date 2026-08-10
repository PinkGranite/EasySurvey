#!/usr/bin/env python3
"""Extract rich single-file Word materials for EasySurvey workspaces."""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from easysurvey_common import (
    Material,
    W_NS,
    extract_docx_text,
    rel_posix,
    sha256_file,
    utc_now,
    write_json,
)


A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def safe_stem(path: Path) -> str:
    value = re.sub(r"[^A-Za-z0-9_.-]+", "_", path.stem).strip("._")
    return value or "document"


def w_tag(name: str) -> str:
    return f"{{{W_NS}}}{name}"


def paragraph_text(element: ET.Element) -> str:
    parts: list[str] = []
    for node in element.iter():
        if node.tag == w_tag("t"):
            parts.append(node.text or "")
        elif node.tag == w_tag("tab"):
            parts.append("\t")
        elif node.tag in {w_tag("br"), w_tag("cr")}:
            parts.append("\n")
    return re.sub(r"[ \t]+", " ", "".join(parts)).strip()


def image_rids(element: ET.Element) -> list[str]:
    rids: list[str] = []
    for blip in element.findall(f".//{{{A_NS}}}blip"):
        rid = blip.attrib.get(f"{{{R_NS}}}embed") or blip.attrib.get(f"{{{R_NS}}}link")
        if rid:
            rids.append(rid)
    return rids


def read_relationships(zf: zipfile.ZipFile) -> dict[str, str]:
    try:
        rel_xml = zf.read("word/_rels/document.xml.rels")
    except KeyError:
        return {}
    root = ET.fromstring(rel_xml)
    rels: dict[str, str] = {}
    for rel in root.findall(f"{{{REL_NS}}}Relationship"):
        rid = rel.attrib.get("Id", "")
        target = rel.attrib.get("Target", "")
        if not rid or not target:
            continue
        if target.startswith("/"):
            member = target.lstrip("/")
        else:
            member = posixpath.normpath(posixpath.join("word", target))
        rels[rid] = member
    return rels


def read_docx_blocks(path: Path) -> list[dict[str, Any]]:
    try:
        with zipfile.ZipFile(path) as zf:
            document_xml = zf.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile):
        return []

    root = ET.fromstring(document_xml)
    body = root.find(f".//{w_tag('body')}")
    if body is None:
        return []

    blocks: list[dict[str, Any]] = []
    for child in body:
        if child.tag == w_tag("p"):
            blocks.append(
                {
                    "type": "paragraph",
                    "text": paragraph_text(child),
                    "image_rids": image_rids(child),
                }
            )
        elif child.tag == w_tag("tbl"):
            rows: list[list[str]] = []
            for row in child.findall(f"./{w_tag('tr')}"):
                cells = [paragraph_text(cell) for cell in row.findall(f"./{w_tag('tc')}")]
                if any(cells):
                    rows.append(cells)
            blocks.append({"type": "table", "rows": rows, "image_rids": image_rids(child)})
    return blocks


def neighbor_text(blocks: list[dict[str, Any]], index: int, direction: int) -> str:
    cursor = index + direction
    while 0 <= cursor < len(blocks):
        block = blocks[cursor]
        text = str(block.get("text") or "")
        if text:
            return text
        cursor += direction
    return ""


def infer_visual_role(context: str) -> str:
    lowered = context.lower()
    if "benchmark" in lowered or "评测" in context:
        return "benchmark_or_evaluation"
    if "vla" in lowered or "wam" in lowered or "机器人" in context or "physical" in lowered:
        return "physical_agent_framework"
    if "gui" in lowered or "web" in lowered or "voice" in lowered or "数字世界" in context:
        return "digital_agent_framework"
    if "foundation" in lowered or "基础模型" in context or "全模态" in context:
        return "foundation_model_framework"
    if "框架" in context or "framework" in lowered or "overall" in lowered or "总体" in context:
        return "survey_framework"
    return "source_visual_candidate"


def extract_reference_lines(lines: list[str]) -> list[str]:
    start = None
    for idx, line in enumerate(lines):
        normalized = line.strip().lower().strip(":：")
        if normalized in {"reference", "references", "参考文献"}:
            start = idx + 1
            break
    if start is None:
        return []
    refs: list[str] = []
    for line in lines[start:]:
        stripped = line.strip()
        if not stripped:
            continue
        refs.append(stripped)
    return refs


def markdown_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    header = padded[0]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * width) + " |"]
    for row in padded[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def reconstruction_strategy(record: dict[str, Any], stem: str) -> dict[str, Any]:
    """Create an explicit reconstruction gate for a Word image candidate."""
    candidate_id = record["candidate_id"]
    role = str(record.get("inferred_role", "source_visual_candidate"))
    if role == "benchmark_or_evaluation":
        strategy = "latex_table_or_matrix_redraw"
    elif role in {"survey_framework", "foundation_model_framework", "physical_agent_framework", "digital_agent_framework"}:
        strategy = "tikz_redraw_or_english_vector_reconstruction"
    else:
        strategy = "inspect_then_choose_table_tikz_or_exclude"
    return {
        "candidate_id": candidate_id,
        "source_image_path": record["image_path"],
        "inferred_role": role,
        "usability_status": "needs_agent_review",
        "recommended_strategy": strategy,
        "reconstruction_requirements": [
            "inspect source image quality and semantic completeness",
            "decide retain-core/exclude/appendix/direct-image/redraw-as-table/redraw-as-tikz/generated-image",
            "preserve meaningful source structures such as axes, timelines, control boundaries, and dual-mechanism layouts",
            "translate non-English labels into publication English",
            "store reconstructed assets under extracted_images/docx/<document>/reconstructed/",
            "render a standalone preview when practical before manuscript insertion",
            "record manuscript_source_paths for every retained asset",
            "verify rendered PDF pages for overlap, reversed arrows, clipping, line-through-text defects, and readability",
        ],
        "planned_output_dir": f"extracted_images/docx/{stem}/reconstructed",
        "manuscript_source_paths": [],
        "review_status": "pending",
    }


def reconstruction_plan_markdown(source_name: str, items: list[dict[str, Any]]) -> str:
    lines = [
        "# Word Visual Reconstruction Plan",
        "",
        f"Source document: `{source_name}`",
        "",
        "Every extracted Word image starts as `SOURCE_ONLY`. A figure or table may be used in the manuscript only after the agent records a usability decision, a reconstruction strategy, output paths, and a post-render visual review.",
        "",
        "| Candidate | Source image | Role | Usability | Recommended strategy | Review status |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in items:
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{item['candidate_id']}`",
                    f"`{item['source_image_path']}`",
                    item["inferred_role"],
                    item["usability_status"],
                    item["recommended_strategy"],
                    item["review_status"],
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Required Review Loop",
            "",
            "1. Confirm whether the source image is semantically useful for the survey argument.",
            "2. Decide whether source structure must be preserved, such as axes, timelines, control boundaries, or dual-mechanism layouts.",
            "3. Choose a reconstruction mode: LaTeX table, TikZ/vector redraw, generated image/edit, direct image with English replacement, appendix-only, or exclude.",
            "4. Store the reconstructed artifact, prompt when applicable, and any preview under the planned output directory.",
            "5. Add the retained artifact to `figure_table_manifest.md` and `visual_evidence_map.md`.",
            "6. Compile a standalone preview when practical, then compile the manuscript, render affected PDF pages, and update `artifact_review_log.md` with the verdict.",
        ]
    )
    return "\n".join(lines) + "\n"


def write_docx_artifacts(source_dir: Path, workspace: Path, item: Material, doc_index: int) -> dict[str, Any]:
    source_path = source_dir / item.path
    stem = safe_stem(source_path)
    artifact_dir = workspace / "artifacts" / "source_materials" / stem
    image_dir = workspace / "extracted_images" / "docx" / stem
    artifact_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)

    blocks = read_docx_blocks(source_path)
    text = extract_docx_text(source_path)
    lines = [line for line in text.splitlines() if line.strip()]

    image_records: list[dict[str, Any]] = []
    table_records: list[dict[str, Any]] = []
    rid_occurrence = 0
    with zipfile.ZipFile(source_path) as zf:
        rels = read_relationships(zf)
        for index, block in enumerate(blocks):
            block_records: list[dict[str, Any]] = []
            context = " ".join(
                part
                for part in [
                    neighbor_text(blocks, index, -1),
                    str(block.get("text") or ""),
                    neighbor_text(blocks, index, 1),
                ]
                if part
            )
            for rid in block.get("image_rids", []):
                member = rels.get(rid)
                if not member or member not in zf.namelist():
                    continue
                rid_occurrence += 1
                suffix = Path(member).suffix.lower() or ".png"
                candidate_id = f"docx{doc_index:02d}_i{rid_occurrence:03d}"
                out_name = f"{candidate_id}{suffix}"
                out_path = image_dir / out_name
                out_path.write_bytes(zf.read(member))
                record = {
                    "candidate_id": candidate_id,
                    "source_file": item.path,
                    "source_kind": "word_document",
                    "source_member": member,
                    "image_path": rel_posix(out_path, workspace),
                    "block_index": index,
                    "context_before": neighbor_text(blocks, index, -1),
                    "caption_or_inline_text": str(block.get("text") or ""),
                    "context_after": neighbor_text(blocks, index, 1),
                    "inferred_role": infer_visual_role(context),
                    "preferred_manuscript_format": "reconstruct_from_source_image",
                    "quality_gate": {
                        "status": "SOURCE_ONLY",
                        "note": "Extracted from DOCX for agent reconstruction or LaTeX-native redraw.",
                    },
                }
                image_records.append(record)
                block_records.append(record)
            block["image_candidates"] = block_records

    markdown_lines = [f"# Extracted Word Material: {source_path.name}", ""]
    table_index = 0
    for block in blocks:
        if block["type"] == "paragraph":
            text_value = str(block.get("text") or "").strip()
            if text_value:
                markdown_lines.extend([text_value, ""])
            for record in block.get("image_candidates", []):
                markdown_lines.extend(
                    [
                        f"![{record['candidate_id']}]({record['image_path']})",
                        f"- Candidate: `{record['candidate_id']}`",
                        f"- Inferred role: `{record['inferred_role']}`",
                        f"- Reconstruction status: `{record['quality_gate']['status']}`",
                        "",
                    ]
                )
        elif block["type"] == "table":
            rows = block.get("rows") or []
            if rows:
                table_index += 1
                table_id = f"docx{doc_index:02d}_t{table_index:03d}"
                table_text = markdown_table(rows)
                table_path = artifact_dir / f"{table_id}.md"
                table_path.write_text(table_text + "\n", encoding="utf-8")
                table_records.append(
                    {
                        "table_id": table_id,
                        "source_file": item.path,
                        "path": rel_posix(table_path, workspace),
                        "rows": len(rows),
                        "columns": max(len(row) for row in rows),
                    }
                )
                markdown_lines.extend([f"## Table {table_id}", "", table_text, ""])

    reference_lines = extract_reference_lines(lines)
    references_path = artifact_dir / "references.md"
    if reference_lines:
        references_path.write_text(
            "# Extracted Reference Section\n\n" + "\n".join(f"{line}" for line in reference_lines) + "\n",
            encoding="utf-8",
        )

    text_path = artifact_dir / "material.txt"
    markdown_path = artifact_dir / "material.md"
    image_manifest_path = artifact_dir / "image_manifest.json"
    table_manifest_path = artifact_dir / "table_manifest.json"
    reconstruction_manifest_path = artifact_dir / "visual_reconstruction_manifest.json"
    reconstruction_plan_path = artifact_dir / "visual_reconstruction_plan.md"
    reconstruction_items = [reconstruction_strategy(record, stem) for record in image_records]
    text_path.write_text(text + "\n", encoding="utf-8")
    markdown_path.write_text("\n".join(markdown_lines).rstrip() + "\n", encoding="utf-8")
    write_json(image_manifest_path, {"source_file": item.path, "images": image_records})
    write_json(table_manifest_path, {"source_file": item.path, "tables": table_records})
    write_json(
        reconstruction_manifest_path,
        {
            "source_file": item.path,
            "document_stem": stem,
            "status": "pending_agent_reconstruction",
            "candidates": reconstruction_items,
        },
    )
    reconstruction_plan_path.write_text(
        reconstruction_plan_markdown(item.path, reconstruction_items),
        encoding="utf-8",
    )

    return {
        "source_path": item.path,
        "sha256": sha256_file(source_path),
        "markdown_path": rel_posix(markdown_path, workspace),
        "text_path": rel_posix(text_path, workspace),
        "references_path": rel_posix(references_path, workspace) if reference_lines else "",
        "image_manifest_path": rel_posix(image_manifest_path, workspace),
        "table_manifest_path": rel_posix(table_manifest_path, workspace),
        "visual_reconstruction_manifest_path": rel_posix(reconstruction_manifest_path, workspace),
        "visual_reconstruction_plan_path": rel_posix(reconstruction_plan_path, workspace),
        "image_count": len(image_records),
        "table_count": len(table_records),
        "reference_count": len(reference_lines),
        "images": image_records,
        "tables": table_records,
        "visual_reconstruction_candidates": reconstruction_items,
    }


def extract_docx_sources(source_dir: Path, workspace: Path, materials: list[Material]) -> dict[str, Any]:
    word_items = [item for item in materials if item.kind == "word_document"]
    docs = [write_docx_artifacts(source_dir, workspace, item, idx) for idx, item in enumerate(word_items, start=1)]
    derived = {
        "created_at": utc_now(),
        "word_documents": docs,
        "visual_manifest": "extracted_images/docx_visual_manifest.json" if docs else "",
    }
    if docs:
        all_images = [image for doc in docs for image in doc.get("images", [])]
        visual_manifest = {
            "extractor_type": "docx_material",
            "created_at": derived["created_at"],
            "goal": "Expose embedded Word-document visuals as source candidates for reconstruction.",
            "candidate_count": len(all_images),
            "candidates": all_images,
        }
        write_json(workspace / "extracted_images" / "docx_visual_manifest.json", visual_manifest)
    return derived


def materials_from_manifest(path: Path) -> tuple[Path, Path, list[Material]]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    source_dir = Path(manifest["source_dir"]).expanduser().resolve()
    workspace = Path(manifest.get("workspace") or path.parent).expanduser().resolve()
    materials = [
        Material(
            path=item["path"],
            kind=item["kind"],
            role=item["role"],
            size_bytes=int(item.get("size_bytes", 0)),
            sha256=str(item.get("sha256", "")),
        )
        for item in manifest.get("materials", [])
    ]
    return source_dir, workspace, materials


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="materials directory, EasySurvey workspace, or manifest.json")
    parser.add_argument("--workspace", help="workspace output when PATH is a materials directory")
    args = parser.parse_args()

    input_path = Path(args.path).expanduser().resolve()
    if input_path.name == "manifest.json":
        source_dir, workspace, materials = materials_from_manifest(input_path)
    elif (input_path / "manifest.json").exists():
        source_dir, workspace, materials = materials_from_manifest(input_path / "manifest.json")
    elif (input_path / ".easysurvey" / "manifest.json").exists():
        source_dir, workspace, materials = materials_from_manifest(input_path / ".easysurvey" / "manifest.json")
    else:
        from easysurvey_common import scan_materials

        source_dir = input_path
        workspace = Path(args.workspace).expanduser().resolve() if args.workspace else source_dir / ".easysurvey"
        materials = scan_materials(source_dir)

    workspace.mkdir(parents=True, exist_ok=True)
    derived = extract_docx_sources(source_dir, workspace, materials)
    print(f"workspace: {workspace}")
    print(f"word_documents: {len(derived.get('word_documents', []))}")
    print(f"visual_manifest: {workspace / derived['visual_manifest'] if derived.get('visual_manifest') else ''}")


if __name__ == "__main__":
    main()
