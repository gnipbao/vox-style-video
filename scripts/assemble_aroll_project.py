#!/usr/bin/env python3
"""Restore source audio and assemble accepted A-roll segments in manifest order."""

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
    parser.add_argument("project", type=Path, help="Path to aroll-project.json")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"A-roll project does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("A-roll project root must be an object")
    return value


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise ValueError(f"required tool not found: {name}")
    return path


def resolve_output(base: Path, value: Any, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty path")
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"{label} must be a safe project-relative path")
    output = (base / relative).resolve()
    if not output.is_relative_to(base):
        raise ValueError(f"{label} resolves outside the project")
    return output


def validate_first(project_path: Path) -> None:
    validator = Path(__file__).resolve().with_name("validate_aroll_project.py")
    result = subprocess.run(
        [sys.executable, str(validator), str(project_path), "--stage", "assemble"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise ValueError(f"A-roll assembly validation failed:\n{message}")


def run(command: list[str], label: str) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise ValueError(f"{label} failed: {result.stderr.strip()}")


def media_duration(ffprobe: str, path: Path) -> float:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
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
    project_path = args.project.expanduser().resolve()
    base = project_path.parent
    try:
        validate_first(project_path)
        data = read_object(project_path)
        ffmpeg = require_tool("ffmpeg")
        ffprobe = require_tool("ffprobe")
        project = data["project"]
        width = int(project["target_resolution"]["width"])
        height = int(project["target_resolution"]["height"])
        fps = int(project["fps"])
        final_path = resolve_output(base, data["handoff"]["output_video"], "handoff.output_video")
        if final_path.is_symlink():
            raise ValueError(f"refusing to overwrite symlink: {final_path}")
        if final_path.exists() and not args.overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace: {final_path}")

        resolved: list[tuple[dict[str, Any], Path, Path, Path]] = []
        for segment in data["segments"]:
            artifacts = segment["artifacts"]
            source = resolve_output(base, artifacts["source_segment"], f"{segment['id']}.source_segment")
            generated = resolve_output(base, artifacts["downloaded_video"], f"{segment['id']}.downloaded_video")
            normalized = resolve_output(base, artifacts["normalized_clip"], f"{segment['id']}.normalized_clip")
            if normalized.is_symlink():
                raise ValueError(f"refusing to overwrite symlink: {normalized}")
            if normalized.exists() and not args.overwrite:
                raise ValueError(f"normalized output exists; pass --overwrite to replace: {normalized}")
            resolved.append((segment, source, generated, normalized))

        normalized_paths: list[Path] = []
        expected_duration = 0.0
        for segment, source, generated, normalized in resolved:
            duration = float(segment["end_seconds"]) - float(segment["start_seconds"])
            expected_duration += duration
            normalized.parent.mkdir(parents=True, exist_ok=True)
            video_filter = (
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"setsar=1,fps={fps},tpad=stop_mode=clone:stop_duration={duration:.6f},"
                f"trim=duration={duration:.6f},setpts=PTS-STARTPTS"
            )
            audio_filter = (
                f"atrim=duration={duration:.6f},apad=pad_dur={duration:.6f},"
                f"atrim=duration={duration:.6f},asetpts=PTS-STARTPTS"
            )
            command = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y" if args.overwrite else "-n",
                "-i",
                str(generated),
                "-i",
                str(source),
                "-filter_complex",
                f"[0:v:0]{video_filter}[v];[1:a:0]{audio_filter}[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(normalized),
            ]
            run(command, f"normalize {segment['id']} and restore source audio")
            normalized_paths.append(normalized)

        final_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="vox-aroll-concat-") as temp_dir:
            concat_path = Path(temp_dir) / "concat.txt"
            concat_path.write_text("\n".join(concat_line(path) for path in normalized_paths) + "\n", encoding="utf-8")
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
                "concatenate A-roll segments",
            )

        actual_duration = media_duration(ffprobe, final_path)
        if not math.isclose(actual_duration, expected_duration, abs_tol=max(0.15, 1.0 / fps * 2)):
            raise ValueError(
                f"assembled duration {actual_duration:.3f}s differs from expected {expected_duration:.3f}s"
            )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "assembled",
                "output": str(final_path),
                "segments": len(normalized_paths),
                "duration_seconds": round(actual_duration, 3),
                "audio_policy": "restore-source-audio",
                "source_and_downloaded_files_preserved": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
