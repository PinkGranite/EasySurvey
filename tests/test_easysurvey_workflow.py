from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from extract_slide_images import (  # noqa: E402
    Candidate,
    assess_candidate_quality,
    asset_strategy_for_role,
    detect_part_boundaries,
    latex_table_include_source,
    manuscript_source_paths,
    preferred_manuscript_format,
    reuse_policy_for_asset_strategy,
    select_candidate_pages,
    select_final_candidates,
    tikz_include_source,
)
from verify_workspace import body_page_count, extraction_manifest_exists, introduction_paragraph_count, verify  # noqa: E402


PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
    b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
)


def write_minimal_docx(path: Path, paragraphs: list[str], *, with_image: bool = False) -> None:
    paragraph_xml = []
    for paragraph in paragraphs:
        paragraph_xml.append(f"<w:p><w:r><w:t>{paragraph}</w:t></w:r></w:p>")
    if with_image:
        paragraph_xml.insert(
            2,
            """
<w:p>
  <w:r>
    <w:drawing>
      <a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
        <a:graphicData>
          <a:blip r:embed="rIdImage1" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>
        </a:graphicData>
      </a:graphic>
    </w:drawing>
  </w:r>
</w:p>
""",
        )
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <w:body>
    {''.join(paragraph_xml)}
    <w:sectPr/>
  </w:body>
</w:document>
"""
    rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdImage1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>
</Relationships>
"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", document_xml)
        zf.writestr("word/_rels/document.xml.rels", rels_xml)
        if with_image:
            zf.writestr("word/media/image1.png", PNG_1X1)


def screening_headers(path: Path) -> list[str]:
    xlsx = path / "artifacts" / "screening_database.xlsx"
    csv_path = path / "artifacts" / "screening_database.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8", newline="") as handle:
            return list(csv.reader(handle))[0]
    if xlsx.exists():
        from openpyxl import load_workbook  # type: ignore

        wb = load_workbook(xlsx, read_only=True, data_only=True)
        ws = wb["Records"]
        return [str(value or "") for value in next(ws.iter_rows(values_only=True))]
    raise AssertionError("screening database was not created")


def make_minimal_submission_workspace(
    workspace: Path,
    *,
    manuscript_body: str = "",
    taxonomy_body: str = "",
    corpus_table_body: str = "",
    target_pages: int = 8,
) -> None:
    artifacts = workspace / "artifacts"
    latex = workspace / "latex"
    notes = artifacts / "paper_notes"
    figures = latex / "figures"
    tables = latex / "tables"
    artifacts.mkdir(parents=True)
    latex.mkdir()
    notes.mkdir()
    figures.mkdir()
    tables.mkdir()
    (workspace / "manifest.json").write_text(
        json.dumps({"source_dir": str(workspace), "materials": [], "templates": []}),
        encoding="utf-8",
    )
    (workspace / "budget.json").write_text(
        json.dumps(
            {
                "title": "Professional Survey",
                "target_pages": target_pages,
                "min_references": 1,
                "max_references": 3,
                "parameter_sources": {"title": "user"},
            }
        ),
        encoding="utf-8",
    )
    for name in [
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
        "revision_log.md",
    ]:
        (artifacts / name).write_text("content\n", encoding="utf-8")
    (artifacts / "visual_evidence_map.md").write_text(
        """# Visual Evidence Map

| Artifact label | Material source | Evidence from materials | Design implication | Review status |
|---|---|---|---|---|
""",
        encoding="utf-8",
    )
    (artifacts / "structure_material_alignment.md").write_text(
        """# Structure-Material Alignment Map

| Survey section | PPT/material source | Alignment use in outline | Evidence artifacts | Review status |
|---|---|---|---|---|
| Introduction | provided slide deck and literatures.md | The supplied materials define the opening motivation and survey scope for the manuscript. | review_structure.md, literatures.md, source_alignment_matrix.csv | approved |
""",
        encoding="utf-8",
    )
    (artifacts / "artifact_review_log.md").write_text(
        """# Artifact Review Log

## Pass 1
Structure review_structure.md approved. structure_material_alignment.md approved. Evidence claim_evidence_matrix.md approved. Figures figure_table_manifest.md approved. Tables visual_evidence_map.md approved. prose_plan_paragraph_map.md approved. Revision actions applied.

## Pass 2
Structure review_structure.md accepted. structure_material_alignment.md accepted. Evidence claim_evidence_matrix.md accepted. Figures figure_table_manifest.md accepted. Tables visual_evidence_map.md accepted. prose_plan_paragraph_map.md accepted. Revision actions complete.
""",
        encoding="utf-8",
    )
    (artifacts / "review_iteration_log.md").write_text(
        """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions
""",
        encoding="utf-8",
    )
    (notes / "seed.md").write_text(
        """# Seed

## Understanding Note

This abstract summary is long enough to support the audit fixture and represents a research-agent paper.

## Supported Use

Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance.

## Claim Boundary

Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently.

## Use In Survey

This record is used as research agent evidence in the taxonomy section.
""",
        encoding="utf-8",
    )
    (artifacts / "citation_support_map.md").write_text(
        """# Citation Support Map

| Citation key | Evidence role | Manuscript use | Supported claim | Claim boundary | Metadata source |
|---|---|---|---|---|---|
| seed | research_agents | Taxonomy | Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance. | Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently. | crossref |
""",
        encoding="utf-8",
    )
    with (artifacts / "screening_database.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "id",
                "title",
                "final_decision",
                "evidence_reading_depth",
                "full_text_status",
                "understanding_artifact",
                "user_seed_priority",
                "metadata_source",
                "active_search_query",
                "metadata_url",
                "abstract_or_summary",
                "evidence_claim",
                "claim_boundary",
                "manuscript_use",
                "citation_key",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "id": "R1",
                "title": "Seed",
                "final_decision": "include",
                "evidence_reading_depth": "abstract_verified",
                "full_text_status": "abstract_verified",
                "understanding_artifact": "artifacts/paper_notes/seed.md",
                "user_seed_priority": "required_seed",
                "metadata_source": "crossref",
                "active_search_query": "Seed",
                "metadata_url": "https://example.org/seed",
                "abstract_or_summary": "This summary is intentionally long enough to satisfy the audit field length while the manuscript itself remains invalid.",
                "evidence_claim": "Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance.",
                "claim_boundary": "Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently.",
                "manuscript_use": "Taxonomy",
                "citation_key": "seed",
            }
        )
    (workspace / "submission_metadata.json").write_text(
        json.dumps({"article_type": "Review Article", "keywords": ["AI Scientist"]}),
        encoding="utf-8",
    )
    (latex / "main.aux").write_text(r"\newlabel{easysurvey:end-body}{{}{8}}" + "\n", encoding="utf-8")
    (latex / "main.pdf").write_bytes(b"%PDF-1.4\n")
    (latex / "references.bib").write_text("@article{seed,title={Seed},author={A},journal={J}}\n", encoding="utf-8")
    (figures / "taxonomy_flow.tex").write_text(taxonomy_body, encoding="utf-8")
    (tables / "corpus_profile.tex").write_text(corpus_table_body, encoding="utf-8")
    (latex / "main.tex").write_text(
        r"""\title{Professional Survey}
