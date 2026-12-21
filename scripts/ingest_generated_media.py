#!/usr/bin/env python3
"""Validate downloaded storyboard images or clips and safely copy them into a project."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from delivery_profiles import EXPECTED_RATIOS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to schema 1.4, 1.5, or 1.6 project.json")
    parser.add_argument("--phase", choices=("storyboards", "clips"), required=True)
    parser.add_argument("--download-dir", type=Path, help="Override the manifest download directory")
    parser.add_argument("--apply", action="store_true", help="Copy validated files into manifest targets")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing targets; only valid with --apply")
    return parser.parse_args()


def require_tool(name: str) -> str:
    value = shutil.which(name)
    if not value:
        raise ValueError(f"required tool not found: {name}")
    return value


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def require_text(container: dict[str, Any], key: str, label: str) -> str:
    value = container.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{key} must be a non-empty string")
    return value.strip()


def require_project_target(base: Path, value: str, label: str) -> Path:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"{label} must be a safe project-relative path")
    resolved = (base / path).resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"{label} resolves outside the project")
    return resolved


def expected_filename(identifier: str, target_value: str, default_suffix: str) -> str:
    suffix = Path(target_value).suffix.lower() or default_suffix
    return f"{identifier}{suffix}"


def probe(ffprobe: str, path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    streams = payload.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    if not isinstance(video, dict):
        raise ValueError(f"no visual stream found: {path.name}")
    width = video.get("width")
    height = video.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError(f"invalid visual dimensions: {path.name}")
    duration_value = payload.get("format", {}).get("duration") or video.get("duration")
    duration = float(duration_value) if duration_value not in (None, "N/A") else None
    return {
        "width": width,
        "height": height,
        "duration_seconds": duration,
        "avg_frame_rate": video.get("avg_frame_rate"),
        "audio_present": any(stream.get("codec_type") == "audio" for stream in streams),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_atomic(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix=f".{target.name}.", suffix=".ingest", dir=target.parent, delete=False) as handle:
            temp_name = handle.name
        shutil.copy2(source, temp_name)
        os.replace(temp_name, target)
        temp_name = None
    finally:
        if temp_name:
            Path(temp_name).unlink(missing_ok=True)


def write_json_atomic(target: Path, value: dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=f".{target.name}.", suffix=".tmp", dir=target.parent, delete=False
        ) as handle:
            temp_name = handle.name
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_name, target)
        temp_name = None
    finally:
        if temp_name:
            Path(temp_name).unlink(missing_ok=True)


def main() -> int:
    args = parse_args()
    if args.overwrite and not args.apply:
        print("ERROR: --overwrite requires --apply", file=sys.stderr)
        return 1
    project_path = args.project.expanduser().resolve()
    if not project_path.is_file():
        print(f"ERROR: project file does not exist: {project_path}", file=sys.stderr)
        return 1

    try:
        project = json.loads(project_path.read_text(encoding="utf-8"))
        if project.get("schema_version") not in {"1.4", "1.5", "1.6"}:
            raise ValueError("generated-media ingest requires schema_version '1.4', '1.5', or '1.6'")
        base = project_path.parent
        project_data = project.get("project")
        handoff = project.get("manual_handoff")
        clips = project.get("clips")
        if not isinstance(project_data, dict) or not isinstance(handoff, dict) or not isinstance(clips, list):
            raise ValueError("project, manual_handoff, and clips are required")
        if handoff.get("browser_automation") != "disabled":
            raise ValueError("manual_handoff.browser_automation must be disabled")
        ffprobe = require_tool("ffprobe")

        directory_field = "storyboard_download_dir" if args.phase == "storyboards" else "video_download_dir"
        report_field = "storyboard_ingest_report" if args.phase == "storyboards" else "video_ingest_report"
        configured_dir = require_project_target(
            base, require_text(handoff, directory_field, "manual_handoff"), f"manual_handoff.{directory_field}"
        )
        download_dir = args.download_dir.expanduser().resolve() if args.download_dir else configured_dir
        if not download_dir.is_dir():
            raise ValueError(f"download directory does not exist: {download_dir}")
        report_path = require_project_target(
            base, require_text(handoff, report_field, "manual_handoff"), f"manual_handoff.{report_field}"
        )
        expected_ratio = EXPECTED_RATIOS.get(project_data.get("aspect_ratio"))
        if expected_ratio is None:
            raise ValueError(f"unsupported project aspect ratio: {project_data.get('aspect_ratio')}")
        tolerance = handoff.get("duration_tolerance_seconds")
        if not isinstance(tolerance, (int, float)) or isinstance(tolerance, bool):
            raise ValueError("manual_handoff.duration_tolerance_seconds must be numeric")

        expected: list[dict[str, Any]] = []
        if args.phase == "storyboards":
            for clip in clips:
                if not isinstance(clip, dict):
                    raise ValueError("every clip must be an object")
                for frame in clip.get("storyboard_frames", []):
                    if not isinstance(frame, dict):
                        raise ValueError("every storyboard frame must be an object")
                    frame_id = require_text(frame, "id", "storyboard_frame")
                    target_value = require_text(frame, "image_file", frame_id)
                    expected.append(
                        {
                            "id": frame_id,
                            "filename": expected_filename(frame_id, target_value, ".png"),
                            "target_value": target_value,
                            "expected_duration": None,
                        }
                    )
        else:
            for clip in clips:
                if not isinstance(clip, dict):
                    raise ValueError("every clip must be an object")
                clip_id = require_text(clip, "id", "clip")
                target_value = require_text(clip, "output_file", clip_id)
                expected.append(
                    {
                        "id": clip_id,
                        "filename": expected_filename(clip_id, target_value, ".mp4"),
                        "target_value": target_value,
                        "expected_duration": clip.get("duration_seconds"),
                    }
                )
        if not expected:
            raise ValueError(f"no expected {args.phase} found")

        expected_names = {item["filename"] for item in expected}
        available_names = {path.name for path in download_dir.iterdir() if path.is_file() and not path.name.startswith(".")}
        missing = sorted(expected_names - available_names)
        if missing:
            raise ValueError("missing expected downloads: " + ", ".join(missing))
        unexpected = sorted(available_names - expected_names)

        mappings: list[dict[str, Any]] = []
        target_paths: list[Path] = []
        audio_states: set[bool] = set()
        for item in expected:
            source = download_dir / item["filename"]
            if source.is_symlink():
                raise ValueError(f"download must be a regular file, not a symlink: {source.name}")
            target = require_project_target(base, item["target_value"], f"{item['id']} target")
            metadata = probe(ffprobe, source)
            actual_ratio = metadata["width"] / metadata["height"]
            if abs(actual_ratio - expected_ratio) > 0.02:
                raise ValueError(
                    f"{source.name} is {metadata['width']}x{metadata['height']}, not {project_data.get('aspect_ratio')}"
                )
            if args.phase == "clips":
                expected_duration = item["expected_duration"]
                actual_duration = metadata["duration_seconds"]
                if not isinstance(expected_duration, (int, float)) or actual_duration is None:
                    raise ValueError(f"cannot compare duration for {source.name}")
                if abs(float(actual_duration) - float(expected_duration)) > float(tolerance):
                    raise ValueError(
                        f"{source.name} duration {actual_duration:.3f}s differs from expected {expected_duration}s by more than {tolerance}s"
                    )
                audio_states.add(bool(metadata["audio_present"]))
            target_paths.append(target)
            mappings.append(
                {
                    "id": item["id"],
                    "source_filename": source.name,
                    "target_file": item["target_value"],
                    "size_bytes": source.stat().st_size,
                    "sha256": sha256_file(source),
                    **metadata,
                }
            )
        if args.phase == "clips" and len(audio_states) > 1:
            raise ValueError("downloaded clips mix audio-present and silent files; normalize audio before assembly")

        existing_targets = [target for target in target_paths if target.exists()]
        if args.apply and existing_targets and not args.overwrite:
            raise ValueError("targets already exist; pass --overwrite to replace them: " + ", ".join(str(p) for p in existing_targets))

        if args.apply:
            for item, target in zip(expected, target_paths, strict=True):
                copy_atomic(download_dir / item["filename"], target)
            report = {
                "schema_version": "1.1",
                "phase": args.phase,
                "technical_status": "imported",
                "source_directory": handoff.get(directory_field) if args.download_dir is None else "user-supplied-directory",
                "copied_not_moved": True,
                "unexpected_files_ignored": unexpected,
                "items": mappings,
            }
            write_json_atomic(report_path, report)

        result = {
            "phase": args.phase,
            "mode": "apply" if args.apply else "dry-run",
            "validated": len(mappings),
            "unexpected_files_ignored": unexpected,
            "report": str(report_path) if args.apply else None,
            "items": mappings,
        }
    except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
