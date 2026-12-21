#!/usr/bin/env python3
"""Replay the conditional 3:4 full-explainer inspect, ingest, and assembly path."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from delivery_profiles import DELIVERY_PROFILES, EXPECTED_RATIOS, ORIENTATION_RATIOS
from test_full_explainer_workflow import SCRIPTS, TEMPLATE, fill_fixture, run, write_project


def make_visual(path: Path, *, video: bool = False) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the delivery-profile regression test")
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=#D9C8A8:s=180x240:r=24",
    ]
    if video:
        command.extend(["-t", "10", "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"])
    else:
        command.extend(["-frames:v", "1"])
    command.extend(["-y", str(path)])
    subprocess.run(command, check=True)


def main() -> int:
    expected = {"9:16", "16:9", "1:1", "3:4"}
    if set(DELIVERY_PROFILES) != expected or set(EXPECTED_RATIOS) != expected:
        raise AssertionError("full-explainer delivery profiles must contain exactly four ratios")
    if ORIENTATION_RATIOS.get("portrait") != "3:4":
        raise AssertionError("portrait orientation must resolve to 3:4")

    with tempfile.TemporaryDirectory(prefix="vox-delivery-3x4-") as temp_dir:
        base = Path(temp_dir)
        project_path = base / "project.json"
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(data)
        data["project"].update(
            {
                "slug": "portrait-delivery-regression",
                "orientation": "portrait",
                "aspect_ratio": "3:4",
                "target_resolution": {"width": 360, "height": 480},
                "target_duration_seconds": 10,
            }
        )
        data["clips"] = data["clips"][:1]
        clip = data["clips"][0]
        clip["status"] = "approved"
        write_project(project_path, data)
        run(
            str(SCRIPTS / "apply_theme_preset.py"),
            str(project_path),
            "--theme",
            "newsprint-editorial",
            "--output",
            str(project_path),
            "--overwrite",
        )
        data = json.loads(project_path.read_text(encoding="utf-8"))
        clip = data["clips"][0]

        run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "plan")
        run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(project_path))
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(project_path))
        run(str(SCRIPTS / "build_manual_handoff.py"), str(project_path))

        for frame in clip["storyboard_frames"]:
            make_visual(base / frame["image_file"])
            frame["status"] = "accepted"
        write_project(project_path, data)
        run(str(SCRIPTS / "inspect_direct_storyboards.py"), str(project_path))
        run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "generate")

        downloads = base / data["manual_handoff"]["video_download_dir"]
        make_visual(downloads / f"{clip['id']}.mp4", video=True)
        run(str(SCRIPTS / "ingest_generated_media.py"), str(project_path), "--phase", "clips")
        run(str(SCRIPTS / "ingest_generated_media.py"), str(project_path), "--phase", "clips", "--apply")
        clip["status"] = "accepted"
        write_project(project_path, data)
        assembled = run(str(SCRIPTS / "assemble_project.py"), str(project_path))
        payload = json.loads(assembled.stdout)
        if (payload.get("width"), payload.get("height")) != (360, 480):
            raise AssertionError("3:4 full-explainer assembly did not preserve the declared portrait profile")

    print("PASS: 3:4 full-explainer validation, storyboard inspection, ingest, and assembly")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
