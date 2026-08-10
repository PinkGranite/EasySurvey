#!/usr/bin/env python3
"""Install or preview EasySurvey skills in Codex's user skill directory."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default=str(Path.home() / ".agents" / "skills"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    target = Path(args.target).expanduser().resolve()
    for src in sorted((ROOT / "skills").iterdir()):
        if not src.is_dir():
            continue
        dst = target / src.name
        if args.dry_run:
            print(f"would install {src} -> {dst}")
            continue
        if dst.exists():
            shutil.rmtree(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
        print(f"installed {dst}")


if __name__ == "__main__":
    main()
