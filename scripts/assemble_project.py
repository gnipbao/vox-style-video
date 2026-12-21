#!/usr/bin/env python3
"""Concatenate accepted clips and optionally replace audio with a master voice track."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from delivery_profiles import EXPECTED_RATIOS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to project.json")
    parser.add_argument("--output", type=Path, help="Final MP4 path; defaults to output/final.mp4")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"required tool not found: {name}")
    return path


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def validate_assembly_gate(project_path: Path) -> None:
    validator = Path(__file__).with_name("validate_project.py")
    result = subprocess.run(
        [sys.executable, str(validator), str(project_path), "--stage", "assemble"],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        detail = "\n".join(
            line for line in (result.stdout + "\n" + result.stderr).splitlines() if line.strip()
        )
        raise ValueError("assembly gate is BLOCKED:\n" + detail)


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
    if not video:
        raise ValueError(f"no video stream found: {path}")
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    return {
        "width": video.get("width"),
        "height": video.get("height"),
        "frame_rate": video.get("avg_frame_rate"),
        "audio_present": audio is not None,
        "duration": float(payload.get("format", {}).get("duration") or video.get("duration")),
    }


def concat_escape(path: Path) -> str:
    return str(path).replace("'", "'\\''")


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    base = project_path.parent
    output_path = args.output.expanduser().resolve() if args.output else (base / "output" / "final.mp4")

    if not project_path.is_file():
        print(f"ERROR: project file does not exist: {project_path}", file=sys.stderr)
        return 1
    if output_path.exists() and not args.overwrite:
        print(f"ERROR: output exists; pass --overwrite to replace it: {output_path}", file=sys.stderr)
        return 1

    try:
        validate_assembly_gate(project_path)
        project = json.loads(project_path.read_text(encoding="utf-8"))
        project_config = project.get("project", {})
        clips = project.get("clips", [])
        if not clips:
            raise ValueError("project contains no clips")
        clip_paths = [resolve_path(base, clip["output_file"]) for clip in clips]
        missing = [path for path in clip_paths if not path.is_file()]
        if missing:
            raise ValueError("missing clip files: " + ", ".join(str(path) for path in missing))

        ffmpeg = require_tool("ffmpeg")
        ffprobe = require_tool("ffprobe")
        metadata = [probe(ffprobe, path) for path in clip_paths]
        first = metadata[0]
        for index, current in enumerate(metadata[1:], start=2):
            for key in ("width", "height", "frame_rate", "audio_present"):
                if current[key] != first[key]:
                    raise ValueError(f"clip {index} {key}={current[key]!r} does not match clip 1 {first[key]!r}")

        aspect_ratio = project_config.get("aspect_ratio")
        if aspect_ratio in EXPECTED_RATIOS:
            actual_ratio = float(first["width"]) / float(first["height"])
            if abs(actual_ratio - EXPECTED_RATIOS[aspect_ratio]) > 0.02:
                raise ValueError(
                    f"clip aspect ratio {first['width']}x{first['height']} does not match project.aspect_ratio={aspect_ratio}"
                )

        target_resolution = project_config.get("target_resolution")
        target_width = target_resolution.get("width") if isinstance(target_resolution, dict) else None
        target_height = target_resolution.get("height") if isinstance(target_resolution, dict) else None

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="vox-assemble-") as temp_dir_value:
            temp_dir = Path(temp_dir_value)
            concat_file = temp_dir / "clips.txt"
            concat_file.write_text(
                "".join(f"file '{concat_escape(path)}'\n" for path in clip_paths),
                encoding="utf-8",
            )
            joined = temp_dir / "joined.mp4"
            concat_command = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "18",
            ]
            if isinstance(target_width, int) and isinstance(target_height, int):
                concat_command.extend(
                    [
                        "-vf",
                        (
                            f"scale={target_width}:{target_height}:force_original_aspect_ratio=decrease:flags=lanczos,"
                            f"pad={target_width}:{target_height}:(ow-iw)/2:(oh-ih)/2:color=black"
                        ),
                    ]
                )
            if first["audio_present"]:
                concat_command.extend(["-c:a", "aac", "-b:a", "192k"])
            concat_command.extend(["-movflags", "+faststart", "-y", str(joined)])
            subprocess.run(concat_command, check=True)

            master_voice_value = project.get("audio", {}).get("master_voice_path", "")
            if master_voice_value:
                master_voice = resolve_path(base, master_voice_value)
                if not master_voice.is_file():
                    raise ValueError(f"master voice file does not exist: {master_voice}")
                subprocess.run(
                    [
                        ffmpeg,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-i",
                        str(joined),
                        "-i",
                        str(master_voice),
                        "-map",
                        "0:v:0",
                        "-map",
                        "1:a:0",
                        "-c:v",
                        "copy",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        "-shortest",
                        "-movflags",
                        "+faststart",
                        "-y",
                        str(output_path),
                    ],
                    check=True,
                )
            else:
                shutil.move(str(joined), str(output_path))

        final_metadata = probe(ffprobe, output_path)
    except (OSError, RuntimeError, ValueError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: assembly failed: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "output": str(output_path),
                "duration_seconds": round(final_metadata["duration"], 3),
                "width": final_metadata["width"],
                "height": final_metadata["height"],
                "frame_rate": final_metadata["frame_rate"],
                "audio_present": final_metadata["audio_present"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
