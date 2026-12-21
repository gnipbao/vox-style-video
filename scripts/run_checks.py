#!/usr/bin/env python3
"""One local check entrypoint; --quick is structural, full mode uses synthetic media."""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
from doctor import check as check_environment
from release_support import ROOT, payload_files


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def structural_checks(release: bool = False) -> list[str]:
    errors = []
    try:
        files = payload_files(ROOT, release=release)
    except (OSError, ValueError) as exc:
        return [str(exc)]
    private_patterns = (
        re.compile(r"/(?:Users|home)/[A-Za-z0-9_.-]+/"),
        re.compile(r"gh[pousr]_[A-Za-z0-9]{25,}"),
        re.compile(r"sk-[A-Za-z0-9]{20,}"),
        re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),
    )
    for rel in files:
        path = ROOT / rel
        try:
            content = path.read_text(encoding="utf-8")
            if any(pattern.search(content) for pattern in private_patterns):
                errors.append(f"Possible private path/secret in {rel}; review without exposing the match")
            if path.suffix == ".py":
                ast.parse(content, filename=str(rel), feature_version=(3, 10))
            elif path.suffix == ".json":
                json.loads(content, object_pairs_hook=unique_object)
            elif path.suffix == ".md":
                for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)", content):
                    target = target.strip("<>")
                    parsed = urlsplit(target)
                    if parsed.scheme or target.startswith("#"):
                        continue
                    linked = (path.parent / unquote(parsed.path)).resolve()
                    if not linked.is_relative_to(ROOT) or not linked.exists():
                        errors.append(f"Broken/non-public local link in {rel}: {target}")
        except (OSError, ValueError, SyntaxError) as exc:
            errors.append(f"{rel}: {exc}")
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    header = skill.split("---", 2)
    if len(header) != 3 or header[0].strip() or "name: vox-style-video" not in header[1] or "description:" not in header[1]:
        errors.append("SKILL.md must have name/description YAML frontmatter")
    print(f"Checked {len(files)} public files: Python 3.10 syntax, JSON, relative links, basic privacy patterns")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="Structure only; skips every behavior/media test")
    parser.add_argument("--release", action="store_true", help="Also require a complete LICENSE file")
    args = parser.parse_args()
    checks, errors = check_environment(planning_only=args.quick)
    for item in checks:
        print(f"PASS: {item}", flush=True)
    if errors:
        for item in errors:
            print(f"ERROR: {item}", file=sys.stderr)
        return 1
    errors.extend(structural_checks(release=args.release))
    if not args.quick and not errors:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        tests = sorted((ROOT / "scripts").glob("test_*.py"))
        if not tests:
            errors.append("No regression tests discovered")
        for test in tests:
            print(f"RUN: {test.name}", flush=True)
            try:
                result = subprocess.run([sys.executable, "-B", str(test)], cwd=ROOT,
                                        env=env, capture_output=True, text=True, timeout=240)
                print(result.stdout.strip(), flush=True)
                if result.returncode:
                    errors.append(f"{test.name} exited {result.returncode}: {result.stderr.strip()}")
                else:
                    print(f"PASS: {test.name}", flush=True)
            except (OSError, subprocess.TimeoutExpired) as exc:
                errors.append(f"{test.name}: {exc}")
    for item in errors:
        print(f"ERROR: {item}", file=sys.stderr)
    scope = "structural checks only" if args.quick else "structural and local fixture checks"
    print(f"{'FAIL' if errors else 'PASS'}: {scope}; not proof of real model output quality")
    if not args.release and not (ROOT / "LICENSE").is_file():
        print("RELEASE PENDING: no LICENSE; run --release before distribution")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
