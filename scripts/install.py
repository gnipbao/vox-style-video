#!/usr/bin/env python3
"""Install the curated local Skill to a new directory; never update or delete an existing copy."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
from release_support import ROOT, digest, manifest_text, new_destination, payload_files
from run_checks import structural_checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, type=Path, help="Explicit nonexistent install directory")
    parser.add_argument("--dry-run", action="store_true", help="Print the payload without writing anything")
    args = parser.parse_args()
    created = []
    target = None
    try:
        target = new_destination(args.target)
        errors = structural_checks()
        if errors:
            raise ValueError("Preflight failed: " + "; ".join(errors))
        files = payload_files()
        print(f"Target: {target}\nPublic files: {len(files)}")
        if args.dry_run:
            print("\n".join(path.as_posix() for path in files))
            print("DRY RUN: no files written")
            return 0
        with tempfile.TemporaryDirectory(prefix="vox-install-stage-") as temp:
            stage = Path(temp)
            for rel in files:
                staged = stage / rel
                staged.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, staged)
                if digest(staged) != digest(ROOT / rel):
                    raise ValueError(f"Staging hash mismatch: {rel}")
            (stage / "PACKAGE-MANIFEST.json").write_text(manifest_text(stage, files), encoding="utf-8")
            # Exclusive directory and file creation prevent overwriting even if another
            # installer claimed the destination since preflight. No --force path exists.
            target.mkdir(parents=True, exist_ok=False)
            for rel in [*files, Path("PACKAGE-MANIFEST.json")]:
                destination = target / rel
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as output:
                    created.append(destination)
                    output.write((stage / rel).read_bytes())
                if digest(destination) != digest(stage / rel):
                    raise ValueError(f"Installed hash mismatch: {rel}")
        print(f"Installed: {target}; all copied file hashes verified. No host settings changed.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if created:
            # Leave partial files for inspection instead of deleting a directory that
            # might now contain user edits. Existing installs are never touched.
            print(f"Incomplete new install retained at {target}; inspect it before retrying", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