\author{A. Author, B. Author}
\begin{abstract}
This professional survey studies autonomous research systems.
\end{abstract}
\noindent\textbf{Keywords:} AI Scientist
\section{Introduction}
\section{Method}
\section{Taxonomy}
\section{Mechanisms}
\section{Evaluation}
\section{Conclusion}
"""
        + manuscript_body
        + "\n"
        + r"\cite{seed}"
        + "\n",
        encoding="utf-8",
    )


class EasySurveyWorkflowTests(unittest.TestCase):
    def test_body_page_count_reads_labels_from_included_section_aux_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            sections = workspace / "latex" / "sections"
            sections.mkdir(parents=True)
            (workspace / "latex" / "main.aux").write_text("\\relax\n", encoding="utf-8")
            (sections / "conclusion.aux").write_text(
                r"\newlabel{easysurvey:end-body}{{9}{24}{Conclusion}{section.9}{}}" + "\n",
                encoding="utf-8",
            )

            self.assertEqual(body_page_count(workspace), 24)

    def test_slide_extraction_heuristic_selects_part_boundaries(self) -> None:
        page_texts = [f"ordinary slide {idx}" for idx in range(1, 31)]
        page_texts[0] = "Title slide"
        page_texts[6] = "Part 1: AI Scientists core technologies"
        page_texts[9] = "AI Scientist workflow and process overview"
        page_texts[20] = "Part 1 summary and roadmap"
        page_texts[24] = "Part 2: Breakthrough cases"

        boundaries = detect_part_boundaries(page_texts)
        self.assertEqual([item["page"] for item in boundaries], [7, 25])

        page_reasons, _ = select_candidate_pages(
            page_texts,
            opening_pages=2,
            part_window=2,
            subpart_window=1,
        )

        self.assertIn("deck_opening", page_reasons[1])
        self.assertIn("part_start_window", page_reasons[7])
        self.assertIn("part_start_window", page_reasons[25])
        self.assertIn("previous_part_end_window", page_reasons[24])
        self.assertIn("subpart_title_window", page_reasons[10])
        self.assertNotIn(15, page_reasons)

    def test_slide_extraction_final_selection_is_capped_and_diverse(self) -> None:
        candidates = []
        roles = [
            "supporting_candidate",
            "background_timeline",
            "autonomy_taxonomy",
            "core_workflow",
            "ideation_pipeline",
            "breakthrough_synthesis",
            "human_ai_evolution",
            "section_summary",
        ]
        for idx, role in enumerate(roles, start=1):
            candidates.append(
                Candidate(
                    candidate_id=f"c{idx}",
                    source_file="slides.pdf",
                    page=idx,
                    source_crop_path="",
                    recreated_path="",
                    prompt_path="",
                    additional_asset_paths=(),
                    tikz_source_paths=(),
                    table_source_paths=(),
                    asset_strategy="english_redraw",
                    classification="author_composed",
                    reuse_policy="redraw_in_english",
                    importance_score=100 - idx,
                    target_section="Survey",
                    selection_role=role,
                    selection_rationale=f"role {role}",
                    reasons=("test",),
                    title=role,
                    text_excerpt=role,
                )
            )

        selected = select_final_candidates(candidates, max_final_images=6)
        self.assertLessEqual(len(selected), 6)
        self.assertEqual(
            [candidate.selection_role for candidate in selected],
            [
                "background_timeline",
                "autonomy_taxonomy",
                "core_workflow",
                "ideation_pipeline",
                "breakthrough_synthesis",
                "human_ai_evolution",
            ],
        )
        self.assertEqual(asset_strategy_for_role("background_timeline"), "direct_original_crop")
        self.assertEqual(asset_strategy_for_role("autonomy_taxonomy"), "latex_table")
        self.assertEqual(asset_strategy_for_role("core_workflow"), "tikz_redraw")
        self.assertEqual(asset_strategy_for_role("ideation_pipeline"), "tikz_redraw")
        self.assertEqual(asset_strategy_for_role("breakthrough_synthesis"), "split_tikz")
        self.assertEqual(asset_strategy_for_role("human_ai_evolution"), "split_tikz_table")
        self.assertEqual(
            reuse_policy_for_asset_strategy("redraw_in_english", "direct_original_crop"),
            "preserve_complete_author_crop",
        )
        self.assertEqual(
            reuse_policy_for_asset_strategy("redraw_in_english", "latex_table"),
            "latex_table",
        )
        self.assertEqual(
            reuse_policy_for_asset_strategy("redraw_in_english", "split_tikz_table"),
            "split_tikz_and_latex_table",
        )

    def test_image_quality_gate_rejects_full_slide_redraws(self) -> None:
        from PIL import Image, ImageDraw  # type: ignore

        candidate = Candidate(
            candidate_id="deck01_p008",
            source_file="slides.pdf",
            page=8,
            source_crop_path="source.png",
            recreated_path="asset.png",
            prompt_path="prompt.md",
            additional_asset_paths=(),
            tikz_source_paths=("asset.tex",),
            table_source_paths=(),
            asset_strategy="tikz_redraw",
            classification="author_composed",
            reuse_policy="tikz_redraw",
            importance_score=96,
            target_section="Core technologies",
            selection_role="core_workflow",
            selection_rationale="test",
            reasons=("test",),
            title="workflow",
            text_excerpt="workflow",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.png"
            asset = root / "asset.png"
            compact = Image.new("RGB", (600, 320), "#ffffff")
            draw = ImageDraw.Draw(compact)
            draw.rectangle((20, 20, 580, 300), fill="#dff1ff", outline="#1f4f8f", width=3)
            compact.save(source)
            compact.save(asset)

            self.assertEqual(assess_candidate_quality(candidate, source, asset)["status"], "PASS")

            full_slide = Image.new("RGB", (1600, 900), "#ffffff")
            draw = ImageDraw.Draw(full_slide)
            draw.rectangle((120, 180, 1480, 760), fill="#dff1ff", outline="#1f4f8f", width=3)
            full_slide.save(asset)

            result = assess_candidate_quality(candidate, source, asset)
            self.assertEqual(result["status"], "FAIL")
            failed_checks = {check["name"] for check in result["checks"] if not check["passed"]}
            self.assertIn("figure_only_canvas", failed_checks)

    def test_image_quality_gate_requires_split_tikz_assets(self) -> None:
        from PIL import Image, ImageDraw  # type: ignore

        candidate = Candidate(
            candidate_id="deck01_p153",
            source_file="slides.pdf",
            page=153,
            source_crop_path="source.png",
            recreated_path="depth.png",
            prompt_path="prompt.md",
            additional_asset_paths=(),
            tikz_source_paths=(),
            table_source_paths=(),
            asset_strategy="split_tikz",
            classification="author_composed",
            reuse_policy="split_tikz_redraw",
            importance_score=94,
            target_section="Breakthrough cases",
            selection_role="breakthrough_synthesis",
            selection_rationale="test",
            reasons=("test",),
            title="breakthrough",
            text_excerpt="breakthrough",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.png"
            depth = root / "depth.png"
            breadth = root / "breadth.png"
            image = Image.new("RGB", (650, 360), "#ffffff")
            draw = ImageDraw.Draw(image)
            draw.rectangle((20, 20, 630, 340), fill="#ffffff", outline="#1f4f8f", width=3)
            image.save(source)
            image.save(depth)
            image.save(breadth)

            missing_split = assess_candidate_quality(candidate, source, depth)
            self.assertEqual(missing_split["status"], "FAIL")
            failed_checks = {check["name"] for check in missing_split["checks"] if not check["passed"]}
            self.assertIn("split_assets_present", failed_checks)
            self.assertIn("tikz_sources_present", failed_checks)

            complete_candidate = Candidate(
                **{
                    **candidate.__dict__,
                    "additional_asset_paths": ("breadth.png",),
                    "tikz_source_paths": ("depth.tex", "breadth.tex"),
                    "table_source_paths": (),
                }
            )
            self.assertEqual(assess_candidate_quality(complete_candidate, source, [depth, breadth])["status"], "PASS")

    def test_image_quality_gate_requires_latex_table_source(self) -> None:
        from PIL import Image, ImageDraw  # type: ignore

        candidate = Candidate(
            candidate_id="deck01_p003",
            source_file="slides.pdf",
            page=3,
            source_crop_path="source.png",
            recreated_path="table.png",
            prompt_path="prompt.md",
            additional_asset_paths=(),
            tikz_source_paths=(),
            table_source_paths=(),
            asset_strategy="latex_table",
            classification="author_composed",
            reuse_policy="latex_table",
            importance_score=98,
            target_section="Motivation",
            selection_role="autonomy_taxonomy",
            selection_rationale="test",
            reasons=("test",),
            title="taxonomy",
            text_excerpt="taxonomy",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.png"
            table = root / "table.png"
            image = Image.new("RGB", (800, 420), "#ffffff")
            draw = ImageDraw.Draw(image)
            draw.rectangle((20, 20, 780, 400), fill="#eef6ff", outline="#1f4f8f", width=3)
            image.save(source)
            image.save(table)

            missing_source = assess_candidate_quality(candidate, source, table)
            self.assertEqual(missing_source["status"], "FAIL")
            failed_checks = {check["name"] for check in missing_source["checks"] if not check["passed"]}
            self.assertIn("table_sources_present", failed_checks)

            complete_candidate = Candidate(**{**candidate.__dict__, "table_source_paths": ("taxonomy.tex",)})
            self.assertEqual(assess_candidate_quality(complete_candidate, source, table)["status"], "PASS")

    def test_extracted_code_sources_are_includeable_fragments(self) -> None:
        tikz_source = tikz_include_source(r"\begin{tikzpicture}\end{tikzpicture}")
        table_source = latex_table_include_source(r"\begin{tabular}{c}A\\\end{tabular}")
        for source in (tikz_source, table_source):
            self.assertNotIn(r"\documentclass", source)
            self.assertNotIn(r"\begin{document}", source)
            self.assertNotIn(r"\end{document}", source)

        tikz_candidate = Candidate(
            candidate_id="deck01_p008",
            source_file="slides.pdf",
            page=8,
            source_crop_path="source.png",
            recreated_path="asset.png",
            prompt_path="prompt.md",
            additional_asset_paths=(),
            tikz_source_paths=("tikz/deck01_p008_core_workflow.tex",),
            table_source_paths=(),
            asset_strategy="tikz_redraw",
            classification="author_composed",
            reuse_policy="tikz_redraw",
            importance_score=96,
            target_section="Core technologies",
            selection_role="core_workflow",
            selection_rationale="test",
            reasons=("test",),
            title="workflow",
            text_excerpt="workflow",
        )
        table_candidate = Candidate(
            **{
                **tikz_candidate.__dict__,
                "candidate_id": "deck01_p003",
                "tikz_source_paths": (),
                "table_source_paths": ("tables/deck01_p003_autonomy_taxonomy.tex",),
                "asset_strategy": "latex_table",
                "selection_role": "autonomy_taxonomy",
            }
        )
        self.assertEqual(preferred_manuscript_format(tikz_candidate), "tikz_source")
        self.assertEqual(manuscript_source_paths(tikz_candidate), ("tikz/deck01_p008_core_workflow.tex",))
        self.assertEqual(preferred_manuscript_format(table_candidate), "latex_table_source")
        self.assertEqual(manuscript_source_paths(table_candidate), ("tables/deck01_p003_autonomy_taxonomy.tex",))

    def test_verify_accepts_extraction_manifest_in_source_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            source = root / "materials"
            (workspace).mkdir()
            (source / ".easysurvey" / "extracted_images").mkdir(parents=True)
            (source / ".easysurvey" / "extracted_images" / "extraction_manifest.json").write_text(
                json.dumps({"candidates": []}),
                encoding="utf-8",
            )
            manifest = {"source_dir": str(source), "materials": [{"kind": "slide_deck"}]}

            self.assertTrue(extraction_manifest_exists(workspace, manifest))

    def test_init_workspace_preserves_seed_references_and_professional_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            materials = Path(tmp) / "materials"
            out = Path(tmp) / "workspace"
            materials.mkdir()
            (materials / "workshop-transcription.txt").write_text(
                "The workshop discusses AI Scientist systems and autonomous research.",
                encoding="utf-8",
            )
            (materials / "literatures.md").write_text(
                '# References\n\n1. Jumper et al. "Highly accurate protein structure prediction with AlphaFold." Nature, 2021.\n',
                encoding="utf-8",
            )

            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "init_workspace.py"), str(materials), "--out", str(out)],
                check=True,
                cwd=ROOT,
            )

            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            reference_items = [item for item in manifest["materials"] if item["kind"] == "reference_list"]
            self.assertEqual(len(reference_items), 1)
            self.assertEqual(reference_items[0]["role"], "user_seed_literature")

            structure = (out / "artifacts" / "review_structure.md").read_text(encoding="utf-8")
            self.assertIn("## 0. Core Logic", structure)
            self.assertIn("## 2. Seed Reference Policy", structure)
            self.assertIn("### 1.", structure)
            self.assertIn("Required subsections", structure)
            self.assertTrue((out / "artifacts" / "structure_material_alignment.md").exists())
            self.assertTrue((out / "artifacts" / "visual_evidence_map.md").exists())
            self.assertTrue((out / "artifacts" / "artifact_review_log.md").exists())

            seeds = (out / "artifacts" / "user_reference_seeds.md").read_text(encoding="utf-8")
            self.assertIn("AlphaFold", seeds)

            headers = screening_headers(out)
            self.assertIn("full_text_status", headers)
            self.assertIn("understanding_artifact", headers)
            self.assertIn("user_seed_priority", headers)

    def test_init_workspace_extracts_single_file_word_materials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            materials = Path(tmp) / "materials"
            out = Path(tmp) / "workspace"
            materials.mkdir()
            write_minimal_docx(
                materials / "material.docx",
                [
                    "Agentic Multimodal Intelligence多模态行动智能",
                    "整体框架",
                    "图：通用多模态 Agent 系统总体框架",
                    "Reference：",
                    "Doe J. Agentic MLLM Systems. 2026. https://example.com/agentic-mllm",
                ],
                with_image=True,
            )

            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "init_workspace.py"), str(materials), "--out", str(out)],
                check=True,
                cwd=ROOT,
            )

            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            word_items = [item for item in manifest["materials"] if item["kind"] == "word_document"]
            self.assertEqual(len(word_items), 1)
            self.assertEqual(word_items[0]["role"], "single_file_source")

            docs = manifest["derived_artifacts"]["word_documents"]
            self.assertEqual(len(docs), 1)
            self.assertEqual(docs[0]["reference_count"], 1)
            self.assertEqual(docs[0]["image_count"], 1)
            self.assertTrue((out / docs[0]["markdown_path"]).exists())
            self.assertTrue((out / docs[0]["references_path"]).exists())
            self.assertTrue((out / docs[0]["visual_reconstruction_plan_path"]).exists())
            self.assertTrue((out / docs[0]["visual_reconstruction_manifest_path"]).exists())
            self.assertTrue((out / "extracted_images" / "docx_visual_manifest.json").exists())

            budget = json.loads((out / "budget.json").read_text(encoding="utf-8"))
            self.assertEqual(budget["title"], "Agentic Multimodal Intelligence: A Literature Survey")

            seeds = (out / "artifacts" / "user_reference_seeds.md").read_text(encoding="utf-8")
            self.assertIn("Agentic MLLM Systems", seeds)

            structure = (out / "artifacts" / "review_structure.md").read_text(encoding="utf-8")
            self.assertIn("Rich single-file Word source detected", structure)
            self.assertIn("Reconstruction plan", structure)
            self.assertIn("extracted_images/docx_visual_manifest.json", structure)

            reconstruction = json.loads(
                (out / docs[0]["visual_reconstruction_manifest_path"]).read_text(encoding="utf-8")
            )
            self.assertEqual(len(reconstruction["candidates"]), 1)
            self.assertEqual(reconstruction["candidates"][0]["usability_status"], "needs_agent_review")

    def test_strict_audit_rejects_workflow_language_in_manuscript(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            artifacts = workspace / "artifacts"
            latex = workspace / "latex"
            notes = artifacts / "paper_notes"
            artifacts.mkdir(parents=True)
            latex.mkdir()
            notes.mkdir()

            (workspace / "manifest.json").write_text(
                json.dumps(
                    {
                        "source_dir": tmp,
                        "materials": [
                            {"path": "slides.pdf", "kind": "slide_deck", "role": "structure_context"},
                            {"path": "transcript.txt", "kind": "transcript", "role": "workshop_discussion"},
                            {
                                "path": "literatures.md",
                                "kind": "reference_list",
                                "role": "user_seed_literature",
                            },
                        ],
                        "templates": [],
                    }
                ),
                encoding="utf-8",
            )
            (workspace / "budget.json").write_text(
                json.dumps(
                    {
                        "title": "Professional Survey",
                        "target_pages": 12,
                        "min_references": 1,
                        "max_references": 3,
                        "parameter_sources": {"title": "user"},
                    }
                ),
                encoding="utf-8",
            )
            for name in [
                "review_structure.md",
                "prisma_protocol.md",
                "literature_search_plan.md",
                "reference_understanding_plan.md",
                "claim_evidence_matrix.md",
                "prose_plan_paragraph_map.md",
                "structure_material_alignment.md",
                "figure_table_manifest.md",
                "revision_log.md",
            ]:
                (artifacts / name).write_text("content\n", encoding="utf-8")
            (artifacts / "structure_material_alignment.md").write_text(
                """# Structure-Material Alignment Map

