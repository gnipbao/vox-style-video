#!/usr/bin/env python3
"""Create a side-by-side C-roll anchor-versus-keyframe review image."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("anchor", type=Path)
    parser.add_argument("keyframe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    anchor = args.anchor.expanduser().resolve()
    keyframe = args.keyframe.expanduser().resolve()
    output = args.output.expanduser().resolve()
    try:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise ValueError("required tool not found: ffmpeg")
        for label, path in (("anchor", anchor), ("keyframe", keyframe)):
            if not path.is_file():
                raise ValueError(f"{label} image does not exist: {path}")
        if output.exists() and not args.overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace it: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(anchor),
            "-i",
            str(keyframe),
            "-filter_complex",
            "[0:v]scale=-2:720:flags=lanczos,pad=iw+20:ih:0:0:color=white[a];"
            "[1:v]scale=-2:720:flags=lanczos,pad=iw+20:ih:20:0:color=white[b];"
            "[a][b]hstack=inputs=2,format=rgb24[out]",
            "-map",
            "[out]",
            "-frames:v",
            "1",
            "-y" if args.overwrite else "-n",
            str(output),
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise ValueError(f"ffmpeg review render failed: {result.stderr.strip()}")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
