#!/usr/bin/env python3
"""Normalize and concatenate accepted C-roll clips as a silent sequence."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to croll-project.json")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"C-roll project does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("C-roll project root must be an object")
    return value


def resolve_path(base: Path, value: Any) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("artifact path must be a non-empty string")
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def run(command: list[str], label: str) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise ValueError(f"{label} failed: {result.stderr.strip()}")


def media_duration(ffprobe: str, path: Path) -> float:
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise ValueError(f"ffprobe failed for {path}: {result.stderr.strip()}")
    return float(result.stdout.strip())


def concat_line(path: Path) -> str:
    escaped = str(path).replace("'", "'\\''")
    return f"file '{escaped}'"


def main() -> int:
    args = parse_args()
    manifest_path = args.project.expanduser().resolve()
    base = manifest_path.parent
    try:
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            raise ValueError("ffmpeg and ffprobe are required")
        data = read_object(manifest_path)
        if data.get("schema_version") != "1.0" or data.get("project", {}).get("mode") != "c-roll":
            raise ValueError("assembly requires a schema 1.0 c-roll manifest")
        project = data["project"]
        handoff = data["handoff"]
        shots = data["shots"]
        width = int(project["target_resolution"]["width"])
        height = int(project["target_resolution"]["height"])
        fps = int(project["fps"])
        final_path = resolve_path(base, handoff["output_video"])
        if final_path.exists() and not args.overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace it: {final_path}")

        normalized_paths: list[Path] = []
        expected_duration = 0.0
        for shot in shots:
            if shot.get("approvals", {}).get("video") != "accepted":
                raise ValueError(f"{shot.get('id')} must have approvals.video='accepted' before assembly")
            artifacts = shot["artifacts"]
            downloaded = resolve_path(base, artifacts["downloaded_video"])
            review = resolve_path(base, artifacts["video_review_sheet"])
            normalized = resolve_path(base, artifacts["normalized_clip"])
            if not downloaded.is_file():
                raise ValueError(f"accepted downloaded video does not exist: {downloaded}")
            if not review.is_file():
                raise ValueError(f"accepted video review sheet does not exist: {review}")
            duration = float(shot["duration_seconds"])
            expected_duration += duration
            normalized.parent.mkdir(parents=True, exist_ok=True)
            video_filter = (
                f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"fps={fps},trim=duration={duration:g},setpts=PTS-STARTPTS"
            )
            run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y" if args.overwrite else "-n",
                    "-i",
                    str(downloaded),
                    "-vf",
                    video_filter,
                    "-an",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(normalized),
                ],
                f"normalize {shot['id']}",
            )
            normalized_paths.append(normalized)

        final_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="vox-croll-concat-") as temp_dir:
            concat_path = Path(temp_dir) / "concat.txt"
            concat_path.write_text(
                "\n".join(concat_line(path) for path in normalized_paths) + "\n",
                encoding="utf-8",
            )
            run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y" if args.overwrite else "-n",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_path),
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(final_path),
                ],
                "concatenate C-roll clips",
            )

        actual_duration = media_duration(ffprobe, final_path)
        tolerance = max(0.15, 2.0 / fps)
        if not math.isclose(actual_duration, expected_duration, abs_tol=tolerance):
            raise ValueError(
                f"assembled duration {actual_duration:.3f}s differs from expected {expected_duration:.3f}s"
            )
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "assembled",
                "output": str(final_path),
                "shots": len(normalized_paths),
                "duration_seconds": round(actual_duration, 3),
                "audio_policy": "silent",
                "anchor_and_downloaded_files_preserved": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