| Survey section | PPT/material source | Alignment use in outline | Evidence artifacts | Review status |
|---|---|---|---|---|
| Taxonomy | provided slide deck and source_alignment_matrix.csv | The supplied materials place the seed record in the core AI Scientist technique storyline, so the manuscript uses it in the taxonomy and evidence-boundary discussion. | review_structure.md, source_alignment_matrix.csv, source_alignment_matrix.md | approved |
""",
                encoding="utf-8",
            )
            (artifacts / "review_iteration_log.md").write_text(
                """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions
""",
                encoding="utf-8",
            )
            (notes / "seed.md").write_text(
                """# Seed

## Understanding Note

This abstract summary is long enough to satisfy the submission audit field length and represents a research-agent paper.

## Supported Use

Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance.

## Claim Boundary

Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently.

## Use In Survey

This record is used as research agent evidence in the taxonomy section.

## Source Alignment

- Source section: Part 1 / AI Scientist core techniques
- Alignment status: ppt_title_or_topic_match
- Slide/PPT evidence: The slides place this record in the AI Scientist core technique storyline.
- Transcript evidence: The transcript discusses end-to-end AI Scientist systems and traceability.

## User Understanding From Materials

User materials place this record in `Part 1 / AI Scientist core techniques` and use it as research agent evidence. Treat that placement as author/workshop understanding for storyline, taxonomy, and emphasis; external research claims still need abstract, metadata, or full-text support.

