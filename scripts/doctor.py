#!/usr/bin/env python3
"""Read-only local environment checks; never install or contact a provider."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

MIN_PYTHON = (3, 10)
ENCODERS = {"libx264", "aac", "png", "mjpeg"}
FILTERS = {"color", "fps", "scale", "pad", "setsar", "trim", "atrim", "setpts",
           "asetpts", "tile", "hstack", "split", "select", "concat", "sine"}


def command_output(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, text=True, timeout=20)
    if result.returncode:
        raise ValueError(f"{command[0]} exited {result.returncode}: {result.stderr.strip()[:400]}")
    return result.stdout


def check(planning_only: bool = False) -> tuple[list[str], list[str]]:
    checks, errors = [], []
    version = ".".join(map(str, sys.version_info[:3]))
    if sys.version_info[:2] < MIN_PYTHON:
        errors.append(f"Python 3.10+ required; running {version}")
    else:
        checks.append(f"Python {version}; local helpers need no third-party Python packages")
    if planning_only:
        checks.append("Media tools deliberately not checked (planning-only)")
        return checks, errors
    paths = {}
    for name in ("ffmpeg", "ffprobe"):
        path = shutil.which(name)
        if not path:
            errors.append(f"{name} missing from PATH; install a trusted FFmpeg build, then rerun")
            continue
        paths[name] = path
        try:
            checks.append(command_output([path, "-version"]).splitlines()[0])
        except (OSError, ValueError, subprocess.TimeoutExpired, IndexError) as exc:
            errors.append(f"{name}: {exc}")
    if "ffmpeg" in paths:
        for option, needed in (("-encoders", ENCODERS), ("-filters", FILTERS)):
            try:
                listing = command_output([paths["ffmpeg"], "-hide_banner", option])
                names = {parts[1] for line in listing.splitlines() if len(parts := line.split()) >= 2}
                missing = needed - names
                if missing:
                    errors.append(f"ffmpeg {option} missing: {', '.join(sorted(missing))}")
                else:
                    checks.append(f"Required ffmpeg {option[1:]} available")
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                errors.append(str(exc))
    return checks, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planning-only", action="store_true", help="Skip FFmpeg checks for offline planning")
    args = parser.parse_args()
    checks, errors = check(args.planning_only)
    for item in checks:
        print(f"PASS: {item}")
    for item in errors:
        print(f"ERROR: {item}", file=sys.stderr)
    print("Not checked: host image tools, provider models, account availability, prices, visual quality.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
