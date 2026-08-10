#!/usr/bin/env python3
"""Export EasySurvey commands and skills into a Claude Code plugin layout."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "plugins" / "claude"))
    args = parser.parse_args()

    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    copy_tree(ROOT / "commands", out / "commands")
    copy_tree(ROOT / "skills", out / "skills")

    plugin_dir = out / ".claude-plugin"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "name": "easysurvey",
        "version": "0.1.0",
        "description": "Agent-native literature review workflow from free-form workshop and research materials.",
        "author": {"name": "PinkGranite"},
        "license": "Apache-2.0",
        "keywords": ["claude-code", "codex", "literature-review", "survey", "latex"],
    }
    (plugin_dir / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"exported: {out}")


if __name__ == "__main__":
    main()
