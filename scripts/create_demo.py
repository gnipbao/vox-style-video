#!/usr/bin/env python3
"""Create a zero-network, no-generation planning demo in a new external directory."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from release_support import ROOT, new_destination


def demo_project() -> dict:
    data = json.loads((ROOT / "assets/project-flow-template.json").read_text(encoding="utf-8"))
    brief = json.loads((ROOT / "examples/full-explainer-brief.json").read_text(encoding="utf-8"))
    data["project"].update(slug="three-boxes-demo", title=brief["title"], language="zh-CN")
    data["creative"].update({key: brief[key] for key in ("audience", "single_claim", "evidence", "cta")})
    data["director"]["selection_reason"] = brief["director_reason"]
    data["style"].update(
        theme_selection_reason=brief["theme_selection_reason"],
        topic_motifs=["three paper boxes", "deep-red information card", "mustard dot", "two directional arrows"],
        topic_avoid=["unrelated data claims", "decorative imagery that obscures the three-box relationship"],
    )
    # Proposed counts only, not user approval or a quote from a provider.
    data["generation"].update(credit_budget=1, credits_per_generation=0, credits_spent=0, retry_allowance=0)
    data["storyboard"].update(credit_budget=6, credits_spent=0, retry_allowance=0, text_language="zh-CN")
    for clip, content in zip(data["clips"], brief["clips"], strict=True):
        clip["voiceover"] = content["voiceover"]
        clip["status"] = "planned"
        clip["motion_contract"].update(
            opening_state=content["opening_state"], closing_state=content["closing_state"]
        )
        for index, (beat, scene) in enumerate(zip(clip["beats"], content["beats"], strict=True)):
            beat.pop("onscreen_text", None)
            beat.pop("text_layout", None)
            beat.update(scene)
            beat["motion"].update(
                layer_group=f"{clip['id']}-layer-{index + 1}",
                entry="上一层保持固定，仅当前纸片沿既定单轴进入。",
                action=scene["visual"],
                settle="纸片接触后压平并固定，再允许下一层动作。",
            )
        for frame in clip["storyboard_frames"]:
            frame["status"] = "planned"
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New directory outside the Skill")
    args = parser.parse_args()
    output = None
    try:
        output = new_destination(args.output)
        data = demo_project()
        output.mkdir(parents=True, exist_ok=False)
        manifest = output / "project.json"
        manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        for script, extra in (
            ("scaffold_storyboard_prompts.py", []),
            ("scaffold_video_prompts.py", []),
            ("build_manual_handoff.py", []),
            ("validate_project.py", ["--stage", "plan"]),
            ("inspect_production_gate.py", ["--gate", "plan"]),
        ):
            result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / script), str(manifest), *extra],
                                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
            if result.returncode:
                raise ValueError(f"{script} failed:\n{result.stdout}\n{result.stderr}")
            print(result.stdout.strip())
        print(f"Demo created: {output}\nOpen handoff/storyboard-script.md. No images/videos generated or approved.")
        print("Video price is unconfirmed (0). No generation budget is authorized by this demo.")
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if output and output.exists():
            print(f"Demo output retained for inspection: {output}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
