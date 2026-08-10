#!/usr/bin/env python3
"""Inspect an optional LaTeX template zip or directory."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import zipfile
from pathlib import Path

from easysurvey_common import write_json


def read_small(path: Path, limit: int = 200000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def inspect_root(root: Path) -> dict:
    tex_files = sorted(root.rglob("*.tex"))
    cls_files = sorted(root.rglob("*.cls"))
    bst_files = sorted(root.rglob("*.bst"))
    bib_files = sorted(root.rglob("*.bib"))

    root_tex = ""
    documentclass = ""
    bibliography_mode = "unknown"
    packages: list[str] = []

    for tex in tex_files:
        text = read_small(tex)
        if "\\documentclass" not in text:
            continue
        root_tex = tex.relative_to(root).as_posix()
        match = re.search(r"\\documentclass(?:\[[^\]]*\])?\{([^}]+)\}", text)
        if match:
            documentclass = match.group(1)
        packages = re.findall(r"\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}", text)
        if "\\addbibresource" in text or "\\printbibliography" in text:
            bibliography_mode = "biblatex"
        elif "\\bibliography" in text or "\\bibliographystyle" in text:
            bibliography_mode = "bibtex"
        break

    return {
        "root": str(root),
        "root_tex": root_tex,
        "documentclass": documentclass,
        "bibliography_mode": bibliography_mode,
        "tex_files": [p.relative_to(root).as_posix() for p in tex_files],
        "class_files": [p.relative_to(root).as_posix() for p in cls_files],
        "bst_files": [p.relative_to(root).as_posix() for p in bst_files],
        "bib_files": [p.relative_to(root).as_posix() for p in bib_files],
        "packages": packages,
    }


def inspect_zip(template: Path) -> dict:
    with zipfile.ZipFile(template) as zf:
        names = sorted(name for name in zf.namelist() if not name.endswith("/"))
        tex_files = [name for name in names if Path(name).suffix.lower() == ".tex"]
        cls_files = [name for name in names if Path(name).suffix.lower() == ".cls"]
        bst_files = [name for name in names if Path(name).suffix.lower() == ".bst"]
        bib_files = [name for name in names if Path(name).suffix.lower() == ".bib"]

        root_tex = ""
        documentclass = ""
        bibliography_mode = "unknown"
        packages: list[str] = []
        for name in tex_files:
            try:
                text = zf.read(name).decode("utf-8", errors="replace")[:200000]
            except Exception:
                text = ""
            if "\\documentclass" not in text:
                continue
            root_tex = name
            match = re.search(r"\\documentclass(?:\[[^\]]*\])?\{([^}]+)\}", text)
            if match:
                documentclass = match.group(1)
            packages = re.findall(r"\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}", text)
            if "\\addbibresource" in text or "\\printbibliography" in text:
                bibliography_mode = "biblatex"
            elif "\\bibliography" in text or "\\bibliographystyle" in text:
                bibliography_mode = "bibtex"
            break

    return {
        "root": "",
        "root_tex": root_tex,
        "documentclass": documentclass,
        "bibliography_mode": bibliography_mode,
        "tex_files": tex_files,
        "class_files": cls_files,
        "bst_files": bst_files,
        "bib_files": bib_files,
        "packages": packages,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("template")
    parser.add_argument("--out")
    parser.add_argument("--extract-to")
    args = parser.parse_args()

    template = Path(args.template).expanduser().resolve()
    if not template.exists():
        raise SystemExit(f"template does not exist: {template}")

    if template.is_file() and template.suffix.lower() == ".zip":
        extract_to = Path(args.extract_to).expanduser().resolve() if args.extract_to else None
        profile = inspect_zip(template)
        if extract_to is not None:
            root = extract_to
            if root.exists():
                shutil.rmtree(root)
            root.mkdir(parents=True)
            with zipfile.ZipFile(template) as zf:
                zf.extractall(root)
            profile["root"] = str(root)
    elif template.is_dir():
        root = template
        profile = inspect_root(root)
    else:
        raise SystemExit(f"unsupported template type: {template}")

    profile["source_template"] = str(template)
    profile["template_type"] = "zip" if template.is_file() else "directory"

    if args.out:
        write_json(Path(args.out).expanduser(), profile)
    else:
        print(json.dumps(profile, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
