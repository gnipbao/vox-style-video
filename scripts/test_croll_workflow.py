#!/usr/bin/env python3
"""Replay portrait/product C-roll locks, gates, QA and silent assembly."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "assets" / "croll-project-template.json"
VALIDATOR = ROOT / "scripts" / "validate_croll_project.py"
SCAFFOLDER = ROOT / "scripts" / "scaffold_croll_handoff.py"
ANCHOR_REVIEWER = ROOT / "scripts" / "review_croll_anchor.py"
CLIP_REVIEWER = ROOT / "scripts" / "review_clip.py"
ASSEMBLER = ROOT / "scripts" / "assemble_croll_project.py"
THEMER = ROOT / "scripts" / "apply_theme_preset.py"
RISKY_MOTION = ("snap zoom", "quick zoom", "slam", "whip-pan", "whip pan", "sudden punch-in")


def run(*args: str, expect: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(list(args), capture_output=True, text=True)
    if result.returncode != expect:
        raise AssertionError(
            f"unexpected exit {result.returncode}, expected {expect}: {' '.join(args)}\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    return result


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise AssertionError(f"required test dependency not found: {name}")
    return path


def write_manifest(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_image(ffmpeg: str, path: Path, color: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    run(
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color}:s=270x480",
        "-frames:v",
        "1",
        "-y",
        str(path),
    )


def make_video(ffmpeg: str, path: Path, duration: float, color: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    run(
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color}:s=270x480:r=24",
        "-t",
        str(duration),
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-y",
        str(path),
    )


def main() -> int:
    ffmpeg = require_tool("ffmpeg")
    ffprobe = require_tool("ffprobe")
    with tempfile.TemporaryDirectory(prefix="vox-croll-test-") as temp:
        project_dir = Path(temp)
        anchor = project_dir / "portrait.png"
        make_image(ffmpeg, anchor, "#E6D3B1")
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        data["project"].update(
            {
                "slug": "portrait-croll-test",
                "title": "Portrait C-roll lock test",
                "anchor_photo": str(anchor),
                "total_duration_seconds": 4,
                "rights_confirmed": True,
            }
        )
        data["generation"]["keyframe"].update(
            {
                "route": "manual-ui",
                "provider": "fixture-manual-image-editor",
                "model": "fixture-edit-model",
                "ui_selection_confirmed": True,
                "budget": 4,
                "cost_per_generation": 1,
                "retry_allowance": 2,
            }
        )
        data["generation"]["video"].update(
            {"budget": 4, "cost_per_generation": 1, "retry_allowance": 2, "max_shot_duration_seconds": 2}
        )
        data["subject"].update(
            {
                "description": "Authorized portrait fixture",
                "identity_or_product_name": "Fixture person",
                "wardrobe_lock": "cream sweater and charcoal trousers",
            }
        )
        for index, shot in enumerate(data["shots"], start=1):
            shot.update(
                {
                    "duration_seconds": 2,
                    "narration_context": f"Fixture narration {index}",
                    "visual_goal": f"One readable portrait relationship {index}",
                    "subject_action": "Only the neck-down paper-doll arm changes pose",
                    "background_action": "One blank evidence card slides on one axis and settles",
                    "post_text": [{"text": f"确定文字 {index}", "start_seconds": 0.5, "end_seconds": 1.8}],
                    "approvals": {"plan": "approved", "keyframe": "planned", "video": "planned"},
                }
            )
        manifest = project_dir / "croll-project.json"
        write_manifest(manifest, data)

        invalid_route = json.loads(json.dumps(data))
        invalid_route["generation"]["keyframe"].update(
            {"provider": "built-in-imagegen", "model": "gpt-image-2"}
        )
        invalid_manifest = project_dir / "invalid-direct-croll.json"
        write_manifest(invalid_manifest, invalid_route)
        rejected = run(sys.executable, str(VALIDATOR), str(invalid_manifest), "--stage", "plan", expect=1)
        if "must not use built-in-imagegen" not in rejected.stderr:
            raise AssertionError("C-roll validator did not reject the contradictory direct keyframe route")

        invalid_theme = json.loads(json.dumps(data))
        invalid_theme["style"]["theme_prompt_signature"] = "THEME_LOCK:gilded-deco"
        invalid_theme_manifest = project_dir / "invalid-theme-croll.json"
        write_manifest(invalid_theme_manifest, invalid_theme)
        scaffold_rejected = run(
            sys.executable,
            str(SCAFFOLDER),
            str(invalid_theme_manifest),
            "--gate",
            "1",
            expect=1,
        )
        if "validation failed before scaffolding" not in scaffold_rejected.stderr.lower():
            raise AssertionError("C-roll scaffold did not validate the embedded theme before writing outputs")

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "plan")
        run(sys.executable, str(SCAFFOLDER), str(manifest), "--gate", "1")
        plan = (project_dir / "croll" / "shot-plan.md").read_text(encoding="utf-8")
        if "关键帧基础调用：2" not in plan or "确定文字 1" not in plan:
            raise AssertionError("C-roll Gate 1 must expose both stage counts and deterministic post text")

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "keyframe")
        run(sys.executable, str(SCAFFOLDER), str(manifest), "--gate", "2")
        key_jobs = json.loads((project_dir / "croll" / "keyframe-edit-jobs.json").read_text(encoding="utf-8"))
        if (
            len(key_jobs["jobs"]) != 2
            or not key_jobs["manual_submission_required"]
            or key_jobs.get("route") != "manual-ui"
            or not key_jobs.get("ui_selection_confirmed")
        ):
            raise AssertionError("C-roll Gate 2 must contain only explicit manual keyframe jobs")

        for shot in data["shots"]:
            prompt = (project_dir / shot["artifacts"]["keyframe_prompt"]).read_text(encoding="utf-8")
            for lock in (
                "VOX_CORE_LOCK:vox-editorial-core-v1",
                "THEME_LOCK:newsprint-editorial",
                "CROLL_ANCHOR_LOCK:portrait-photo-anchor-v1",
            ):
                if lock not in prompt:
                    raise AssertionError(f"portrait C-roll keyframe prompt is missing {lock}")
            if "Post typography reference only" not in prompt or "Typography policy:" in prompt:
                raise AssertionError("C-roll keyframe prompt has a conflicting generated-text typography instruction")
            keyframe = project_dir / shot["artifacts"]["keyframe_image"]
            shutil.copy2(anchor, keyframe)
            review = project_dir / shot["artifacts"]["keyframe_review_sheet"]
            run(sys.executable, str(ANCHOR_REVIEWER), str(anchor), str(keyframe), str(review))
            shot["approvals"]["keyframe"] = "accepted"
        write_manifest(manifest, data)

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "video")
        run(sys.executable, str(SCAFFOLDER), str(manifest), "--gate", "3")
        video_jobs = json.loads((project_dir / "croll" / "video-jobs.json").read_text(encoding="utf-8"))
        if len(video_jobs["jobs"]) != 2 or video_jobs["generated_audio_policy"] != "discard":
            raise AssertionError("C-roll Gate 3 must preserve silent manual jobs")
        for index, shot in enumerate(data["shots"], start=1):
            prompt = (project_dir / shot["artifacts"]["video_prompt"]).read_text(encoding="utf-8")
            for lock in (
                "VOX_CORE_LOCK:vox-editorial-core-v1",
                "THEME_LOCK:newsprint-editorial",
                "CROLL_ANCHOR_LOCK:portrait-photo-anchor-v1",
                "CROLL_FREEZE_LOCK:portrait-photo-anchor-v1",
                "MOTION_CONTRACT_LOCK:vox-paper-motion-v1",
            ):
                if lock not in prompt:
                    raise AssertionError(f"portrait C-roll video prompt is missing {lock}")
            lowered = prompt.lower()
            if any(term in lowered for term in RISKY_MOTION):
                raise AssertionError("portrait C-roll prompt contains risky motion language")
            downloaded = project_dir / shot["artifacts"]["downloaded_video"]
            make_video(ffmpeg, downloaded, 2, "#7A2F2A" if index == 1 else "#D2A637")
            review = project_dir / shot["artifacts"]["video_review_sheet"]
            run(sys.executable, str(CLIP_REVIEWER), str(downloaded), str(review), "--frames", "3")
            shot["approvals"]["video"] = "accepted"
        write_manifest(manifest, data)

        themed = project_dir / "portrait-gilded.json"
        run(
            sys.executable,
            str(THEMER),
            str(manifest),
            "--theme",
            "gilded-deco",
            "--output",
            str(themed),
        )
        if json.loads(themed.read_text(encoding="utf-8"))["style"]["theme_id"] != "gilded-deco":
            raise AssertionError("shared theme applicator did not update C-roll")

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "deliver")
        run(sys.executable, str(ASSEMBLER), str(manifest))
        final_video = project_dir / "croll" / "output" / "final.mp4"
        probe = run(
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height:format=duration",
            "-of",
            "json",
            str(final_video),
        )
        payload = json.loads(probe.stdout)
        video = next(stream for stream in payload["streams"] if stream["codec_type"] == "video")
        if (video.get("width"), video.get("height")) != (1080, 1920):
            raise AssertionError("C-roll output does not match target resolution")
        if any(stream["codec_type"] == "audio" for stream in payload["streams"]):
            raise AssertionError("C-roll output must be silent")

        product_dir = project_dir / "product"
        product_dir.mkdir()
        product_anchor = product_dir / "product.png"
        make_image(ffmpeg, product_anchor, "#C4A05A")
        product = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        product["project"].update(
            {
                "slug": "product-croll-test",
                "title": "Product C-roll label test",
                "subject_type": "product",
                "anchor_photo": str(product_anchor),
                "total_duration_seconds": 2,
                "rights_confirmed": True,
            }
        )
        product["generation"]["keyframe"].update({"budget": 2, "cost_per_generation": 1})
        product["generation"]["keyframe"].update(
            {
                "route": "manual-ui",
                "provider": "fixture-manual-image-editor",
                "model": "fixture-edit-model",
                "ui_selection_confirmed": True,
            }
        )
        product["generation"]["video"].update(
            {"budget": 2, "cost_per_generation": 1, "max_shot_duration_seconds": 2}
        )
        product["subject"].update(
            {
                "description": "Transparent perfume bottle with champagne cap",
                "identity_or_product_name": "ATELIER NO.7 bottle",
                "wardrobe_lock": "",
                "label_lock": ["ATELIER NO.7"],
                "no_readable_label_confirmed": False,
                "protected_attributes": ["shape", "proportions", "materials", "reflections", "label glyphs"],
                "allowed_motion": "frozen-sticker-gentle-settle-only",
                "anchor_lock_id": "product-photo-anchor-v1",
                "anchor_prompt_signature": "CROLL_ANCHOR_LOCK:product-photo-anchor-v1",
                "freeze_prompt_signature": "CROLL_FREEZE_LOCK:product-photo-anchor-v1",
            }
        )
        product["shots"] = [product["shots"][0]]
        product["shots"][0].update(
            {
                "duration_seconds": 2,
                "narration_context": "A product material proof point",
                "visual_goal": "The unchanged bottle remains centered while a material card enters",
                "subject_action": "Keep the product frozen",
                "background_action": "One foil card slides slowly and settles",
                "post_text": [],
                "approvals": {"plan": "approved", "keyframe": "planned", "video": "planned"},
            }
        )
        product_manifest = product_dir / "croll-project.json"
        write_manifest(product_manifest, product)
        run(sys.executable, str(VALIDATOR), str(product_manifest), "--stage", "keyframe")
        run(sys.executable, str(SCAFFOLDER), str(product_manifest), "--gate", "2")
        product_prompt = (product_dir / "croll" / "c01" / "keyframe-prompt.md").read_text(encoding="utf-8")
        for token in ("CROLL_ANCHOR_LOCK:product-photo-anchor-v1", "ATELIER NO.7", "every visible label glyph"):
            if token not in product_prompt:
                raise AssertionError(f"product C-roll keyframe prompt is missing {token}")

    print("C-roll portrait/product workflow fixture replay passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
