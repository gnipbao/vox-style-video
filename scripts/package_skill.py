#!/usr/bin/env python3
"""Create a curated release ZIP outside the source; requires LICENSE and never overwrites."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
from release_support import ROOT, digest, new_destination, payload_files
from run_checks import structural_checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New .zip path outside this Skill")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        output = new_destination(args.output)
        if output.suffix.lower() != ".zip":
            raise ValueError("Output must use .zip")
        errors = structural_checks(release=True)
        if errors:
            raise ValueError("Preflight failed: " + "; ".join(errors))
        files = payload_files(release=True)
        print(f"Output: {output}\nPublic files: {len(files)}")
        if args.dry_run:
            print("\n".join(path.as_posix() for path in files))
            print("DRY RUN: no archive written")
            return 0
        # Hash the exact bytes to be archived, not a second read of a mutable source.
        entries = [(path.as_posix(), (ROOT / path).read_bytes()) for path in files]
        manifest = {"format_version": 1, "skill": "vox-style-video", "files": [
            {"path": name, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
            for name, content in entries
        ]}
        entries.append(("PACKAGE-MANIFEST.json", (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")))
        output.parent.mkdir(parents=True, exist_ok=True)
        # A fixed timestamp and permissions make archives reproducible for identical
        # text payloads on the same Python/zlib runtime. 'x' refuses existing files.
        with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in sorted(entries):
                entry = zipfile.ZipInfo("vox-style-video/" + name, date_time=(2020, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, content)
        print(f"SHA256: {digest(output)}\nCreated {output}; no upload or publication performed")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
