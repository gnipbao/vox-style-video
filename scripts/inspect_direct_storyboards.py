#!/usr/bin/env python3
"""Validate direct built-in image2 storyboard files and write the ingest report."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from delivery_profiles import EXPECTED_RATIOS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to schema 1.5 or 1.6 project.json")
    return parser.parse_args()


def safe_project_path(base: Path, value: Any, label: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a non-empty path")
    rel = Path(value)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"{label} must be project-relative")
    resolved = (base / rel).resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"{label} resolves outside the project")
    return resolved


def probe(ffprobe: str, path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    stream = next(
        (item for item in payload.get("streams", []) if isinstance(item, dict) and item.get("codec_type") == "video"),
        None,
    )
    if not isinstance(stream, dict):
        raise ValueError(f"no visual stream found: {path.name}")
    width = stream.get("width")
    height = stream.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError(f"invalid visual dimensions: {path.name}")
    return {
        "width": width,
        "height": height,
        "codec": stream.get("codec_name"),
        "size_bytes": path.stat().st_size,
    }


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=f".{path.name}.", suffix=".tmp", dir=path.parent, delete=False
        ) as handle:
            temp_name = handle.name
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name:
            Path(temp_name).unlink(missing_ok=True)


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    if not project_path.is_file():
        print(f"ERROR: project file does not exist: {project_path}", file=sys.stderr)
        return 1

    try:
        data = json.loads(project_path.read_text(encoding="utf-8"))
        if data.get("schema_version") not in {"1.5", "1.6"}:
            raise ValueError("direct storyboard inspection requires schema_version '1.5' or '1.6'")
        storyboard = data.get("storyboard")
        project = data.get("project")
        handoff = data.get("manual_handoff")
        clips = data.get("clips")
        if not all(isinstance(value, dict) for value in (storyboard, project, handoff)) or not isinstance(clips, list):
            raise ValueError("project, storyboard, manual_handoff, and clips are required")
        if storyboard.get("provider") != "built-in-imagegen" or storyboard.get("model") != "gpt-image-2":
            raise ValueError("storyboard route must be locked to built-in-imagegen / gpt-image-2")
        expected_ratio = EXPECTED_RATIOS.get(project.get("aspect_ratio"))
        if expected_ratio is None:
            raise ValueError(f"unsupported project aspect ratio: {project.get('aspect_ratio')}")
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            raise ValueError("required tool not found: ffprobe")

        base = project_path.parent
        report_path = safe_project_path(base, handoff.get("storyboard_ingest_report"), "storyboard_ingest_report")
        items: list[dict[str, Any]] = []
        for clip in clips:
            if not isinstance(clip, dict):
                raise ValueError("every clip must be an object")
            for frame in clip.get("storyboard_frames", []):
                if not isinstance(frame, dict):
                    raise ValueError("every storyboard frame must be an object")
                frame_id = frame.get("id")
                path = safe_project_path(base, frame.get("image_file"), f"{frame_id}.image_file")
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"direct storyboard file is missing or not regular: {frame.get('image_file')}")
                metadata = probe(ffprobe, path)
                if abs(metadata["width"] / metadata["height"] - expected_ratio) > 0.02:
                    raise ValueError(
                        f"{frame.get('image_file')} is {metadata['width']}x{metadata['height']}, not {project.get('aspect_ratio')}"
                    )
                items.append(
                    {
                        "id": frame_id,
                        "target_file": frame.get("image_file"),
                        "status_at_inspection": frame.get("status"),
                        **metadata,
                    }
                )
        if not items:
            raise ValueError("no storyboard frames found")

        report = {
            "schema_version": "1.0",
            "phase": "storyboards",
            "technical_status": "direct-inspected",
            "provider": "built-in-imagegen",
            "model": "gpt-image-2",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "visual_acceptance_required": True,
            "items": items,
        }
        write_json_atomic(report_path, report)
    except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"validated": len(items), "report": str(report_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
