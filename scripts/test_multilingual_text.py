#!/usr/bin/env python3
"""Regression test for adaptive Chinese, English, and bilingual storyboard typography."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from test_full_explainer_workflow import SCRIPTS, TEMPLATE, fill_fixture, run, write_project
from text_policy import DECLARED_TEXT_PRECEDENCE_LOCK


CASES: dict[str, Any] = {
    "zh-CN": "重写旅行",
    "en-US": "REDEFINING TRAVEL",
    "zh-CN+en-US": {"zh-CN": "重写旅行", "en-US": "REDEFINING TRAVEL"},
}


def fill_text(data: dict[str, Any], language: str, value: Any) -> None:
    data["storyboard"]["text_mode"] = "adaptive-integrated"
    data["storyboard"]["text_language"] = language
    for clip in data["clips"]:
        for beat in clip["beats"]:
            beat.pop("onscreen_text", None)
            beat.pop("text_layout", None)
        for beat in (clip["beats"][0], clip["beats"][-1]):
            beat["onscreen_text"] = value
            beat["text_layout"] = "one large torn-paper headline card inside the safe area"


def first_paths(base: Path, data: dict[str, Any]) -> tuple[Path, Path]:
    clip = data["clips"][0]
    return base / clip["storyboard_frames"][0]["prompt_file"], base / clip["prompt_file"]


def main() -> int:
    for language, value in CASES.items():
        with tempfile.TemporaryDirectory(prefix=f"vox-text-{language.replace('+', '-')}-") as temp_dir:
            base = Path(temp_dir)
            project_path = base / "project.json"
            data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
            fill_fixture(data)
            fill_text(data, language, value)
            write_project(project_path, data)

            run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(project_path))
            run(str(SCRIPTS / "scaffold_video_prompts.py"), str(project_path))
            run(str(SCRIPTS / "build_manual_handoff.py"), str(project_path))
            run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "storyboard")

            storyboard_prompt_path, video_prompt_path = first_paths(base, data)
            storyboard_prompt = storyboard_prompt_path.read_text(encoding="utf-8")
            video_prompt = video_prompt_path.read_text(encoding="utf-8")
            if f"TEXT_FIDELITY_LOCK:{language}" not in storyboard_prompt:
                raise AssertionError(f"missing storyboard text lock for {language}")
            if f"TEXT_PRESERVATION_LOCK:{language}" not in video_prompt:
                raise AssertionError(f"missing video text lock for {language}")
            if DECLARED_TEXT_PRECEDENCE_LOCK not in storyboard_prompt or DECLARED_TEXT_PRECEDENCE_LOCK not in video_prompt:
                raise AssertionError(f"missing theme/text precedence lock for {language}")
            if language == "zh-CN+en-US" and ("重写旅行" not in storyboard_prompt or "REDEFINING TRAVEL" not in storyboard_prompt):
                raise AssertionError("bilingual prompt did not preserve both paired strings")

    for project_language, value, resolved in (
        ("zh-CN", "看见机制", "zh-CN"),
        ("en-US", "SEE THE MECHANISM", "en-US"),
    ):
        with tempfile.TemporaryDirectory(prefix=f"vox-text-auto-{resolved}-") as temp_dir:
            base = Path(temp_dir)
            project_path = base / "project.json"
            data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
            fill_fixture(data)
            data["project"]["language"] = project_language
            fill_text(data, "auto", value)
            write_project(project_path, data)
            run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(project_path))
            run(str(SCRIPTS / "scaffold_video_prompts.py"), str(project_path))
            storyboard_prompt_path, video_prompt_path = first_paths(base, data)
            storyboard_prompt = storyboard_prompt_path.read_text(encoding="utf-8")
            video_prompt = video_prompt_path.read_text(encoding="utf-8")
            if f"TEXT_LANGUAGE_RESOLVED:{resolved}" not in storyboard_prompt:
                raise AssertionError(f"auto language did not resolve storyboard text to {resolved}")
            if f"TEXT_PRESERVATION_LOCK:{resolved}" not in video_prompt:
                raise AssertionError(f"auto language did not resolve video text to {resolved}")

    with tempfile.TemporaryDirectory(prefix="vox-text-adaptive-sparse-") as temp_dir:
        base = Path(temp_dir)
        project_path = base / "project.json"
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(data)
        for clip in data["clips"]:
            for beat in clip["beats"]:
                beat.pop("onscreen_text", None)
                beat.pop("text_layout", None)
        first_beat = data["clips"][0]["beats"][0]
        first_beat["onscreen_text"] = "ONE USEFUL LABEL"
        first_beat["text_layout"] = "one bold editorial card inside the safe area"
        write_project(project_path, data)
        run(str(SCRIPTS / "scaffold_storyboard_prompts.py"), str(project_path))
        run(str(SCRIPTS / "scaffold_video_prompts.py"), str(project_path))
        run(str(SCRIPTS / "build_manual_handoff.py"), str(project_path))
        run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "storyboard")
        second_frame_prompt = base / data["clips"][0]["storyboard_frames"][1]["prompt_file"]
        visual_only_video = base / data["clips"][1]["prompt_file"]
        if "TEXT_POLICY_LOCK:visual-only-beat" not in second_frame_prompt.read_text(encoding="utf-8"):
            raise AssertionError("adaptive visual-only beat did not receive a no-invent-text lock")
        if "TEXT_POLICY_LOCK:visual-only-clip" not in visual_only_video.read_text(encoding="utf-8"):
            raise AssertionError("adaptive visual-only clip did not receive a no-invent-text lock")

    with tempfile.TemporaryDirectory(prefix="vox-text-invalid-empty-adaptive-") as temp_dir:
        project_path = Path(temp_dir) / "project.json"
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(data)
        for clip in data["clips"]:
            for beat in clip["beats"]:
                beat.pop("onscreen_text", None)
                beat.pop("text_layout", None)
        write_project(project_path, data)
        failed = run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "plan", expect=1)
        if "do not use it as a global no-text mode" not in failed.stdout + failed.stderr:
            raise AssertionError("validator did not reject an all-no-text adaptive project")

    with tempfile.TemporaryDirectory(prefix="vox-text-invalid-bilingual-") as temp_dir:
        project_path = Path(temp_dir) / "project.json"
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(data)
        fill_text(data, "zh-CN+en-US", {"zh-CN": ["重写旅行"], "en-US": ["REDEFINING", "TRAVEL"]})
        write_project(project_path, data)
        failed = run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "plan", expect=1)
        if "same number of paired" not in failed.stdout + failed.stderr:
            raise AssertionError("validator did not reject mismatched bilingual pairs")

    with tempfile.TemporaryDirectory(prefix="vox-text-invalid-middle-") as temp_dir:
        project_path = Path(temp_dir) / "project.json"
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        fill_fixture(data)
        middle = data["clips"][0]["beats"][1]
        middle["onscreen_text"] = "UNGENERATED MIDDLE TEXT"
        middle["text_layout"] = "one headline card"
        write_project(project_path, data)
        failed = run(str(SCRIPTS / "validate_project.py"), str(project_path), "--stage", "plan", expect=1)
        if "cannot contain onscreen_text in first-last mode" not in failed.stdout + failed.stderr:
            raise AssertionError("validator did not reject integrated text on an ungenerated middle beat")

    print("PASS: adaptive Chinese, English, bilingual, auto-language, and visual-only text contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
