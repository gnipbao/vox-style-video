#!/usr/bin/env python3
"""Regression replay for schema 1.6 shared-theme motion prompts and gates."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from inspect_production_gate import inspect_prompt_replay
from prompt_contracts import narration_block_violations


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
TEMPLATE = ROOT / "assets" / "project-flow-template.json"


def run(*args: str, expect: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if result.returncode != expect:
        raise AssertionError(
            f"expected exit {expect}, got {result.returncode}: {' '.join(args)}\n{result.stdout}\n{result.stderr}"
        )
    return result


def write_project(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fill_fixture(data: dict[str, Any]) -> None:
    project = data["project"]
    project["slug"] = "motion-gate-regression"
    project["title"] = "How a paper signal becomes evidence"
    project["language"] = "en-US"
    data["creative"].update(
        {
            "audience": "curious general viewers",
            "single_claim": "A readable explanation reveals one relationship at a time.",
            "evidence": ["User-approved regression premise"],
            "cta": "Inspect the relationship before accepting the clip.",
        }
    )
    data["director"]["selection_reason"] = (
        "How-it-works exposes one signal, its mechanism, and the evidence needed to judge it."
    )
    style = data["style"]
    style["theme_selection_reason"] = "Newsprint evidence cards fit a claim-first explanation about readable signals."
    style["topic_motifs"] = ["signal cards", "evidence arrows"]
    style["topic_avoid"] = ["decorative technology imagery without an explanatory role"]
    data["storyboard"]["credits_per_generation"] = 1
    # Synthetic test quote, not a provider price. New user templates start unconfirmed.
    data["generation"]["credits_per_generation"] = 15
    narrations = [
        "A clear explanation begins with one visible problem and one question.",
        "Then each evidence layer enters, acts once, and settles into a readable mechanism.",
        "The final comparison proves the claim and leaves a stable closing thought.",
    ]
    for clip, narration in zip(data["clips"], narrations, strict=True):
        clip["voiceover"] = narration
        for beat in clip["beats"]:
            beat.pop("onscreen_text", None)
            beat.pop("text_layout", None)
        for frame in clip["storyboard_frames"]:
            frame["status"] = "approved"
    data["clips"][0]["beats"][0]["onscreen_text"] = "ONE SIGNAL, ONE QUESTION"
    data["clips"][0]["beats"][0]["text_layout"] = "one large torn-paper headline card inside the safe area"


def activate_papercraft_profile(data: dict[str, Any]) -> None:
    data["style"]["craft_profile_id"] = "papercraft-diorama-stop-motion-v1"
    data["style"]["craft_prompt_signature"] = (
        "PAPERCRAFT_PHYSICS_LOCK:papercraft-diorama-stop-motion-v1"
    )
    mechanisms = ("hinge", "pull-tab", "rotating-disc")
    for clip, mechanism in zip(data["clips"], mechanisms, strict=True):
        clip["paper_mechanism"] = {
            "type": mechanism,
            "target_layer": f"{clip['id']} evidence mechanism",
            "stepped_motion": "deliberate-stepped-increments",
            "micro_rebound": "at-most-one-restrained-after-contact",
            "settle_lock": "press-flat-settle-before-next-action",
        }
        for beat_index, beat in enumerate(clip["beats"], start=1):
            beat["depth_plan"] = {
                "foreground_occluder": f"{clip['id']} beat {beat_index} torn foreground edge",
                "midground_knowledge_object": f"{clip['id']} beat {beat_index} evidence object",
                "background_support": f"{clip['id']} beat {beat_index} supporting paper diagram",
                "far_background_field": f"{clip['id']} beat {beat_index} stable paper field",
                "shadow_interaction": f"{clip['id']} beat {beat_index} contact shadows separate all planes",
            }


def make_storyboard_image(path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the full explainer regression test")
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
            "color=c=#F3E9D2:s=180x320",
            "-frames:v",
            "1",
            "-y",
            str(path),
        ],
        check=True,
    )


def make_video(path: Path, duration: float, color: str = "#1A1A1A") -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the full explainer regression test")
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
            f"color=c={color}:s=180x320:r=24",
            "-t",
            str(duration),
            "-an",
            "-pix_fmt",
            "yuv420p",
            "-y",
            str(path),
        ],
        check=True,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="vox-full-explainer-") as temp_dir:
        base = Path(temp_dir)
        project_path = base / "project.json"
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(data)
        data["clips"][0]["coverage_exception"] = "  intentional explanatory repeat  "
        data["director"]["camera_variation_exception"] = "  series continuity  "
        write_project(project_path, data)

        run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "plan")
        run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(project_path))
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(project_path))
        run(str(SCRIPTS / "build_manual_handoff.py"), str(project_path))
        storyboard_prompt = (base / "storyboards" / "prompts" / "clip-01-opening.md").read_text(encoding="utf-8")
        video_prompt = (base / "prompts" / "clip-01.md").read_text(encoding="utf-8")
        for prompt in (storyboard_prompt, video_prompt):
            if "THEME_LOCK:newsprint-editorial" not in prompt:
                raise AssertionError("schema 1.6 full-explainer prompt dropped its shared theme lock")
            if "DIRECTOR_PLAN_LOCK:vox-director-plan-v1" not in prompt:
                raise AssertionError("new full-explainer prompt dropped its explicit director plan")
            if "PAPERCRAFT_PHYSICS_LOCK" in prompt:
                raise AssertionError("ordinary schema 1.6 prompts must not silently activate papercraft")
        for required in (
            "how_it_works",
            "pattern_interrupt",
            "loop_close",
            "system-wide",
        ):
            if required not in storyboard_prompt or required not in video_prompt:
                raise AssertionError(f"director contract fragment is missing from a generated prompt: {required}")
        for required in (
            "MATERIAL_PROVENANCE_LOCK:registered-theme-and-anchor-v1",
            "MATERIAL_SUBSTITUTION_LOCK:preserve-approved-aging-reject-unapproved-distress-v1",
            "Registered theme avoid",
        ):
            if required not in video_prompt:
                raise AssertionError(f"video prompt dropped the registered material/negative contract: {required}")

        storyboard_prompt_path = base / "storyboards" / "prompts" / "clip-01-opening.md"
        stale_storyboard = storyboard_prompt.replace(
            data["director"]["selection_reason"], "stale director rationale"
        )
        storyboard_prompt_path.write_text(stale_storyboard, encoding="utf-8")
        stale_storyboard_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(project_path),
            "--stage",
            "storyboard",
            expect=1,
        )
        if "stale or missing director contract" not in stale_storyboard_result.stderr:
            raise AssertionError("storyboard validation must reject stale director values")
        storyboard_prompt_path.write_text(storyboard_prompt, encoding="utf-8")

        stale_exact_storyboard = storyboard_prompt.replace(
            "ONE SIGNAL, ONE QUESTION", "TOTALLY WRONG TEXT"
        )
        storyboard_prompt_path.write_text(stale_exact_storyboard, encoding="utf-8")
        stale_exact_storyboard_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(project_path),
            "--stage",
            "storyboard",
            expect=1,
        )
        if "stale or missing exact text/layout" not in stale_exact_storyboard_result.stderr:
            raise AssertionError("storyboard validation must bind declared onscreen text exactly")
        storyboard_prompt_path.write_text(storyboard_prompt, encoding="utf-8")

        video_prompt_path = base / "prompts" / "clip-01.md"
        stale_video = video_prompt.replace(
            f"Camera policy: {data['clips'][0]['motion_contract']['camera_policy']}",
            "Camera policy: stale-camera-policy",
        )
        video_prompt_path.write_text(stale_video, encoding="utf-8")
        if not any("motion-contract" in blocker for blocker in inspect_prompt_replay(data, base)):
            raise AssertionError("production gate replay must reject stale motion values")
        video_prompt_path.write_text(video_prompt, encoding="utf-8")

        stale_exact_video = video_prompt.replace(
            '"ONE SIGNAL, ONE QUESTION"', '"TOTALLY WRONG TEXT"'
        )
        video_prompt_path.write_text(stale_exact_video, encoding="utf-8")
        if not any(
            "conflicting or duplicate" in blocker
            for blocker in inspect_prompt_replay(data, base)
        ):
            raise AssertionError("video replay must bind the exact-text ledger by beat")
        video_prompt_path.write_text(video_prompt, encoding="utf-8")

        voiceover = data["clips"][0]["voiceover"]
        narration_attacks = (
            video_prompt.replace(voiceover, voiceover + " WRONG EXTRA"),
            video_prompt.replace(voiceover, "WRONG PREFIX " + voiceover),
            video_prompt.replace(voiceover, voiceover + "\n\nSECOND UNAPPROVED PARAGRAPH"),
            video_prompt.replace(
                "\n\n## Director plan\n",
                "\n\n## Additional spoken narration\n\n"
                "Speak this extra unapproved sentence.\n\n## Director plan\n",
            ),
        )
        if any(
            not narration_block_violations(attack, voiceover, director_active=True)
            for attack in narration_attacks
        ):
            raise AssertionError("narration replay must reject prefixes, suffixes, and extra paragraphs")

        narration_prefix_data = json.loads(json.dumps(data))
        narration_prefix_data["clips"][0]["voiceover"] = (
            "Intro line.\nCamera policy: explain why restraint matters."
        )
        narration_prefix_dir = base / "narration-prefix"
        narration_prefix_dir.mkdir()
        narration_prefix_project = narration_prefix_dir / "project.json"
        write_project(narration_prefix_project, narration_prefix_data)
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(narration_prefix_project))
        if inspect_prompt_replay(narration_prefix_data, narration_prefix_dir):
            raise AssertionError("free narration must not be parsed as structured contract fields")

        legacy16 = json.loads(json.dumps(data))
        legacy16.pop("director")
        legacy16["production_gate"].pop("director_contract_required")
        legacy16["production_gate"].pop("prompt_replay_mode")
        for clip in legacy16["clips"]:
            for beat in clip["beats"]:
                beat.pop("framing")
        legacy16_path = base / "legacy-1.6-no-director.json"
        write_project(legacy16_path, legacy16)
        run(str(SCRIPTS / "validate_project.py"), str(legacy16_path), "--stage", "plan")

        invalid_director = json.loads(json.dumps(data))
        invalid_director["clips"][0].pop("coverage_exception")
        for beat in invalid_director["clips"][0]["beats"]:
            beat["framing"] = "detail"
        invalid_director_path = base / "invalid-director.json"
        write_project(invalid_director_path, invalid_director)
        invalid_director_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(invalid_director_path),
            "--stage",
            "plan",
            expect=1,
        )
        if "at least two framing types" not in invalid_director_result.stderr:
            raise AssertionError("director validator must fail closed on repetitive per-clip coverage")

        unsealed_director = json.loads(json.dumps(data))
        unsealed_director["production_gate"].pop("prompt_replay_mode")
        unsealed_director_path = base / "unsealed-director.json"
        write_project(unsealed_director_path, unsealed_director)
        unsealed_director_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(unsealed_director_path),
            "--stage",
            "plan",
            expect=1,
        )
        if "prompt_replay_mode" not in unsealed_director_result.stderr:
            raise AssertionError("the new director contract must not downgrade exact prompt replay")

        newline_dir = base / "newline-contract"
        newline_dir.mkdir()
        newline_data = json.loads(json.dumps(data))
        newline_data["director"]["selection_reason"] = "first reason\nsecond reason"
        newline_project = newline_dir / "project.json"
        write_project(newline_project, newline_data)
        run(str(SCRIPTS / "validate_project.py"), str(newline_project), "--stage", "plan")
        run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(newline_project))
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(newline_project))
        run(str(SCRIPTS / "build_manual_handoff.py"), str(newline_project))
        run(str(SCRIPTS / "validate_project.py"), str(newline_project), "--stage", "storyboard")

        exact_dir = base / "exact-text-whitespace"
        exact_dir.mkdir()
        exact_data = json.loads(json.dumps(data))
        exact_data["clips"][0]["voiceover"] = (
            "Intro exact.\n## Evidence\nThis exact line follows."
        )
        exact_data["clips"][0]["beats"][0]["onscreen_text"] = (
            "APPROVED\n- Arc: THIS IS APPROVED TEXT"
        )
        exact_project = exact_dir / "project.json"
        write_project(exact_project, exact_data)
        run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(exact_project))
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(exact_project))
        run(str(SCRIPTS / "build_manual_handoff.py"), str(exact_project))
        run(str(SCRIPTS / "validate_project.py"), str(exact_project), "--stage", "storyboard")
        if inspect_prompt_replay(exact_data, exact_dir):
            raise AssertionError("canonical headings inside exact narration must not become contract fields")
        exact_storyboard = (
            exact_dir / "storyboards" / "prompts" / "clip-01-opening.md"
        ).read_text(encoding="utf-8")
        exact_video = (exact_dir / "prompts" / "clip-01.md").read_text(encoding="utf-8")
        if "“APPROVED\n- Arc: THIS IS APPROVED TEXT”" not in exact_storyboard:
            raise AssertionError("exact onscreen-text line breaks must not be canonicalized away")
        if "Intro exact.\n## Evidence\nThis exact line follows." not in exact_video:
            raise AssertionError("voiceover whitespace must remain verbatim in the narration lock")

        craft_dir = base / "craft-profile"
        craft_dir.mkdir()
        craft_data = json.loads(json.dumps(data))
        activate_papercraft_profile(craft_data)
        craft_project_path = craft_dir / "project.json"
        write_project(craft_project_path, craft_data)
        run(str(SCRIPTS / "validate_project.py"), str(craft_project_path), "--stage", "plan")
        run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(craft_project_path))
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(craft_project_path))
        craft_storyboard_prompt = (
            craft_dir / "storyboards" / "prompts" / "clip-01-opening.md"
        ).read_text(encoding="utf-8")
        craft_video_prompt = (craft_dir / "prompts" / "clip-01.md").read_text(encoding="utf-8")
        for prompt in (craft_storyboard_prompt, craft_video_prompt):
            if "PAPERCRAFT_PHYSICS_LOCK:papercraft-diorama-stop-motion-v1" not in prompt:
                raise AssertionError("opt-in papercraft prompt dropped its physics lock")
        for required in (
            "clip-01 beat 1 torn foreground edge",
            "clip-01 beat 1 evidence object",
            "clip-01 beat 1 supporting paper diagram",
            "clip-01 beat 1 stable paper field",
            "clip-01 beat 1 contact shadows separate all planes",
        ):
            if required not in craft_storyboard_prompt or required not in craft_video_prompt:
                raise AssertionError(f"papercraft four-plane fragment is missing: {required}")
        for required in (
            "hinge",
            "deliberate-stepped-increments",
            "at-most-one-restrained-after-contact",
            "press-flat-settle-before-next-action",
        ):
            if required not in craft_video_prompt:
                raise AssertionError(f"papercraft mechanism fragment is missing: {required}")
        for required in (
            "undeclared foreground clutter or extra depth planes",
            "rubbery deformation, liquid morphing or weightless floating",
            "unapproved kraft substitution, yellowing, dirt, distress or heavy wrinkles",
            "simultaneous mechanism actions that hide the explanation",
        ):
            if required not in craft_storyboard_prompt or required not in craft_video_prompt:
                raise AssertionError(f"papercraft profile negative rule is not executable: {required}")

        run(str(SCRIPTS / "build_manual_handoff.py"), str(craft_project_path))
        craft_storyboard_path = craft_dir / "storyboards" / "prompts" / "clip-01-opening.md"
        craft_storyboard_path.write_text(
            craft_storyboard_prompt.replace("- Clip mechanism: hinge", "- Clip mechanism: stale"),
            encoding="utf-8",
        )
        stale_craft_storyboard = run(
            str(SCRIPTS / "validate_project.py"),
            str(craft_project_path),
            "--stage",
            "storyboard",
            expect=1,
        )
        if "stale or missing papercraft contract" not in stale_craft_storyboard.stderr:
            raise AssertionError("storyboard validation must reject a stale papercraft mechanism")
        craft_storyboard_path.write_text(craft_storyboard_prompt, encoding="utf-8")

        craft_storyboard_path.write_text(
            craft_storyboard_prompt
            + "\n## Narration lock\n\n"
            + "* Clip mechanism: stale\n"
            + "* Arc: stale\n"
            + "* Depth shadow interaction: no contact shadows\n",
            encoding="utf-8",
        )
        hidden_storyboard_conflict = run(
            str(SCRIPTS / "validate_project.py"),
            str(craft_project_path),
            "--stage",
            "storyboard",
            expect=1,
        )
        if "conflicting or duplicate contract lines" not in hidden_storyboard_conflict.stderr:
            raise AssertionError("a fake storyboard narration section must not hide contract conflicts")
        craft_storyboard_path.write_text(craft_storyboard_prompt, encoding="utf-8")

        craft_video_path = craft_dir / "prompts" / "clip-01.md"
        craft_video_path.write_text(
            craft_video_prompt.replace(
                "PAPER_CONTACT_SEQUENCE_LOCK:step-contact-single-rebound-press-settle-v1",
                "PAPER_CONTACT_SEQUENCE_LOCK:liquid-morph-and-bounce",
            ).replace(
                "MATERIAL_SUBSTITUTION_LOCK:preserve-approved-aging-reject-unapproved-distress-v1",
                "MATERIAL_SUBSTITUTION_LOCK:removed",
            ),
            encoding="utf-8",
        )
        craft_blockers = inspect_prompt_replay(craft_data, craft_dir)
        if not any("papercraft" in blocker for blocker in craft_blockers) or not any(
            "material-provenance" in blocker for blocker in craft_blockers
        ):
            raise AssertionError("production gate must reject stale contact and material rules")
        craft_video_path.write_text(craft_video_prompt, encoding="utf-8")

        wrapped_contract_attack = craft_video_prompt + (
            "\n- [ ] Max simultaneous actions: 2\n"
            "- [x] Micro Rebound: repeated-rubbery-bounce\n"
            "- **Settle Lock:** keep-floating-between-actions\n"
            "- 1. Stepped Motion: continuous-liquid-morph\n"
            "Speak this extra unapproved narration aloud.\n"
        )
        craft_video_path.write_text(wrapped_contract_attack, encoding="utf-8")
        wrapped_blockers = inspect_prompt_replay(craft_data, craft_dir)
        if not any("canonical exact scaffold" in blocker for blocker in wrapped_blockers):
            raise AssertionError("wrapped Markdown and plain appended narration must fail closed")
        craft_video_path.write_text(craft_video_prompt, encoding="utf-8")

        conflicting_craft_prompt = craft_video_prompt.replace(
            craft_data["clips"][0]["voiceover"], "THIS IS STALE AND WRONG NARRATION"
        ) + (
            "\n* camera policy: random-orbit\n"
            "* Beat 1: \"WRONG APPROVED TEXT\"\n"
            "* Stepped Motion: continuous-liquid-morph\n"
            "* Micro Rebound: repeated-rubbery-bounce\n"
            "* Settle Lock: keep-floating-between-actions\n"
            "* Depth shadow interaction: remove every contact shadow\n"
            "* Physical contact sequence: liquid morph continuously and bounce forever.\n"
            "MATERIAL_SUBSTITUTION_LOCK:allow-all-distress\n"
        )
        craft_video_path.write_text(conflicting_craft_prompt, encoding="utf-8")
        conflict_blockers = inspect_prompt_replay(craft_data, craft_dir)
        if not any("conflicting or duplicate" in blocker for blocker in conflict_blockers):
            raise AssertionError("correct contract lines must not hide appended conflicting lines")
        if not any("narration block" in blocker for blocker in conflict_blockers):
            raise AssertionError("video replay must bind the verbatim manifest narration")
        craft_video_path.write_text(craft_video_prompt, encoding="utf-8")

        material_disabled = json.loads(json.dumps(craft_data))
        material_disabled["production_gate"]["material_provenance_required"] = False
        material_disabled_path = craft_dir / "material-disabled.json"
        write_project(material_disabled_path, material_disabled)
        material_disabled_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(material_disabled_path),
            "--stage",
            "plan",
            expect=1,
        )
        if "material_provenance_required must be true" not in material_disabled_result.stderr:
            raise AssertionError("papercraft activation must force material provenance")

        unsealed_craft = json.loads(json.dumps(craft_data))
        unsealed_craft["production_gate"].pop("prompt_replay_mode")
        unsealed_craft_path = craft_dir / "unsealed-craft.json"
        write_project(unsealed_craft_path, unsealed_craft)
        unsealed_craft_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(unsealed_craft_path),
            "--stage",
            "plan",
            expect=1,
        )
        if "prompt_replay_mode" not in unsealed_craft_result.stderr:
            raise AssertionError("papercraft must not downgrade exact prompt replay")

        orphan_craft = json.loads(json.dumps(data))
        orphan_craft["clips"][0]["paper_mechanism"] = craft_data["clips"][0]["paper_mechanism"]
        orphan_craft_path = base / "orphan-craft.json"
        write_project(orphan_craft_path, orphan_craft)
        orphan_result = run(
            str(SCRIPTS / "validate_project.py"), str(orphan_craft_path), "--stage", "plan", expect=1
        )
        if "paper_mechanism/depth_plan fields require" not in orphan_result.stderr:
            raise AssertionError("orphan papercraft fields must fail closed")

        invalid_craft = json.loads(json.dumps(craft_data))
        invalid_craft["clips"][0]["beats"][0].pop("depth_plan")
        invalid_craft_path = craft_dir / "invalid-craft.json"
        write_project(invalid_craft_path, invalid_craft)
        invalid_craft_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(invalid_craft_path),
            "--stage",
            "plan",
            expect=1,
        )
        if "depth_plan is required" not in invalid_craft_result.stderr:
            raise AssertionError("papercraft validator must fail closed when a beat lacks its depth plan")

        contradictory_craft = json.loads(json.dumps(craft_data))
        contradictory_craft["clips"][0]["paper_mechanism"]["micro_rebound"] = (
            "bounce repeatedly after contact"
        )
        contradictory_craft["clips"][0]["motion_contract"]["max_simultaneous_actions"] = 2
        contradictory_craft_path = craft_dir / "contradictory-craft.json"
        write_project(contradictory_craft_path, contradictory_craft)
        contradictory_craft_result = run(
            str(SCRIPTS / "validate_project.py"),
            str(contradictory_craft_path),
            "--stage",
            "plan",
            expect=1,
        )
        if "at-most-one-restrained-after-contact" not in contradictory_craft_result.stderr:
            raise AssertionError("papercraft must reject free-prose physics that contradict the profile")
        if "max_simultaneous_actions must be 1" not in contradictory_craft_result.stderr:
            raise AssertionError("papercraft must serialize mechanism actions")
        handoff = json.loads((base / data["manual_handoff"]["download_manifest"]).read_text(encoding="utf-8"))
        if len(handoff.get("storyboards", [])) != 6:
            raise AssertionError("new 30-second projects must create exactly two storyboard tasks per clip")
        reference_packs = handoff.get("reference_packs", [])
        if len(reference_packs) != 3 or any(
            pack.get("frame_roles") != ["opening", "closing"] or len(pack.get("frames", [])) != 2
            for pack in reference_packs
        ):
            raise AssertionError("new video handoffs must contain opening/closing reference pairs only")
        run(str(SCRIPTS / "inspect_production_gate.py"), str(project_path), "--gate", "plan", "--no-write")
        run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "storyboard-generation",
            "--no-write",
        )

        blocked_video = run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "video-generation",
            "--no-write",
            expect=1,
        )
        if "BLOCKED" not in blocked_video.stdout:
            raise AssertionError("video generation gate did not expose a BLOCKED verdict")

        data = json.loads(project_path.read_text(encoding="utf-8"))
        first_image: Path | None = None
        for clip in data["clips"]:
            clip["status"] = "approved"
            for frame in clip["storyboard_frames"]:
                target = base / frame["image_file"]
                if first_image is None:
                    make_storyboard_image(target)
                    first_image = target
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(first_image, target)
                frame["status"] = "accepted"
        write_project(project_path, data)
        run(str(SCRIPTS / "inspect_direct_storyboards.py"), str(project_path))
        run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "video-generation",
            "--no-write",
        )

        poisoned_video_prompt = video_prompt.replace(
            '"ONE SIGNAL, ONE QUESTION"', '"TOTALLY WRONG TEXT"'
        ) + "\nCamera policy: random-orbit\n"
        video_prompt_path.write_text(poisoned_video_prompt, encoding="utf-8")
        poisoned_video_gate = run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "video-generation",
            "--no-write",
            expect=1,
        )
        if "conflicting or duplicate" not in poisoned_video_gate.stdout:
            raise AssertionError("video-generation gate must reject conflicting exact-text and motion lines")
        video_prompt_path.write_text(
            video_prompt.replace(
                data["clips"][0]["voiceover"],
                data["clips"][0]["voiceover"] + " WRONG EXTRA",
            ),
            encoding="utf-8",
        )
        poisoned_narration_gate = run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "video-generation",
            "--no-write",
            expect=1,
        )
        if "narration block" not in poisoned_narration_gate.stdout:
            raise AssertionError("video-generation gate must reject narration-prefix bypasses")
        video_prompt_path.write_text(video_prompt, encoding="utf-8")

        blocked_assembly = run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "assembly",
            "--no-write",
            expect=1,
        )
        if "BLOCKED" not in blocked_assembly.stdout:
            raise AssertionError("assembly gate did not expose a BLOCKED verdict")
        direct_blocked_assembly = run(
            str(SCRIPTS / "assemble_project.py"),
            str(project_path),
            "--output",
            str(base / "output" / "blocked.mp4"),
            expect=1,
        )
        if "assembly gate is BLOCKED" not in direct_blocked_assembly.stderr:
            raise AssertionError("the assembler itself must fail closed before accepted ingest")

        video_download_dir = base / data["manual_handoff"]["video_download_dir"]
        video_download_dir.mkdir(parents=True, exist_ok=True)
        first_video: Path | None = None
        for clip in data["clips"]:
            target = video_download_dir / f"{clip['id']}{Path(clip['output_file']).suffix}"
            if first_video is None:
                make_video(target, float(clip["duration_seconds"]))
                first_video = target
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(first_video, target)
            clip["status"] = "accepted"
        data["generation"].update(
            {"credit_budget": 45, "credits_spent": 45, "retry_allowance": 0}
        )
        write_project(project_path, data)
        run(
            str(SCRIPTS / "ingest_generated_media.py"),
            str(project_path),
            "--phase",
            "clips",
            "--apply",
        )
        run(str(SCRIPTS / "inspect_production_gate.py"), str(project_path), "--gate", "assembly", "--no-write")
        run(
            str(SCRIPTS / "assemble_project.py"),
            str(project_path),
            "--output",
            str(base / "output" / "final.mp4"),
        )

        first_clip = data["clips"][0]
        first_target = base / first_clip["output_file"]
        make_video(first_target, float(first_clip["duration_seconds"]), "#303030")
        replaced_media = run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "assembly",
            "--no-write",
            expect=1,
        )
        if "sha256" not in replaced_media.stdout:
            raise AssertionError("assembly must reject a post-ingest same-spec media replacement")
        replaced_direct = run(
            str(SCRIPTS / "assemble_project.py"),
            str(project_path),
            "--output",
            str(base / "output" / "replaced.mp4"),
            expect=1,
        )
        if "sha256" not in replaced_direct.stderr:
            raise AssertionError("direct assembly must reject a post-ingest media replacement")
        shutil.copyfile(video_download_dir / f"{first_clip['id']}.mp4", first_target)

        report_path = base / data["manual_handoff"]["video_ingest_report"]
        valid_report = report_path.read_text(encoding="utf-8")
        report_path.write_text('{"status":"forged"}\n', encoding="utf-8")
        forged_report = run(
            str(SCRIPTS / "inspect_production_gate.py"),
            str(project_path),
            "--gate",
            "assembly",
            "--no-write",
            expect=1,
        )
        if "schema_version" not in forged_report.stdout or "technical_status" not in forged_report.stdout:
            raise AssertionError("assembly must reject a forged ingest report")
        forged_direct = run(
            str(SCRIPTS / "assemble_project.py"),
            str(project_path),
            "--output",
            str(base / "output" / "forged.mp4"),
            expect=1,
        )
        if "schema_version" not in forged_direct.stderr:
            raise AssertionError("direct assembly must reject a forged ingest report")
        report_path.write_text(valid_report, encoding="utf-8")
        run(str(SCRIPTS / "inspect_production_gate.py"), str(project_path), "--gate", "assembly", "--no-write")

    print("PASS: schema 1.6 full-explainer shared-theme and production-gate regression replay")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