## Core Reading Requirement

- Core reference: yes
- Requirement: core_full_text_or_agent_deep_read
- Understanding basis: targeted_full_text_plus_user_material
- Full-text artifact: artifacts/core_pdfs/seed.pdf
""",
                encoding="utf-8",
            )
            (artifacts / "citation_support_map.md").write_text(
                """# Citation Support Map

| Citation key | Evidence role | Manuscript use | Supported claim | Claim boundary | Metadata source |
|---|---|---|---|---|---|
| seed | research_agents | Taxonomy | Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance. | Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently. | crossref |
""",
                encoding="utf-8",
            )
            with (artifacts / "screening_database.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "id",
                        "title",
                        "final_decision",
                        "full_text_status",
                        "understanding_artifact",
                        "user_seed_priority",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "id": "R1",
                        "title": "Seed",
                        "final_decision": "include",
                        "full_text_status": "downloaded",
                        "understanding_artifact": "artifacts/paper_notes/seed.md",
                        "user_seed_priority": "required_seed",
                    }
                )
            (latex / "references.bib").write_text("@article{seed,title={Seed}}\n", encoding="utf-8")
            (latex / "main.aux").write_text(r"\newlabel{easysurvey:end-body}{{}{12}}" + "\n", encoding="utf-8")
            (latex / "main.pdf").write_bytes(b"%PDF-1.4\n")
            (latex / "main.tex").write_text(
                r"""\begin{abstract}
This full-length EasySurvey test expands workshop materials into a survey.
\end{abstract}
\section{One}
\subsection{A}
\subsection{B}
\subsection{C}
\subsection{D}
\cite{seed}
""",
                encoding="utf-8",
            )

            errors, _ = verify(workspace, strict=True)
            self.assertTrue(any("workflow/test phrase" in error for error in errors), errors)

            submission_errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(any("screening database missing 'metadata_source'" in error for error in submission_errors))
            self.assertTrue(any("manuscript has only 1 sections" in error for error in submission_errors))

    def test_submission_audit_accepts_clean_front_matter_without_declarations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            make_minimal_submission_workspace(workspace)

            errors, _ = verify(workspace, submission_ready=True)
            self.assertFalse(
                any("article type front matter" in error or "declarations" in error for error in errors),
                errors,
            )

    def test_submission_audit_rejects_citation_inventory_prose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            make_minimal_submission_workspace(
                workspace,
                manuscript_body=(
                    "The screened corpus is used as follows. "
                    r"Domain Systems evidence is represented by \cite{seed}."
                ),
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(
                any("citation-inventory prose" in error for error in errors),
                errors,
            )

    def test_submission_audit_rejects_corpus_evidence_role_prose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            make_minimal_submission_workspace(
                workspace,
                manuscript_body=(
                    "Table 1 is a Corpus evidence map. "
                    "It summarizes the evidence roles used in this review. "
                    "Domain-system records support claims about substrate comparisons."
                ),
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(
                any("citation-inventory prose" in error for error in errors),
                errors,
            )

    def test_submission_audit_rejects_dense_citation_dump_paragraph(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            keys = [f"k{idx}" for idx in range(1, 18)]
            make_minimal_submission_workspace(
                workspace,
                manuscript_body=(
                    "Dense evidence-role prose should not be followed by a bibliography dump. "
                    r"\cite{k1,k2,k3,k4} \cite{k5,k6,k7,k8} \cite{k9,k10,k11,k12} "
                    r"\cite{k13,k14,k15,k16} \cite{k17}"
                ),
            )
            (workspace / "latex" / "references.bib").write_text(
                "@article{seed,title={Seed},author={A},journal={J}}\n"
                + "\n".join(f"@article{{{key},title={{Title {key}}},author={{A}},journal={{J}}}}" for key in keys)
                + "\n",
                encoding="utf-8",
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(
                any("citation-dump paragraph" in error for error in errors),
                errors,
            )

    def test_submission_audit_rejects_simplistic_visual_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            make_minimal_submission_workspace(
                workspace,
                taxonomy_body=(
                    r"Domain tools\\and predictors Research\\copilots "
                    r"Closed-loop\\research agents Scientific\\infrastructure"
                ),
                corpus_table_body=r"Cluster & Function in the survey & Evidence role \\",
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(
                any("taxonomy figure is a simplistic linear box chain" in error for error in errors),
                errors,
            )
            self.assertTrue(
                any("corpus table only lists cluster/function/evidence role" in error for error in errors),
                errors,
            )

    def test_submission_audit_requires_material_evidence_for_generated_visuals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            make_minimal_submission_workspace(workspace)
            artifacts = workspace / "artifacts"
            figures = workspace / "latex" / "figures"
            tables = workspace / "latex" / "tables"
            (artifacts / "figure_table_manifest.md").write_text(
                """# Figure/Table Manifest

