from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


EXCLUDE_DIRS = {"__pycache__", ".git", ".venv", "output", "output_*"}
EXCLUDE_FILES = {".DS_Store"}


def should_skip(path: Path) -> bool:
    name = path.name
    if name in EXCLUDE_FILES:
        return True
    if path.is_dir():
        if name in EXCLUDE_DIRS:
            return True
        if name.startswith("output"):
            return True
    return False


def collect_files(skill_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in skill_dir.rglob("*"):
        if should_skip(path):
            continue
        if path.is_file():
            files.append(path)
    return files


def package(skill_dir: Path, output_zip: Path) -> None:
    files = collect_files(skill_dir)
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_zip, "w", compression=ZIP_DEFLATED) as zf:
        for file_path in files:
            arcname = file_path.relative_to(skill_dir.parent)
            zf.write(file_path, arcname.as_posix())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Package reddit-problem-discovery skill as a zip.")
    parser.add_argument("--skill-dir", type=Path, default=Path("skills/reddit-problem-discovery"))
    parser.add_argument("--output", type=Path, default=Path("dist/reddit-problem-discovery-skill.zip"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    package(args.skill_dir, args.output)
    print(f"Packaged: {args.output.resolve()}")


if __name__ == "__main__":
    main()
