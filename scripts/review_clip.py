#!/usr/bin/env python3
"""Probe a clip and render a three- or six-frame contact sheet for visual review."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input video")
    parser.add_argument("output", type=Path, help="Output contact-sheet image")
    parser.add_argument("--metadata-output", type=Path, help="Optional output JSON metadata file")
    parser.add_argument("--frames", type=int, choices=(3, 6), default=6)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"required tool not found: {name}")
    return path


def probe(ffprobe: str, input_path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(input_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    streams = payload.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    if not video:
        raise ValueError("no video stream found")
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    duration = float(payload.get("format", {}).get("duration") or video.get("duration"))
    return {
        "path": str(input_path),
        "duration_seconds": round(duration, 3),
        "width": video.get("width"),
        "height": video.get("height"),
        "frame_rate": video.get("avg_frame_rate"),
        "video_codec": video.get("codec_name"),
        "audio_present": audio is not None,
        "audio_codec": audio.get("codec_name") if audio else None,
    }


def main() -> int:
    args = parse_args()
    input_path = args.input.expanduser().resolve()
    output_path = args.output.expanduser().resolve()
    metadata_path = args.metadata_output.expanduser().resolve() if args.metadata_output else None

    if not input_path.is_file():
        print(f"ERROR: input video does not exist: {input_path}", file=sys.stderr)
        return 1
    for candidate in (output_path, metadata_path):
        if candidate and candidate.exists() and not args.overwrite:
            print(f"ERROR: output exists; pass --overwrite to replace it: {candidate}", file=sys.stderr)
            return 1

    try:
        ffmpeg = require_tool("ffmpeg")
        ffprobe = require_tool("ffprobe")
        metadata = probe(ffprobe, input_path)
        duration = metadata["duration_seconds"]
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if args.frames == 3:
            middle = duration / 2.0
            closing = max(duration - 0.05, 0.0)
            filter_graph = (
                "split=3[v0][v1][v2];"
                "[v0]trim=start=0,setpts=PTS-STARTPTS,select=eq(n\\,0),scale=360:-2[f0];"
                f"[v1]trim=start={middle:.6f},setpts=PTS-STARTPTS,select=eq(n\\,0),scale=360:-2[f1];"
                f"[v2]trim=start={closing:.6f},setpts=PTS-STARTPTS,select=eq(n\\,0),scale=360:-2[f2];"
                "[f0][f1][f2]hstack=inputs=3"
            )
        else:
            fps = max(args.frames / max(duration, 0.1), 0.1)
            filter_graph = f"fps={fps:.8f},scale=360:-2,tile=3x2:nb_frames=6:padding=8:margin=8:color=white"
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(input_path),
                "-vf",
                filter_graph,
                "-frames:v",
                "1",
                "-y",
                str(output_path),
            ],
            check=True,
        )
        if metadata_path:
            metadata_path.parent.mkdir(parents=True, exist_ok=True)
            metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (RuntimeError, subprocess.CalledProcessError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: failed to review clip: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    print(f"Contact sheet written: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
