#!/usr/bin/env python3
"""Validate ten theme-linked full-explainer narration contracts."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from test_full_explainer_workflow import TEMPLATE, fill_fixture, write_project
from theme_presets import load_theme_registry, render_narrator_contract


ROOT = Path(__file__).resolve().parents[1]
APPLIER = ROOT / "scripts" / "apply_theme_preset.py"
TOPIC_ADAPTER = ROOT / "scripts" / "apply_style_preset.py"
VALIDATOR = ROOT / "scripts" / "validate_project.py"
SCAFFOLDER = ROOT / "scripts" / "scaffold_video_prompts.py"


def run(*args: str) -> None:
    result = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise AssertionError(f"command failed: {' '.join(args)}\n{result.stdout}\n{result.stderr}")


def main() -> int:
    records = load_theme_registry()["presets"]
    profile_ids = {record["narration_profile"]["id"] for record in records}
    if len(records) != 10 or len(profile_ids) != 10:
        raise AssertionError("the ten themes must expose ten distinct narration profiles")

    with tempfile.TemporaryDirectory(prefix="vox-narration-profile-") as temp_dir:
        base = Path(temp_dir)
        source = base / "source.json"
        fixture = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(fixture)
        original_voiceover = fixture["clips"][0]["voiceover"]
        write_project(source, fixture)

        for record in records:
            theme_id = record["id"]
            theme_dir = base / theme_id
            theme_dir.mkdir()
            project_path = theme_dir / "project.json"
            run(
                str(APPLIER),
                str(source),
                "--theme",
                theme_id,
                "--output",
                str(project_path),
            )
            data = json.loads(project_path.read_text(encoding="utf-8"))
            style = data["style"]
            profile = record["narration_profile"]
            if style.get("narration_profile_id") != profile["id"]:
                raise AssertionError(f"{theme_id} did not resolve its narration profile id")
            if style.get("narration_prompt_signature") != profile["prompt_signature"]:
                raise AssertionError(f"{theme_id} did not resolve its narration signature")
            if style.get("narrator") != render_narrator_contract(record):
                raise AssertionError(f"{theme_id} did not resolve its narrator contract")
            if data["clips"][0]["voiceover"] != original_voiceover:
                raise AssertionError(f"{theme_id} rewrote factual narration instead of delivery style")

            run(str(VALIDATOR), str(project_path), "--stage", "plan")
            run(str(SCAFFOLDER), str(project_path))
            prompt = (theme_dir / data["clips"][0]["prompt_file"]).read_text(encoding="utf-8")
            if profile["prompt_signature"] not in prompt or render_narrator_contract(record) not in prompt:
                raise AssertionError(f"{theme_id} video prompt dropped its narration contract")

        adapter_output = base / "topic-adapter.json"
        run(
            str(TOPIC_ADAPTER),
            str(source),
            "--preset",
            "retro-pop-comic-editorial-collage-v1",
            "--aspect-ratio",
            "9:16",
            "--output",
            str(adapter_output),
        )
        adapted = json.loads(adapter_output.read_text(encoding="utf-8"))
        if adapted["style"]["narration_profile_id"] != "newsprint-editorial-narration-v1":
            raise AssertionError("a topic adapter overrode the registered theme narration profile")

    print("PASS: 10 themes resolve distinct replayable Full Explainer narration contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
