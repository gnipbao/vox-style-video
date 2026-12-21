#!/usr/bin/env python3
"""Offline regression tests for onboarding, fresh install and curated release boundaries."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
import doctor
from release_support import ROOT, digest, payload_files


class ReleaseToolsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="vox-public-tools-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / "source"
        for rel in payload_files():
            target = self.source / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, target)
        # This test must still exercise missing-license behavior after a real LICENSE is added.
        (self.source / "LICENSE").unlink(missing_ok=True)

    def run_tool(self, name: str, *args: object, expect: int = 0) -> subprocess.CompletedProcess:
        result = subprocess.run([sys.executable, "-B", str(self.source / "scripts" / name), *map(str, args)],
                                cwd=self.base, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def sample_license(self) -> None:
        # A local test fixture only, never an assertion of rights or a public LICENSE.
        (self.source / "LICENSE").write_text(
            "SYNTHETIC TEST FIXTURE. Not a real license grant. " * 5 + "\n", encoding="utf-8"
        )

    def test_dry_run_and_existing_target_preserved(self) -> None:
        target = self.base / "fresh"
        self.run_tool("install.py", "--target", target, "--dry-run")
        self.assertFalse(target.exists())
        self.run_tool("install.py", "--target", target)
        before = {str(path.relative_to(target)): digest(path) for path in target.rglob("*") if path.is_file()}
        self.run_tool("install.py", "--target", target, expect=1)
        after = {str(path.relative_to(target)): digest(path) for path in target.rglob("*") if path.is_file()}
        self.assertEqual(before, after)
        manifest = json.loads((target / "PACKAGE-MANIFEST.json").read_text(encoding="utf-8"))
        for entry in manifest["files"]:
            self.assertEqual(entry["sha256"], digest(target / entry["path"]))
        # An installed copy must support checks from an unrelated working directory.
        check = subprocess.run([sys.executable, "-B", str(target / "scripts/run_checks.py"), "--quick"],
                               cwd=self.base, capture_output=True, text=True, timeout=30)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_runtime_and_hidden_files_are_not_installed(self) -> None:
        sentinel = "private-fixture-" + hashlib.sha256(str(self.base).encode()).hexdigest()
        for rel in ("projects/private.json", ".dao/run.md", "dist/old.zip", "examples/.env",
                    "assets/projects/client.json", "scripts/__pycache__/private.pyc"):
            path = self.source / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(sentinel + "\n", encoding="utf-8")
        target = self.base / "installed"
        self.run_tool("install.py", "--target", target)
        for path in target.rglob("*"):
            if path.is_file():
                self.assertNotIn(sentinel, path.read_text(encoding="utf-8"))
        self.assertTrue((self.source / "projects/private.json").exists())

    def test_reject_source_nested_output(self) -> None:
        target = self.source / "assets/new-install"
        self.run_tool("install.py", "--target", target, expect=1)
        self.run_tool("create_demo.py", "--output", target, expect=1)
        self.assertFalse(target.exists())

    def test_reject_symlink_destination_and_payload(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        link = self.base / "link"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("OS does not permit this user to create symlinks")
        self.run_tool("install.py", "--target", link, expect=1)
        self.assertEqual(list(outside.iterdir()), [])
        (self.source / "scripts/leak.py").symlink_to(self.source / "SKILL.md")
        self.run_tool("install.py", "--target", self.base / "safe", expect=1)
        self.assertFalse((self.base / "safe").exists())

    def test_reject_unknown_binary_in_public_tree(self) -> None:
        (self.source / "assets/private.mp4").write_bytes(b"not public media")
        self.run_tool("install.py", "--target", self.base / "safe", expect=1)
        self.assertFalse((self.base / "safe").exists())

    def test_license_gate_blocks_release_not_daily_checks(self) -> None:
        self.run_tool("run_checks.py", "--quick")
        release = self.run_tool("run_checks.py", "--quick", "--release", expect=1)
        self.assertIn("LICENSE missing", release.stderr)
        archive = self.base / "blocked.zip"
        self.run_tool("package_skill.py", "--output", archive, expect=1)
        self.assertFalse(archive.exists())
        (self.source / "LICENSE").write_text("TODO\n", encoding="utf-8")
        self.run_tool("package_skill.py", "--output", archive, expect=1)
        self.assertFalse(archive.exists())

    def test_package_manifest_reproducibility_and_no_overwrite(self) -> None:
        self.sample_license()
        archive = self.base / "one.zip"
        self.run_tool("package_skill.py", "--output", archive, "--dry-run")
        self.assertFalse(archive.exists())
        self.run_tool("package_skill.py", "--output", archive)
        first_hash = digest(archive)
        self.run_tool("package_skill.py", "--output", archive, expect=1)
        self.assertEqual(first_hash, digest(archive))
        self.run_tool("package_skill.py", "--output", self.base / "two.zip")
        self.assertEqual(first_hash, digest(self.base / "two.zip"))
        with zipfile.ZipFile(archive) as package:
            self.assertIsNone(package.testzip())
            self.assertTrue(all(name.startswith("vox-style-video/") for name in package.namelist()))
            index = json.loads(package.read("vox-style-video/PACKAGE-MANIFEST.json"))
            for entry in index["files"]:
                content = package.read("vox-style-video/" + entry["path"])
                self.assertEqual(entry["sha256"], hashlib.sha256(content).hexdigest())
                self.assertEqual(entry["bytes"], len(content))

    def test_privacy_scan_reports_only_filename(self) -> None:
        secret = "ghp_" + "a" * 30
        (self.source / "examples/leak.json").write_text(json.dumps({"secret": secret}), encoding="utf-8")
        result = self.run_tool("run_checks.py", "--quick", expect=1)
        self.assertIn("examples/leak.json", result.stderr)
        self.assertNotIn(secret, result.stdout + result.stderr)
        self.run_tool("install.py", "--target", self.base / "blocked-install", expect=1)
        self.assertFalse((self.base / "blocked-install").exists())
        self.sample_license()
        self.run_tool("package_skill.py", "--output", self.base / "blocked.zip", expect=1)
        self.assertFalse((self.base / "blocked.zip").exists())

    def test_demo_is_planned_and_cannot_generate(self) -> None:
        output = self.base / "demo"
        self.run_tool("create_demo.py", "--output", output)
        data = json.loads((output / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(data["generation"]["credits_per_generation"], 0)
        self.assertTrue(all(clip["status"] == "planned" for clip in data["clips"]))
        self.assertTrue(all(frame["status"] == "planned" for clip in data["clips"] for frame in clip["storyboard_frames"]))
        self.assertEqual(len(list((output / "storyboards/prompts").glob("*.md"))), 6)
        self.assertEqual(len(list((output / "prompts").glob("*.md"))), 3)
        self.assertFalse(any(path.suffix in {".png", ".jpg", ".mp4"} for path in output.rglob("*")))
        for gate in ("storyboard-generation", "video-generation"):
            self.run_tool("inspect_production_gate.py", output / "project.json", "--gate", gate, "--no-write", expect=1)
        original = digest(output / "project.json")
        self.run_tool("create_demo.py", "--output", output, expect=1)
        self.assertEqual(original, digest(output / "project.json"))

    def test_new_flow_template_does_not_embed_a_quote(self) -> None:
        template = json.loads((self.source / "assets/project-flow-template.json").read_text(encoding="utf-8"))
        self.assertEqual(template["generation"]["credits_per_generation"], 0)

    def test_missing_media_dependencies_are_reported(self) -> None:
        with patch.object(doctor.shutil, "which", return_value=None):
            _, errors = doctor.check()
            self.assertEqual(len(errors), 2)
            _, planning_errors = doctor.check(planning_only=True)
            self.assertEqual(planning_errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