| ID | Label | Type | Target Section | Purpose | Evidence source | Review status |
|---|---|---|---|---|---|---|
| F1 | `fig:framework` | figure | Introduction | Framework figure | source materials | approved |
| T1 | `tab:comparison` | table | Synthesis | Comparison table | source materials | approved |
""",
                encoding="utf-8",
            )
            (figures / "framework.tex").write_text(r"\begin{figure}\label{fig:framework}\end{figure}", encoding="utf-8")
            (tables / "comparison.tex").write_text(r"\begin{table}\label{tab:comparison}\end{table}", encoding="utf-8")
            (artifacts / "visual_evidence_map.md").write_text(
                """# Visual Evidence Map

| Artifact label | Material source | Evidence from materials | Design implication | Review status |
|---|---|---|---|---|
| `fig:framework` | source_alignment_matrix.csv from provided slides and transcript | Slides divide the topic into background, core technology, cases, and human relationship, while the transcript highlights that these blocks should shape the storyline. | Use a framework representation rather than a simple sequence because the source materials define both section groups and cross-cutting evidence boundaries. | approved |
""",
                encoding="utf-8",
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(
                any("visual_evidence_map.md missing row for 'tab:comparison'" in error for error in errors),
                errors,
            )

            (artifacts / "visual_evidence_map.md").write_text(
                """# Visual Evidence Map

| Artifact label | Material source | Evidence from materials | Design implication | Review status |
|---|---|---|---|---|
| `fig:framework` | source_alignment_matrix.csv from provided slides and transcript | Slides divide the topic into background, core technology, cases, and human relationship, while the transcript highlights that these blocks should shape the storyline. | Use a framework representation rather than a simple sequence because the source materials define both section groups and cross-cutting evidence boundaries. | approved |
| `tab:comparison` | literatures.md reference-list sections and source_alignment_matrix.csv | The literature list groups records by ideation, automated experimentation, harness engineering, breakthrough domains, and human-AI relationship sections. | Use comparison rows and columns that preserve those material-defined groups and expose evidence limits for each group. | approved |
""",
                encoding="utf-8",
            )
            errors, _ = verify(workspace, submission_ready=True)
            self.assertFalse(
                any("visual_evidence_map.md" in error for error in errors),
                errors,
            )

    def test_submission_audit_rejects_placeholder_references_and_repetition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            artifacts = workspace / "artifacts"
            latex = workspace / "latex"
            notes = artifacts / "paper_notes"
            artifacts.mkdir(parents=True)
            latex.mkdir()
            notes.mkdir()

            (workspace / "manifest.json").write_text(
                json.dumps({"source_dir": tmp, "materials": [], "templates": []}),
                encoding="utf-8",
            )
            (workspace / "budget.json").write_text(
                json.dumps(
                    {
                        "title": "Professional Survey",
                        "target_pages": 8,
                        "min_references": 1,
                        "max_references": 3,
                        "parameter_sources": {"title": "user"},
                    }
                ),
                encoding="utf-8",
            )
            for name in [
                "review_structure.md",
                "prisma_protocol.md",
                "literature_search_plan.md",
                "reference_understanding_plan.md",
                "claim_evidence_matrix.md",
                "prose_plan_paragraph_map.md",
                "structure_material_alignment.md",
                "figure_table_manifest.md",
                "revision_log.md",
            ]:
                (artifacts / name).write_text("content\n", encoding="utf-8")
            (artifacts / "structure_material_alignment.md").write_text(
                """# Structure-Material Alignment Map

| Survey section | PPT/material source | Alignment use in outline | Evidence artifacts | Review status |
|---|---|---|---|---|
| Introduction | provided slide deck and source_alignment_matrix.csv | The supplied materials place the seed record in the core AI Scientist storyline, so the manuscript uses it to frame taxonomy and evidence-boundary discussion. | review_structure.md, source_alignment_matrix.csv, source_alignment_matrix.md | approved |
""",
                encoding="utf-8",
            )
            (artifacts / "review_iteration_log.md").write_text(
                """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions
""",
                encoding="utf-8",
            )
            (notes / "seed.md").write_text(
                """# Seed

## Understanding Note

This abstract summary is long enough to satisfy the submission audit field length and represents a research-agent paper.

## Supported Use

Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance.

## Claim Boundary

Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently.

## Use In Survey

This record is used as research agent evidence in the taxonomy section.

## Source Alignment

- Source section: Part 1 / AI Scientist core techniques
- Alignment status: ppt_title_or_topic_match
- Slide/PPT evidence: The slides place this record in the AI Scientist core technique storyline.
- Transcript evidence: The transcript discusses end-to-end AI Scientist systems and traceability.

## User Understanding From Materials

User materials place this record in `Part 1 / AI Scientist core techniques` and use it as research agent evidence. Treat that placement as author/workshop understanding for storyline, taxonomy, and emphasis; external research claims still need abstract, metadata, or full-text support.

## Core Reading Requirement

- Core reference: yes
- Requirement: core_full_text_or_agent_deep_read
- Understanding basis: targeted_full_text_plus_user_material
- Full-text artifact: artifacts/core_pdfs/seed.pdf
""",
                encoding="utf-8",
            )
            (artifacts / "citation_support_map.md").write_text(
                """# Citation Support Map

| Citation key | Evidence role | Manuscript use | Supported claim | Claim boundary | Metadata source |
|---|---|---|---|---|---|
| seed | research_agents | Taxonomy | Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance. | Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently. | crossref |
""",
                encoding="utf-8",
            )
            with (artifacts / "screening_database.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "id",
                        "title",
                        "final_decision",
                        "evidence_reading_depth",
                        "full_text_status",
                        "understanding_artifact",
                        "user_seed_priority",
                        "metadata_source",
                        "active_search_query",
                        "metadata_url",
                        "abstract_or_summary",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "id": "R1",
                        "title": "Seed",
                        "final_decision": "include",
                        "evidence_reading_depth": "abstract_verified",
                        "full_text_status": "abstract_verified",
                        "understanding_artifact": "artifacts/paper_notes/seed.md",
                        "user_seed_priority": "required_seed",
                        "metadata_source": "crossref",
                        "active_search_query": "Seed",
                        "metadata_url": "https://example.org/seed",
                        "abstract_or_summary": "This summary is intentionally long enough to satisfy the audit field length while the manuscript itself remains invalid.",
                    }
                )
            (latex / "references.bib").write_text(
                "@article{seed,title={Seed},author={{Example Seed Corpus}},journal={Seed literature record}}\n",
                encoding="utf-8",
            )
            (latex / "main.aux").write_text(r"\newlabel{easysurvey:end-body}{{}{8}}" + "\n", encoding="utf-8")
            (latex / "main.pdf").write_bytes(b"%PDF-1.4\n")
            repeated = (
                "A professional survey paragraph should not be copied several times with only citations changed. "
                "This repeated paragraph is long enough to trigger the duplicate detector because it repeats the "
                "same analytic claim, the same causal explanation, and the same conclusion without adding new evidence."
            )
            (latex / "main.tex").write_text(
                "\\section{One}\n\\section{Two}\n\\section{Three}\n\\section{Four}\n\\section{Five}\n\n"
                + repeated
                + "\n\n"
                + repeated
                + "\n\\cite{seed}\n",
                encoding="utf-8",
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(any("placeholder" in error for error in errors), errors)
            self.assertTrue(any("repeated long paragraph" in error for error in errors), errors)

    def test_submission_audit_rejects_overlong_introduction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            make_minimal_submission_workspace(workspace)
            latex = workspace / "latex"
            intro_paragraphs = []
            for idx in range(8):
                intro_paragraphs.append(
                    "Introduction paragraph "
                    f"{idx} explains a distinct survey motivation, scope boundary, evidence standard, "
                    "and transition in enough detail to count as substantive prose for the audit check. "
                    "It should be consolidated with adjacent material rather than emitted as sparse padding."
                )
            intro = "\n\n".join(intro_paragraphs)
            tex = (
                r"""\title{Professional Survey}
