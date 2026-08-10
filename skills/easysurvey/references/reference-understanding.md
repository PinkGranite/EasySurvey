# Reference Understanding Standard

Use this reference during literature search, screening, evidence synthesis, and
drafting.

## Seed References

If the materials directory contains files such as `literatures.md`,
`references.md`, `bibliography.bib`, or `*.bib`, treat them as user-supplied
seed references.

Rules:

- Preserve all user seed references unless they are duplicates, invalid, or
  clearly outside the final scope.
- Screen user seeds before expansion search.
- Mark seed records in the screening database with
  `user_seed_priority=required_seed` or `optional_seed`.
- Expand the pool only for uncovered clusters, missing benchmark/method/risk
  areas, or unmet reference budgets.

## Understanding Records

Every included or user-seed reference needs an understanding artifact, normally
under:

```text
<workspace>/artifacts/paper_notes/<citation_key>.md
```

Minimum note fields:

- Bibliographic identity: title, authors, venue/source, year, DOI/arXiv/URL
- Access status: downloaded full text, online abstract, metadata only, or unavailable
- One-sentence contribution
- Method/system studied
- Evidence type: empirical, benchmark, theory, survey, system, position, practice
- Main results or claims relevant to this review
- Limitations, threats, or disputed points
- Section assignment
- How it may be cited safely

## Source Alignment

For workshop-style inputs, reference understanding must align three material
channels before drafting:

- presentation slides/PPT/PDF: storyline, taxonomy, section logic, and the
  presenter's placement of each literature cluster;
- transcript or meeting notes: paper-specific explanation, critique, open
  questions, and author priorities;
- user literature list or BibTeX: seed bibliography that must be screened and
  preserved unless duplicate, invalid, or out of scope.

Write this alignment to:

```text
<workspace>/artifacts/source_alignment_matrix.csv
```

Each aligned record should include source section, slide/transcript evidence
when available, user-understanding signal, core-reference flag, reading
requirement, and understanding basis.

## Full-Text Policy

- Download and read full text when available through arXiv, DOI landing pages,
  publisher pages, user-provided PDFs, or project repositories.
- When full text is unavailable, use reliable online sources: abstract pages,
  official venue pages, arXiv metadata, DOI metadata, project pages, or author
  pages. Mark `full_text_status=online_only` or `metadata_only`.
- Do not cite a paper for a precise claim unless the understanding note supports
  that claim.
- Non-core records may use abstract plus user-material understanding when the
  claim boundary is conservative.
- Core references that carry the survey's taxonomy, framework, storyline, or
  central argumentative turns require targeted full-text reading when accessible.

## Screening Database Fields

Use these fields when available:

- `final_decision`: include, reserve, exclude, maybe
- `full_text_status`: downloaded, online_only, metadata_only, unavailable
- `understanding_artifact`: path to the note
- `user_seed_priority`: required_seed, optional_seed, expanded
- `evidence_reading_depth`: full, targeted, abstract, metadata
- `evidence_risk`: strong, recommended, weak, disputed, practice-only
- `source_section`: where the user literature list or slides place the record
- `source_alignment_status`: ppt match, transcript match, seed-section match, or weak/unaligned
- `user_understanding_signal`: distilled user-material understanding for citation use
- `core_reference`: yes/no
- `reading_requirement`: abstract_plus_user_understanding or core_full_text_or_agent_deep_read
- `understanding_basis`: abstract/full-text/metadata plus user-material basis
- `core_pdf_path`: local path to downloaded core full text when available

## Expansion Strategy

Expand in clusters, not by blind keyword accumulation:

- Related surveys
- Foundational or canonical papers
- Mechanism families
- Benchmark/evaluation work
- Domain case studies
- Critiques, safety, limitations, and negative evidence
- Recent work needed for recency-sensitive fields
