#!/usr/bin/env python3
"""Curated text payload and non-overwriting destination checks shared by release tools."""

from __future__ import annotations

import hashlib
import json
import os
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = ("SKILL.md", "README.md", "CONTRIBUTING.md", "RELEASING.md",
                  "THIRD_PARTY_NOTICES.md", "CHANGELOG.md", ".gitignore", ".gitattributes")
OPTIONAL_FILES = ("LICENSE",)
PAYLOAD_DIRS = ("agents", "assets", "examples", "references", "scripts", ".github")
SUFFIXES = {".md", ".json", ".py", ".yaml", ".yml", ".txt"}
SKIP_DIRS = {"__pycache__", "projects", "downloads", "renders", "dist", "node_modules"}


def payload_files(root: Path = ROOT, release: bool = False) -> list[Path]:
    root = root.resolve()
    files = []

    def visit(path: Path) -> None:
        if path.is_symlink():
            raise ValueError(f"Symlink forbidden in public payload: {path.relative_to(root)}")
        if path.is_dir():
            for child in sorted(path.iterdir()):
                if child.name in SKIP_DIRS or child.name.startswith((".", "__pycache__")):
                    continue
                visit(child)
        elif path.is_file():
            if path.parent == root or path.suffix in SUFFIXES:
                files.append(path.relative_to(root))
            else:
                raise ValueError(f"Unexpected non-text payload file; review explicitly: {path.relative_to(root)}")
        else:
            raise ValueError(f"Missing or non-regular payload: {path.relative_to(root)}")

    for name in REQUIRED_FILES:
        path = root / name
        if not path.is_file():
            raise ValueError(f"Required public file missing: {name}")
        visit(path)
    for name in OPTIONAL_FILES:
        if os.path.lexists(root / name):
            visit(root / name)
    for name in PAYLOAD_DIRS:
        if not (root / name).is_dir():
            raise ValueError(f"Required public directory missing: {name}")
        visit(root / name)
    keys = [unicodedata.normalize("NFC", path.as_posix()).casefold() for path in files]
    if len(keys) != len(set(keys)):
        raise ValueError("Public filenames collide under Unicode normalization/case folding")
    if release:
        license_path = root / "LICENSE"
        if not license_path.is_file():
            raise ValueError("Release blocked: LICENSE missing; maintainer must choose terms and copyright holder")
        license_text = license_path.read_text(encoding="utf-8")
        if len(license_text.strip()) < 100 or any(
            marker in license_text.lower() for marker in ("[year]", "[fullname]", "todo", "license pending")
        ):
            raise ValueError("Release blocked: LICENSE appears incomplete; human rights review required")
    return sorted(files)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root: Path, files: list[Path]) -> dict:
    return {"format_version": 1, "skill": "vox-style-video", "files": [
        {"path": path.as_posix(), "sha256": digest(root / path), "bytes": (root / path).stat().st_size}
        for path in files
    ]}


def manifest_text(root: Path, files: list[Path]) -> str:
    return json.dumps(inventory(root, files), ensure_ascii=False, indent=2) + "\n"


def new_destination(value: Path, root: Path = ROOT) -> Path:
    path = value.expanduser().absolute()
    if os.path.lexists(path):
        raise ValueError(f"Destination already exists (including symlinks); no overwrite: {path}")
    resolved, source = path.resolve(), root.resolve()
    if resolved.is_relative_to(source) or source.is_relative_to(resolved):
        raise ValueError("Destination must be outside, and not an ancestor of, the source Skill")
    return resolved