\author{A. Author, B. Author}
\begin{abstract}
This professional survey studies autonomous research systems.
\end{abstract}
\noindent\textbf{Keywords:} AI Scientist
\section{Introduction}
"""
                + intro
                + r"""

\section{Method}
Method content.
\section{Taxonomy}
Taxonomy content.
\section{Mechanisms}
Mechanism content.
\section{Evaluation}
Evaluation content.
\section{Conclusion}
Conclusion content. \cite{seed}
"""
            )
            (latex / "main.tex").write_text(tex, encoding="utf-8")

            self.assertEqual(introduction_paragraph_count(tex), 8)
            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(any("Introduction has 8 substantive paragraphs" in error for error in errors), errors)

    def test_submission_audit_rejects_section_citation_role_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            artifacts = workspace / "artifacts"
            latex = workspace / "latex"
            notes = artifacts / "paper_notes"
            artifacts.mkdir(parents=True)
            latex.mkdir()
            notes.mkdir()

            (workspace / "manifest.json").write_text(
                json.dumps({"source_dir": tmp, "materials": [], "templates": []}),
                encoding="utf-8",
            )
            (workspace / "budget.json").write_text(
                json.dumps(
                    {
                        "title": "Professional Survey",
                        "target_pages": 1,
                        "min_references": 1,
                        "max_references": 3,
                        "parameter_sources": {"title": "user"},
                    }
                ),
                encoding="utf-8",
            )
            for name in [
                "review_structure.md",
                "prisma_protocol.md",
                "literature_search_plan.md",
                "reference_understanding_plan.md",
                "claim_evidence_matrix.md",
                "prose_plan_paragraph_map.md",
                "structure_material_alignment.md",
                "figure_table_manifest.md",
                "revision_log.md",
            ]:
                (artifacts / name).write_text("content\n", encoding="utf-8")
            (artifacts / "structure_material_alignment.md").write_text(
                """# Structure-Material Alignment Map

| Survey section | PPT/material source | Alignment use in outline | Evidence artifacts | Review status |
|---|---|---|---|---|
| Introduction | provided slide deck and source_alignment_matrix.csv | The supplied materials place the seed record in the core AI Scientist storyline, so the manuscript uses it to frame taxonomy and evidence-boundary discussion. | review_structure.md, source_alignment_matrix.csv, source_alignment_matrix.md | approved |
""",
                encoding="utf-8",
            )
            (artifacts / "review_iteration_log.md").write_text(
                """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions
""",
                encoding="utf-8",
            )
            (notes / "domain.md").write_text("understood\n", encoding="utf-8")
            with (artifacts / "screening_database.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "id",
                        "title",
                        "final_decision",
                        "evidence_role",
                        "evidence_reading_depth",
                        "full_text_status",
                        "understanding_artifact",
                        "user_seed_priority",
                        "metadata_source",
                        "active_search_query",
                        "metadata_url",
                        "abstract_or_summary",
                        "evidence_claim",
                        "claim_boundary",
                        "manuscript_use",
                        "citation_key",
                        "source_section",
                        "source_alignment_status",
                        "user_understanding_signal",
                        "core_reference",
                        "reading_requirement",
                        "understanding_basis",
                        "core_pdf_path",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "id": "R1",
                        "title": "Domain Paper",
                        "final_decision": "include",
                        "evidence_role": "domain_systems",
                        "evidence_reading_depth": "abstract_verified",
                        "full_text_status": "abstract_verified",
                        "understanding_artifact": "artifacts/paper_notes/domain.md",
                        "user_seed_priority": "required_seed",
                        "metadata_source": "crossref",
                        "active_search_query": "Domain Paper",
                        "metadata_url": "https://doi.org/10.0000/example",
                        "abstract_or_summary": "This abstract summary is long enough to satisfy the submission audit field length and represents a domain-system paper.",
                        "citation_key": "domain",
                    }
                )
            (latex / "references.bib").write_text(
                "@article{domain,title={Domain Paper},author={A. Author},journal={Journal},year={2024}}\n",
                encoding="utf-8",
            )
            (latex / "main.aux").write_text(r"\newlabel{easysurvey:end-body}{{}{1}}" + "\n", encoding="utf-8")
            (latex / "main.pdf").write_bytes(b"%PDF-1.4\n")
            (latex / "main.tex").write_text(
                "\\section{Introduction}\nContext.\n"
                "\\section{Human Oversight, Peer Review, and Scientific Infrastructure}\n"
                "This human-facing section cites the wrong kind of paper. \\cite{domain}\n",
                encoding="utf-8",
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(any("citation role mismatch" in error for error in errors), errors)

    def test_submission_audit_rejects_generic_citation_support(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            artifacts = workspace / "artifacts"
            latex = workspace / "latex"
            notes = artifacts / "paper_notes"
            artifacts.mkdir(parents=True)
            latex.mkdir()
            notes.mkdir()

            (workspace / "manifest.json").write_text(
                json.dumps({"source_dir": tmp, "materials": [], "templates": []}),
                encoding="utf-8",
            )
            (workspace / "budget.json").write_text(
                json.dumps(
                    {
                        "title": "Professional Survey",
                        "target_pages": 1,
                        "min_references": 10,
                        "max_references": 12,
                        "parameter_sources": {"title": "user"},
                    }
                ),
                encoding="utf-8",
            )
            (workspace / "submission_metadata.json").write_text(
                json.dumps(
                    {
                        "article_type": "Review Article",
                        "keywords": ["AI Scientist"],
                        "author": "Anonymous Authors",
                        "author_mode": "anonymous_review_draft",
                        "data_availability": "No new data were generated.",
                        "competing_interests": "To be supplied by the submitting author.",
                        "funding": "To be supplied by the submitting author.",
                        "author_contributions": "To be supplied by the submitting author.",
                        "acknowledgements": "To be supplied by the submitting author when applicable.",
                        "declarations_require_author_confirmation": ["competing_interests"],
                    }
                ),
                encoding="utf-8",
            )
            for name in [
                "review_structure.md",
                "prisma_protocol.md",
                "literature_search_plan.md",
                "reference_understanding_plan.md",
                "claim_evidence_matrix.md",
                "prose_plan_paragraph_map.md",
                "figure_table_manifest.md",
                "revision_log.md",
            ]:
                (artifacts / name).write_text("content\n", encoding="utf-8")
            (artifacts / "review_iteration_log.md").write_text(
                """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions
""",
                encoding="utf-8",
            )

            generic_claim = (
                "Evidence about agentic research-process orchestration, including literature use, "
                "hypothesis formation, executable work, reporting, and multi-step scientific assistance."
            )
            generic_boundary = (
                "Do not cite this record as proof of domain discovery quality unless the paper also "
                "validates the scientific result independently."
            )
            support_lines = [
                "# Citation Support Map",
                "",
                "| Citation key | Evidence role | Manuscript use | Supported claim | Claim boundary | Metadata source |",
                "|---|---|---|---|---|---|",
            ]
            refs = []
            cite_keys = []
            with (artifacts / "screening_database.csv").open("w", encoding="utf-8", newline="") as handle:
                fieldnames = [
                    "id",
                    "title",
                    "final_decision",
                    "evidence_role",
                    "evidence_reading_depth",
                    "full_text_status",
                    "understanding_artifact",
                    "user_seed_priority",
                    "metadata_source",
                    "active_search_query",
                    "metadata_url",
                    "abstract_or_summary",
                    "evidence_claim",
                    "claim_boundary",
                    "manuscript_use",
                    "citation_key",
                ]
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                for idx in range(10):
                    key = f"seed{idx}"
                    cite_keys.append(key)
                    title = f"Seed Paper {idx}"
                    (notes / f"{key}.md").write_text(
                        f"""# {title}

