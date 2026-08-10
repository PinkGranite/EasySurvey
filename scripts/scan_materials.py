#!/usr/bin/env python3
"""Scan an EasySurvey materials directory and emit a manifest."""

from __future__ import annotations

import argparse
from pathlib import Path

from easysurvey_common import scan_materials, utc_now, write_json


def build_manifest(source_dir: Path) -> dict:
    source_dir = source_dir.resolve()
    materials = scan_materials(source_dir)
    return {
        "schema_version": 1,
        "source_dir": str(source_dir),
        "created_at": utc_now(),
        "materials": [item.to_dict() for item in materials],
        "templates": [
            item.to_dict()
            for item in materials
            if item.kind in {"latex_template_zip", "latex"} or item.role == "template"
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("materials_dir")
    parser.add_argument("--out")
    args = parser.parse_args()

    source_dir = Path(args.materials_dir).expanduser()
    if not source_dir.is_dir():
        raise SystemExit(f"materials_dir is not a directory: {source_dir}")

    manifest = build_manifest(source_dir)
    if args.out:
        write_json(Path(args.out).expanduser(), manifest)
    else:
        import json

        print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
