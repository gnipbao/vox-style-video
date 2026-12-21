#!/usr/bin/env python3
"""Validate all shared themes across A-roll, B-roll, C-roll and explainers."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from scaffold_aroll_handoff import video_prompt as render_aroll_prompt
from scaffold_croll_handoff import keyframe_prompt as render_croll_keyframe_prompt
from theme_presets import load_theme_registry, render_distinctiveness_contract, resolve_theme


ROOT = Path(__file__).resolve().parent.parent
APPLIER = ROOT / "scripts" / "apply_theme_preset.py"
VALIDATE_BROLL = ROOT / "scripts" / "validate_broll_pack.py"
SCAFFOLD_BROLL = ROOT / "scripts" / "scaffold_broll_pack.py"
VALIDATE_FULL = ROOT / "scripts" / "validate_project.py"
SCAFFOLD_STORYBOARD = ROOT / "scripts" / "scaffold_storyboard_prompts.py"
SCAFFOLD_VIDEO = ROOT / "scripts" / "scaffold_video_prompts.py"
EXPECTED = {
    "american-retro",
    "swiss-modern",
    "punk-zine",
    "soviet-constructivist",
    "wpa-propaganda",
    "70s-groovy",
    "chinese-ink",
    "atomic-age",
    "newsprint-editorial",
    "gilded-deco",
}
RISKY_MOTION = ("snap zoom", "quick zoom", "slam", "whip-pan", "whip pan", "sudden punch-in")
KNOWN_COLLISION_PAIRS = {
    ("wpa-propaganda", "70s-groovy"),
    ("newsprint-editorial", "gilded-deco"),
}


def run(*args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(list(args), capture_output=True, text=True)
    if result.returncode != 0:
        raise AssertionError(f"command failed: {' '.join(args)}\n{result.stdout}\n{result.stderr}")
    return result


def make_image(path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the theme regression test")
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=#E8DFC8:s=180x320",
            "-frames:v",
            "1",
            "-y",
            str(path),
        ],
        check=True,
    )


def main() -> int:
    registry = load_theme_registry()
    if registry.get("distinctiveness_contract_version") != "1.0":
        raise AssertionError("expected distinctiveness contract version 1.0")
    records = registry["presets"]
    ids = {record["id"] for record in records}
    if ids != EXPECTED:
        raise AssertionError(f"expected exactly ten shared themes, got {sorted(ids)}")
    narration_ids = {record["narration_profile"]["id"] for record in records}
    if len(narration_ids) != 10:
        raise AssertionError("expected one distinct narration profile per shared theme")
    by_id = {record["id"]: record for record in records}
    for left_id, right_id in KNOWN_COLLISION_PAIRS:
        left = by_id[left_id]["style"]["distinctiveness"]
        right = by_id[right_id]["style"]["distinctiveness"]
        for field in ("palette_hierarchy", "shape_language", "rendering_rule", "typography_signature"):
            if left[field].casefold() == right[field].casefold():
                raise AssertionError(f"known collision pair {left_id}/{right_id} shares {field}")
    for theme_id in sorted(ids):
        for track in ("a-roll", "b-roll-template", "c-roll", "full-explainer"):
            for ratio in ("9:16", "16:9", "1:1", "3:4"):
                style = resolve_theme(theme_id, track, ratio)["style"]
                if style["prompt_signature"] != f"THEME_LOCK:{theme_id}":
                    raise AssertionError(f"signature mismatch for {theme_id}")
                if not style["composition"] or len(style["palette"]) < 3:
                    raise AssertionError(f"incomplete resolved theme: {theme_id} {ratio}")
                motion = " ".join(style["motion_grammar"]).lower()
                if any(term in motion for term in RISKY_MOTION):
                    raise AssertionError(f"unsafe motion grammar in {theme_id}: {motion}")
                rendered_distinctiveness = render_distinctiveness_contract(
                    style,
                    application_scope="regression fixture",
                )
                if rendered_distinctiveness[0] != f"DISTINCTIVENESS_LOCK:{theme_id}-v1":
                    raise AssertionError(f"distinctiveness signature mismatch for {theme_id}")

    with tempfile.TemporaryDirectory(prefix="vox-theme-test-") as temp:
        temp_dir = Path(temp)
        approved_fixture = temp_dir / "approved-fixture.png"
        make_image(approved_fixture)
        broll_source = ROOT / "examples" / "broll-pack-example.json"
        aroll_source = ROOT / "assets" / "aroll-project-template.json"
        croll_source = ROOT / "assets" / "croll-project-template.json"
        full_source = ROOT / "assets" / "project-flow-template.json"
        for theme_id in sorted(ids):
            theme_dir = temp_dir / theme_id
            theme_dir.mkdir()
            broll_output = theme_dir / "broll-pack.json"
            run(
                sys.executable,
                str(APPLIER),
                str(broll_source),
                "--theme",
                theme_id,
                "--output",
                str(broll_output),
            )
            run(sys.executable, str(VALIDATE_BROLL), str(broll_output), "--stage", "gate2")
            run(sys.executable, str(SCAFFOLD_BROLL), str(broll_output), "--gate", "2")
            applied = json.loads(broll_output.read_text(encoding="utf-8"))
            approved_artifacts = applied["items"][0]["artifacts"]
            for field in ("approved_still", "empty_first_frame"):
                target = theme_dir / approved_artifacts[field]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(approved_fixture, target)
            gate2_qa = theme_dir / applied["handoff"]["gate2_qa"]
            gate2_qa.parent.mkdir(parents=True, exist_ok=True)
            gate2_qa.write_text("broll-01: still=approved\n", encoding="utf-8")
            run(sys.executable, str(VALIDATE_BROLL), str(broll_output), "--stage", "gate3")
            run(sys.executable, str(SCAFFOLD_BROLL), str(broll_output), "--gate", "3")
            if applied["style"]["theme_prompt_signature"] != f"THEME_LOCK:{theme_id}":
                raise AssertionError(f"B-roll theme application failed for {theme_id}")
            generated_prompt = (theme_dir / "broll" / "broll-01" / "video-prompt.md").read_text(encoding="utf-8").lower()
            if f"theme_lock:{theme_id}" not in generated_prompt:
                raise AssertionError(f"B-roll scaffold dropped the theme lock for {theme_id}")
            if f"distinctiveness_lock:{theme_id}-v1" not in generated_prompt:
                raise AssertionError(f"B-roll scaffold dropped the distinctiveness lock for {theme_id}")
            if any(term in generated_prompt for term in RISKY_MOTION):
                raise AssertionError(f"B-roll scaffold emitted risky motion language for {theme_id}")

            aroll_output = temp_dir / f"aroll-{theme_id}.json"
            run(
                sys.executable,
                str(APPLIER),
                str(aroll_source),
                "--theme",
                theme_id,
                "--output",
                str(aroll_output),
            )
            applied = json.loads(aroll_output.read_text(encoding="utf-8"))
            if applied["style"]["theme_prompt_signature"] != f"THEME_LOCK:{theme_id}":
                raise AssertionError(f"A-roll theme application failed for {theme_id}")
            aroll_prompt = render_aroll_prompt(applied, applied["segments"][0]).lower()
            if f"distinctiveness_lock:{theme_id}-v1" not in aroll_prompt:
                raise AssertionError(f"A-roll scaffold dropped the distinctiveness lock for {theme_id}")
            if "background and props only" not in aroll_prompt:
                raise AssertionError(f"A-roll distinctiveness escaped the presenter protection scope for {theme_id}")

            croll_output = temp_dir / f"croll-{theme_id}.json"
            run(
                sys.executable,
                str(APPLIER),
                str(croll_source),
                "--theme",
                theme_id,
                "--output",
                str(croll_output),
            )
            applied = json.loads(croll_output.read_text(encoding="utf-8"))
            if applied["style"]["theme_prompt_signature"] != f"THEME_LOCK:{theme_id}":
                raise AssertionError(f"C-roll theme application failed for {theme_id}")
            croll_prompt = render_croll_keyframe_prompt(
                applied,
                applied["shots"][0],
                resolve_theme(theme_id, "c-roll", applied["project"]["aspect_ratio"]),
            ).lower()
            if f"distinctiveness_lock:{theme_id}-v1" not in croll_prompt:
                raise AssertionError(f"C-roll scaffold dropped the distinctiveness lock for {theme_id}")
            if "never alter the protected photographic anchor" not in croll_prompt:
                raise AssertionError(f"C-roll distinctiveness escaped the anchor protection scope for {theme_id}")

            full_output = theme_dir / "project.json"
            run(
                sys.executable,
                str(APPLIER),
                str(full_source),
                "--theme",
                theme_id,
                "--output",
                str(full_output),
            )
            run(sys.executable, str(VALIDATE_FULL), str(full_output), "--stage", "plan")
            run(sys.executable, str(SCAFFOLD_STORYBOARD), str(full_output))
            run(sys.executable, str(SCAFFOLD_VIDEO), str(full_output))
            full_prompt = (theme_dir / "prompts" / "clip-01.md").read_text(encoding="utf-8").lower()
            storyboard_prompt = (theme_dir / "storyboards" / "prompts" / "clip-01-opening.md").read_text(
                encoding="utf-8"
            ).lower()
            for prompt in (full_prompt, storyboard_prompt):
                if f"theme_lock:{theme_id}" not in prompt:
                    raise AssertionError(f"full-explainer scaffold dropped the theme lock for {theme_id}")
                if f"distinctiveness_lock:{theme_id}-v1" not in prompt:
                    raise AssertionError(f"full-explainer scaffold dropped the distinctiveness lock for {theme_id}")
                if any(term in prompt for term in RISKY_MOTION):
                    raise AssertionError(f"full-explainer scaffold emitted risky motion language for {theme_id}")
            full_data = json.loads(full_output.read_text(encoding="utf-8"))
            narration_lock = full_data["style"]["narration_prompt_signature"].lower()
            if narration_lock not in full_prompt:
                raise AssertionError(f"full-explainer scaffold dropped the narration lock for {theme_id}")

    print(
        "Shared theme layout and distinctiveness validation passed for "
        "10 themes × 4 tracks × 4 ratios, including the two observed collision pairs."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