## Understanding Note

This abstract summary is long enough to satisfy the submission audit field length and represents a research-agent paper.

## Supported Use

{generic_claim}

## Claim Boundary

{generic_boundary}

## Use In Survey

This record is used as research agent evidence in the taxonomy section.
""",
                        encoding="utf-8",
                    )
                    support_lines.append(
                        f"| {key} | research_agents | Taxonomy | {generic_claim} | {generic_boundary} | crossref |"
                    )
                    refs.append(
                        f"@article{{{key},title={{{title}}},author={{A. Author}},journal={{Journal}},year={{2024}}}}"
                    )
                    writer.writerow(
                        {
                            "id": f"R{idx}",
                            "title": title,
                            "final_decision": "include",
                            "evidence_role": "research_agents",
                            "evidence_reading_depth": "abstract_verified",
                            "full_text_status": "abstract_verified",
                            "understanding_artifact": f"artifacts/paper_notes/{key}.md",
                            "user_seed_priority": "required_seed",
                            "metadata_source": "crossref",
                            "active_search_query": title,
                            "metadata_url": f"https://doi.org/10.0000/{idx}",
                            "abstract_or_summary": "This abstract summary is long enough to satisfy the submission audit field length and represents a research-agent paper.",
                            "evidence_claim": generic_claim,
                            "claim_boundary": generic_boundary,
                            "manuscript_use": "Taxonomy",
                            "citation_key": key,
                        }
                    )
            (artifacts / "citation_support_map.md").write_text("\n".join(support_lines) + "\n", encoding="utf-8")
            (latex / "references.bib").write_text("\n\n".join(refs) + "\n", encoding="utf-8")
            (latex / "main.aux").write_text(r"\newlabel{easysurvey:end-body}{{}{1}}" + "\n", encoding="utf-8")
            (latex / "main.pdf").write_bytes(b"%PDF-1.4\n")
            (latex / "main.tex").write_text(
                r"""\title{Professional Survey}
\author{Anonymous Authors}
\noindent\textbf{Article type:} Review Article
\begin{abstract}Short abstract.\end{abstract}
\noindent\textbf{Keywords:} AI Scientist
\section{Introduction}
Context.
\section{Review Method and Evidence Base}
Method content with citations. \cite{"""
                + ",".join(cite_keys)
                + r"""}
\section{Taxonomy: From Tools to Research-Process Agents}
Taxonomy content.
\section{Mechanisms: Ideation, Execution, Memory}
Mechanism content.
\section{Evaluation and Evidence Hygiene}
Evaluation content.
\section*{Declarations}
\textbf{Data availability.} No new data were generated.
\textbf{Competing interests.} To be supplied by the submitting author.
\textbf{Funding.} To be supplied by the submitting author.
\textbf{Author contributions.} To be supplied by the submitting author.
\textbf{Acknowledgements.} To be supplied by the submitting author when applicable.
""",
                encoding="utf-8",
            )

            errors, _ = verify(workspace, submission_ready=True)
            self.assertTrue(any("citation support is too generic" in error for error in errors), errors)
            self.assertTrue(any("citation boundaries are too generic" in error for error in errors), errors)

    def test_final_submit_ready_rejects_anonymous_declaration_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            artifacts = workspace / "artifacts"
            latex = workspace / "latex"
            notes = artifacts / "paper_notes"
            artifacts.mkdir(parents=True)
            latex.mkdir()
            notes.mkdir()

            (workspace / "manifest.json").write_text(
                json.dumps({"source_dir": tmp, "materials": [], "templates": []}),
                encoding="utf-8",
            )
            (workspace / "budget.json").write_text(
                json.dumps(
                    {
                        "title": "Professional Survey",
                        "target_pages": 1,
                        "min_references": 1,
                        "max_references": 3,
                        "parameter_sources": {"title": "user"},
                    }
                ),
                encoding="utf-8",
            )
            (workspace / "submission_metadata.json").write_text(
                json.dumps(
                    {
                        "article_type": "Review Article",
                        "keywords": ["AI Scientist"],
                        "author": "Anonymous Authors",
                        "author_mode": "anonymous_review_draft",
                        "data_availability": "No new data were generated.",
                        "competing_interests": "To be supplied by the submitting author.",
                        "funding": "To be supplied by the submitting author.",
                        "author_contributions": "To be supplied by the submitting author.",
                        "acknowledgements": "To be supplied by the submitting author when applicable.",
                        "declarations_require_author_confirmation": [
                            "competing_interests",
                            "funding",
                            "author_contributions",
                            "acknowledgements",
                        ],
                    }
                ),
                encoding="utf-8",
            )
            for name in [
                "review_structure.md",
                "prisma_protocol.md",
                "literature_search_plan.md",
                "reference_understanding_plan.md",
                "claim_evidence_matrix.md",
                "prose_plan_paragraph_map.md",
                "figure_table_manifest.md",
                "revision_log.md",
            ]:
                (artifacts / name).write_text("content\n", encoding="utf-8")
            (artifacts / "review_iteration_log.md").write_text(
                """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions
""",
                encoding="utf-8",
            )
            (notes / "seed.md").write_text(
                """# Seed

## Understanding Note

This abstract summary is long enough to satisfy the submission audit field length and represents a research-agent paper.

## Supported Use

Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance.

## Claim Boundary

Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently.

## Use In Survey

This record is used as research agent evidence in the taxonomy section.

## Source Alignment

- Source section: Part 1 / AI Scientist core techniques
- Alignment status: ppt_title_or_topic_match
- Slide/PPT evidence: The slides place this record in the AI Scientist core technique storyline.
- Transcript evidence: The transcript discusses end-to-end AI Scientist systems and traceability.

## User Understanding From Materials

User materials place this record in `Part 1 / AI Scientist core techniques` and use it as research agent evidence. Treat that placement as author/workshop understanding for storyline, taxonomy, and emphasis; external research claims still need abstract, metadata, or full-text support.

## Core Reading Requirement

- Core reference: yes
- Requirement: core_full_text_or_agent_deep_read
- Understanding basis: targeted_full_text_plus_user_material
- Full-text artifact: artifacts/core_pdfs/seed.pdf
""",
                encoding="utf-8",
            )
            (artifacts / "citation_support_map.md").write_text(
                """# Citation Support Map

