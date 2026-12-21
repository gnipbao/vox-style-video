#!/usr/bin/env python3
"""Replay the A-roll plan, handoff, three-frame QA and source-audio assembly contract."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "assets" / "aroll-project-template.json"
VALIDATOR = ROOT / "scripts" / "validate_aroll_project.py"
SCAFFOLDER = ROOT / "scripts" / "scaffold_aroll_handoff.py"
ASSEMBLER = ROOT / "scripts" / "assemble_aroll_project.py"
REVIEWER = ROOT / "scripts" / "review_clip.py"
THEMER = ROOT / "scripts" / "apply_theme_preset.py"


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


def main() -> int:
    ffmpeg = require_tool("ffmpeg")
    ffprobe = require_tool("ffprobe")
    with tempfile.TemporaryDirectory(prefix="vox-aroll-test-") as temp:
        project_dir = Path(temp)
        source = project_dir / "source.mp4"
        run(
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=270x480:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            "-y",
            str(source),
        )

        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        data["project"].update(
            {
                "slug": "aroll-test",
                "title": "A-roll identity-lock test",
                "source_video": str(source),
                "fps": 24,
                "rights_confirmed": True,
            }
        )
        data["generation"].update(
            {
                "budget": 30,
                "cost_per_generation": 15,
                "retry_allowance": 1,
                "max_segment_duration_seconds": 2,
            }
        )
        data["segments"] = [
            {
                "id": "a01",
                "start_seconds": 0,
                "end_seconds": 2,
                "transcript": "原人物与原始表演保持不变。",
                "content_beats": ["两张新闻纸证据卡在人物身后依次落位"],
                "post_text": [{"text": "身份锁定", "start_seconds": 0.5, "end_seconds": 1.8}],
                "approvals": {"plan": "approved", "video": "planned"},
                "artifacts": {
                    "source_segment": "aroll/a01/source.mp4",
                    "video_prompt": "aroll/a01/video-prompt.md",
                    "downloaded_video": "aroll/downloads/a01.mp4",
                    "review_sheet": "aroll/a01/review-first-middle-last.png",
                    "normalized_clip": "aroll/normalized/a01.mp4",
                },
            }
        ]
        manifest = project_dir / "aroll-project.json"
        write_manifest(manifest, data)

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "plan")
        run(sys.executable, str(SCAFFOLDER), str(manifest), "--gate", "1")
        plan = (project_dir / "aroll" / "segment-plan.md").read_text(encoding="utf-8")
        if "计划基础视频调用：1" not in plan or "身份锁定" not in plan:
            raise AssertionError("Gate 1 must expose base call count and deterministic post text")

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "handoff")
        run(sys.executable, str(SCAFFOLDER), str(manifest), "--gate", "2")
        source_segment = project_dir / "aroll" / "a01" / "source.mp4"
        prompt_path = project_dir / "aroll" / "a01" / "video-prompt.md"
        if not source_segment.is_file() or not prompt_path.is_file():
            raise AssertionError("Gate 2 must cut the approved source segment and write its prompt")
        prompt = prompt_path.read_text(encoding="utf-8")
        for lock in (
            "VOX_CORE_LOCK:vox-editorial-core-v1",
            "THEME_LOCK:newsprint-editorial",
            "PRESENTER_LOCK:photographic-paper-cutout-v1",
        ):
            if lock not in prompt:
                raise AssertionError(f"A-roll prompt is missing {lock}")
        for risky in ("snap zoom", "quick zoom", "slam", "whip-pan", "whip pan", "sudden punch-in"):
            if risky in prompt.lower():
                raise AssertionError(f"A-roll prompt contains risky motion language: {risky}")
        jobs = json.loads((project_dir / "aroll" / "video-edit-jobs.json").read_text(encoding="utf-8"))
        if [job["id"] for job in jobs["jobs"]] != ["a01"] or not jobs["manual_submission_required"]:
            raise AssertionError("A-roll handoff must contain only approved manual jobs")

        themed = project_dir / "aroll-punk.json"
        run(
            sys.executable,
            str(THEMER),
            str(manifest),
            "--theme",
            "punk-zine",
            "--output",
            str(themed),
        )
        themed_data = json.loads(themed.read_text(encoding="utf-8"))
        if themed_data["style"]["theme_prompt_signature"] != "THEME_LOCK:punk-zine":
            raise AssertionError("shared theme applicator did not update the A-roll theme lock")

        downloaded = project_dir / "aroll" / "downloads" / "a01.mp4"
        downloaded.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_segment, downloaded)
        review = project_dir / "aroll" / "a01" / "review-first-middle-last.png"
        run(sys.executable, str(REVIEWER), str(downloaded), str(review), "--frames", "3")
        data["segments"][0]["approvals"]["video"] = "accepted"
        write_manifest(manifest, data)

        run(sys.executable, str(VALIDATOR), str(manifest), "--stage", "assemble")
        run(sys.executable, str(ASSEMBLER), str(manifest))
        final_video = project_dir / "aroll" / "output" / "final.mp4"
        if not final_video.is_file():
            raise AssertionError("A-roll assembler did not produce the final video")
        probe = run(
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height",
            "-of",
            "json",
            str(final_video),
        )
        payload = json.loads(probe.stdout)
        streams = payload["streams"]
        video = next(stream for stream in streams if stream["codec_type"] == "video")
        if (video.get("width"), video.get("height")) != (1080, 1920):
            raise AssertionError("A-roll output does not match the target resolution")
        if not any(stream["codec_type"] == "audio" for stream in streams):
            raise AssertionError("A-roll output must contain restored source audio")

    print("A-roll workflow fixture replay passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
