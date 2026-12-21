#!/usr/bin/env python3
"""Extract a stable frame shortly before the end of a video clip."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input video")
    parser.add_argument("output", type=Path, help="Output PNG or JPEG")
    parser.add_argument(
        "--seconds-before-end",
        type=float,
        default=0.15,
        help="Frame offset before the media end (default: 0.15)",
    )
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"required tool not found: {name}")
    return path


def probe_duration(ffprobe: str, input_path: Path) -> float:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(input_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    return float(payload["format"]["duration"])


def main() -> int:
    args = parse_args()
    input_path = args.input.expanduser().resolve()
    output_path = args.output.expanduser().resolve()

    if not input_path.is_file():
        print(f"ERROR: input video does not exist: {input_path}", file=sys.stderr)
        return 1
    if output_path.exists() and not args.overwrite:
        print(f"ERROR: output exists; pass --overwrite to replace it: {output_path}", file=sys.stderr)
        return 1
    if args.seconds_before_end <= 0:
        print("ERROR: --seconds-before-end must be positive", file=sys.stderr)
        return 1

    try:
        ffmpeg = require_tool("ffmpeg")
        ffprobe = require_tool("ffprobe")
        duration = probe_duration(ffprobe, input_path)
        offset = min(args.seconds_before_end, max(duration / 2, 0.01))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-sseof",
                f"-{offset:.3f}",
                "-i",
                str(input_path),
                "-frames:v",
                "1",
                "-y",
                str(output_path),
            ],
            check=True,
        )
    except (RuntimeError, subprocess.CalledProcessError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: failed to extract bridge frame: {exc}", file=sys.stderr)
        return 1

    if not output_path.is_file() or output_path.stat().st_size == 0:
        print("ERROR: ffmpeg completed without a usable output frame", file=sys.stderr)
        return 1
    print(f"Bridge frame written: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