| Citation key | Evidence role | Manuscript use | Supported claim | Claim boundary | Metadata source |
|---|---|---|---|---|---|
| seed | research_agents | Taxonomy | Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance. | Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently. | crossref |
""",
                encoding="utf-8",
            )
            with (artifacts / "screening_database.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "id",
                        "title",
                        "final_decision",
                        "evidence_role",
                        "evidence_reading_depth",
                        "full_text_status",
                        "understanding_artifact",
                        "user_seed_priority",
                        "metadata_source",
                        "active_search_query",
                        "metadata_url",
                        "abstract_or_summary",
                        "evidence_claim",
                        "claim_boundary",
                        "manuscript_use",
                        "citation_key",
                        "source_section",
                        "source_alignment_status",
                        "user_understanding_signal",
                        "core_reference",
                        "reading_requirement",
                        "understanding_basis",
                        "core_pdf_path",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "id": "R1",
                        "title": "Seed",
                        "final_decision": "include",
                        "evidence_role": "research_agents",
                        "evidence_reading_depth": "abstract_verified",
                        "full_text_status": "abstract_verified",
                        "understanding_artifact": "artifacts/paper_notes/seed.md",
                        "user_seed_priority": "required_seed",
                        "metadata_source": "crossref",
                        "active_search_query": "Seed",
                        "metadata_url": "https://doi.org/10.0000/example",
                        "abstract_or_summary": "This abstract summary is long enough to satisfy the submission audit field length and represents a research-agent paper.",
                        "evidence_claim": "Evidence about agentic research-process orchestration, including literature use, hypothesis formation, executable work, reporting, and multi-step scientific assistance.",
                        "claim_boundary": "Do not cite this record as proof of domain discovery quality unless the paper also validates the scientific result independently.",
                        "manuscript_use": "Taxonomy",
                        "citation_key": "seed",
                        "source_section": "Part 1 / AI Scientist core techniques",
                        "source_alignment_status": "ppt_title_or_topic_match",
                        "user_understanding_signal": "User materials place this record in the AI Scientist core technique storyline and use it as research agent evidence.",
                        "core_reference": "yes",
                        "reading_requirement": "core_full_text_or_agent_deep_read",
                        "understanding_basis": "targeted_full_text_plus_user_material",
                        "core_pdf_path": "artifacts/core_pdfs/seed.pdf",
                    }
                )
            core_pdfs = artifacts / "core_pdfs"
            core_pdfs.mkdir()
            (core_pdfs / "seed.pdf").write_bytes(b"%PDF-1.4\n% test core paper\n")
            (artifacts / "source_alignment_matrix.csv").write_text(
                "\n".join(
                    [
                        "citation_key,title,evidence_role,source_section,ppt_alignment,transcript_alignment,reference_list_alignment,alignment_status,user_understanding,core_reference,reading_requirement,understanding_basis,core_pdf_path",
                        "seed,Seed,research_agents,Part 1 / AI Scientist core techniques,Slides place this paper in the core techniques storyline,Transcript discusses end-to-end systems,Literature list seed,ppt_title_or_topic_match,User materials place this record in the AI Scientist core technique storyline and use it as research agent evidence for taxonomy and emphasis while external research claims remain bounded by literature evidence.,yes,core_full_text_or_agent_deep_read,targeted_full_text_plus_user_material,artifacts/core_pdfs/seed.pdf",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (artifacts / "source_alignment_matrix.md").write_text(
                """# Source Alignment Matrix

Workshop materials provide storyline, emphasis, and author understanding; literature claims still require citation evidence.
""",
                encoding="utf-8",
            )
            (artifacts / "core_reference_reading_plan.md").write_text(
                """# Core Reference Reading Plan

Core references selected: 1

| Citation key | Title | Requirement | Full-text artifact | User-material basis |
|---|---|---|---|---|
| seed | Seed | core_full_text_or_agent_deep_read | artifacts/core_pdfs/seed.pdf | Part 1 / AI Scientist core techniques |
""",
                encoding="utf-8",
            )
            (artifacts / "review_iteration_log.md").write_text(
                """# Review Iteration Log

## Iteration 1
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 2
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions

## Iteration 3
Breadth Structure Depth Evidence Reference understanding Visuals Revision actions source alignment core reference
""",
                encoding="utf-8",
            )
            (artifacts / "visual_evidence_map.md").write_text(
                """# Visual Evidence Map

| Artifact label | Material source | Evidence from materials | Design implication | Review status |
|---|---|---|---|---|
""",
                encoding="utf-8",
            )
            (artifacts / "artifact_review_log.md").write_text(
                """# Artifact Review Log

## Pass 1
Structure review_structure.md approved. structure_material_alignment.md approved. Evidence claim_evidence_matrix.md approved. Figures figure_table_manifest.md approved. Tables visual_evidence_map.md approved. prose_plan_paragraph_map.md approved. Revision actions applied.

## Pass 2
Structure review_structure.md accepted. structure_material_alignment.md accepted. Evidence claim_evidence_matrix.md accepted. Figures figure_table_manifest.md accepted. Tables visual_evidence_map.md accepted. prose_plan_paragraph_map.md accepted. Revision actions complete.
""",
                encoding="utf-8",
            )
            (latex / "references.bib").write_text(
                "@article{seed,title={Seed},author={A. Author},journal={Journal},year={2024}}\n",
                encoding="utf-8",
            )
            (latex / "main.aux").write_text(r"\newlabel{easysurvey:end-body}{{}{1}}" + "\n", encoding="utf-8")
            (latex / "main.pdf").write_bytes(b"%PDF-1.4\n")
            (latex / "main.tex").write_text(
                r"""\title{Professional Survey}
\author{Anonymous Authors}
\noindent\textbf{Article type:} Review Article
\begin{abstract}Short abstract.\end{abstract}
\noindent\textbf{Keywords:} AI Scientist
\section{Introduction}
Context with a citation. \cite{seed}
\section{Review Method and Corpus Construction}
Method content.
\section{Taxonomy of Research-Agent Systems}
Taxonomy content.
\section{Core Mechanisms for Research Automation}
Mechanism content.
\section{Research Agenda and Conclusion}
Conclusion content.
\section*{Declarations}
\textbf{Data availability.} No new data were generated.
\textbf{Competing interests.} To be supplied by the submitting author.
\textbf{Funding.} To be supplied by the submitting author.
\textbf{Author contributions.} To be supplied by the submitting author.
\textbf{Acknowledgements.} To be supplied by the submitting author when applicable.
""",
                encoding="utf-8",
            )
            (artifacts / "structure_material_alignment.md").write_text(
                """# Structure-Material Alignment Map

| Survey section | PPT/material source | Alignment use in outline | Evidence artifacts | Review status |
|---|---|---|---|---|
| Introduction | provided slide deck and source_alignment_matrix.csv | The supplied materials place the seed record in the core AI Scientist storyline, so the manuscript uses it to frame taxonomy and evidence-boundary discussion. | review_structure.md, source_alignment_matrix.csv, source_alignment_matrix.md | approved |
""",
                encoding="utf-8",
            )

            errors, warnings = verify(workspace, submission_ready=True)
            self.assertFalse(errors, errors)
            self.assertTrue(any("author-owned declaration" in warning for warning in warnings), warnings)

            publication_errors, publication_warnings = verify(workspace, publication_ready=True)
            self.assertFalse(publication_errors, publication_errors)
            self.assertTrue(
                any("author-owned declaration" in warning for warning in publication_warnings),
                publication_warnings,
            )

            final_errors, _ = verify(workspace, final_submit_ready=True)
            self.assertTrue(any("anonymous" in error for error in final_errors), final_errors)
            self.assertTrue(any("declaration placeholders" in error for error in final_errors), final_errors)

    def test_claude_export_builds_plugin_from_source_commands_and_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "claude-plugin"
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "export_claude_plugin.py"), "--out", str(target)],
                check=True,
                cwd=ROOT,
            )

            manifest = json.loads((target / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "easysurvey")
            self.assertEqual(
                (target / "commands" / "easysurvey.md").read_text(encoding="utf-8"),
                (ROOT / "commands" / "easysurvey.md").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                (target / "skills" / "easysurvey" / "SKILL.md").read_text(encoding="utf-8"),
                (ROOT / "skills" / "easysurvey" / "SKILL.md").read_text(encoding="utf-8"),
            )

    def test_codex_export_includes_top_level_easysurvey_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "skills"
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "export_codex_skills.py"), "--target", str(target)],
                check=True,
                cwd=ROOT,
            )
            self.assertTrue((target / "easysurvey" / "SKILL.md").exists())
            text = (target / "easysurvey" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("$easysurvey", text)

    def test_codex_export_defaults_to_agents_user_directory(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "export_codex_skills.py"), "--dry-run"],
            check=True,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

        expected = Path.home() / ".agents" / "skills" / "easysurvey"
        self.assertIn(str(expected), result.stdout)


if __name__ == "__main__":
    unittest.main()
