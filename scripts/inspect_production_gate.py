#!/usr/bin/env python3
"""Emit a PASS/BLOCKED production-gate report for a schema 1.5/1.6 explainer."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from production_profiles import (
    CANONICAL_PROMPT_REPLAY_MODE,
    CRAFT_LOCK,
    DIRECTOR_LOCK,
    MOTION_LOCK,
    craft_profile_active,
    director_contract_active,
)
from scaffold_video_prompts import render_prompt as render_video_prompt
from prompt_contracts import (
    conflicting_contract_lines,
    craft_video_lines,
    director_video_lines,
    material_video_lines,
    mask_video_narration_for_contract_scan,
    missing_exact_lines,
    motion_video_lines,
    narration_block_violations,
    video_replay_contract_lines,
    video_beat_lines,
)

GATE_TO_VALIDATOR_STAGE = {
    "plan": "plan",
    "storyboard-generation": "storyboard",
    "video-generation": "generate",
    "assembly": "assemble",
}
PLACEHOLDER_MARKERS = ("replace with", "untitled", "unset-topic-style")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to project.json")
    parser.add_argument("--gate", choices=tuple(GATE_TO_VALIDATOR_STAGE), default="plan")
    parser.add_argument("--output-dir", type=Path, help="Override the default <project>/handoff report directory")
    parser.add_argument("--no-write", action="store_true", help="Print the result without writing report files")
    return parser.parse_args()


def load_project(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"project file does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("project root must be an object")
    return value


def resolve_project_path(base: Path, value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    rel = Path(value)
    if rel.is_absolute() or ".." in rel.parts:
        return None
    return (base / rel).resolve()


def collect_placeholder_paths(value: Any, path: str = "project") -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        lowered = value.lower()
        if any(marker in lowered for marker in PLACEHOLDER_MARKERS):
            found.append(path)
    elif isinstance(value, dict):
        for key, child in value.items():
            found.extend(collect_placeholder_paths(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(collect_placeholder_paths(child, f"{path}[{index}]"))
    return found


def run_validator(project_path: Path, gate: str) -> tuple[bool, list[str], list[str]]:
    validator = Path(__file__).with_name("validate_project.py")
    result = subprocess.run(
        [sys.executable, str(validator), str(project_path), "--stage", GATE_TO_VALIDATOR_STAGE[gate]],
        capture_output=True,
        text=True,
    )
    output_lines = [line.strip() for line in (result.stdout + "\n" + result.stderr).splitlines() if line.strip()]
    errors = [line.removeprefix("ERROR: ") for line in output_lines if line.startswith("ERROR:")]
    warnings = [line.removeprefix("WARNING: ") for line in output_lines if line.startswith("WARNING:")]
    if result.returncode and not errors:
        errors.append("validator failed: " + " | ".join(output_lines[-4:]))
    return result.returncode == 0, errors, warnings


def inspect_prompt_replay(data: dict[str, Any], base: Path) -> list[str]:
    blockers: list[str] = []
    director_active = director_contract_active(data)
    director = data.get("director") if director_active else {}
    style = data.get("style")
    craft_active = craft_profile_active(style) if isinstance(style, dict) else False
    material_provenance_active = (
        isinstance(data.get("production_gate"), dict)
        and data["production_gate"].get("material_provenance_required") is True
    )
    canonical_exact = (
        isinstance(data.get("production_gate"), dict)
        and data["production_gate"].get("prompt_replay_mode")
        == CANONICAL_PROMPT_REPLAY_MODE
    )
    for clip_index, clip in enumerate(data.get("clips", [])):
        if not isinstance(clip, dict):
            continue
        clip_id = clip.get("id", f"clips[{clip_index}]")
        prompt_path = resolve_project_path(base, clip.get("prompt_file"))
        if prompt_path is None or not prompt_path.is_file():
            blockers.append(f"{clip_id}: video prompt is missing")
            continue
        prompt = prompt_path.read_text(encoding="utf-8")
        if canonical_exact:
            try:
                expected_prompt = render_video_prompt(data, clip, clip_index)
            except (KeyError, TypeError, ValueError) as exc:
                blockers.append(f"{clip_id}: canonical video prompt cannot be rendered: {exc}")
            else:
                if prompt != expected_prompt:
                    blockers.append(
                        f"{clip_id}: video prompt differs from the canonical exact scaffold; "
                        "update the manifest and regenerate it"
                    )
        if MOTION_LOCK not in prompt:
            blockers.append(f"{clip_id}: video prompt is missing {MOTION_LOCK}")
        motion_contract = clip.get("motion_contract")
        if isinstance(motion_contract, dict):
            missing = missing_exact_lines(prompt, motion_video_lines(motion_contract))
            if missing:
                blockers.append(
                    f"{clip_id}: video prompt has {len(missing)} stale or missing motion-contract line(s)"
                )
        if director_active:
            if DIRECTOR_LOCK not in prompt:
                blockers.append(f"{clip_id}: video prompt is missing {DIRECTOR_LOCK}")
            if isinstance(director, dict):
                missing = missing_exact_lines(prompt, director_video_lines(director, clip))
                if missing:
                    blockers.append(
                        f"{clip_id}: video prompt has {len(missing)} stale or missing director-plan line(s)"
                    )
        if craft_active:
            if CRAFT_LOCK not in prompt:
                blockers.append(f"{clip_id}: video prompt is missing {CRAFT_LOCK}")
            paper_mechanism = clip.get("paper_mechanism")
            if isinstance(paper_mechanism, dict):
                missing = missing_exact_lines(prompt, craft_video_lines(paper_mechanism))
                if missing:
                    blockers.append(
                        f"{clip_id}: video prompt has {len(missing)} stale or missing papercraft line(s)"
                    )
        if material_provenance_active and isinstance(style, dict):
            missing = missing_exact_lines(prompt, material_video_lines(style))
            if missing:
                blockers.append(
                    f"{clip_id}: video prompt has {len(missing)} stale or missing material-provenance line(s)"
                )
        for beat_index, beat in enumerate(clip.get("beats", [])):
            if not isinstance(beat, dict):
                continue
            try:
                required_lines = video_beat_lines(
                    beat,
                    director_active=director_active,
                    craft_active=craft_active,
                )
            except (KeyError, TypeError, ValueError):
                blockers.append(f"{clip_id} beat {beat_index + 1}: contract is malformed")
                continue
            missing = missing_exact_lines(prompt, required_lines)
            if missing:
                blockers.append(
                    f"{clip_id} beat {beat_index + 1}: prompt replay has {len(missing)} stale or missing line(s)"
                )
        try:
            conflicts = conflicting_contract_lines(
                mask_video_narration_for_contract_scan(prompt, clip.get("voiceover")),
                video_replay_contract_lines(data, clip),
            )
        except (KeyError, TypeError, ValueError):
            conflicts = []
        if conflicts:
            blockers.append(
                f"{clip_id}: video prompt contains {len(conflicts)} conflicting or duplicate contract group(s)"
            )
        narration_issues = narration_block_violations(
            prompt,
            clip.get("voiceover"),
            director_active=director_active,
        )
        if narration_issues:
            blockers.append(
                f"{clip_id}: video prompt has a stale, missing, or duplicate narration block"
            )
    return blockers


def positive_cost(mapping: Any) -> bool:
    if not isinstance(mapping, dict):
        return False
    value = mapping.get("credits_per_generation")
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Production Gate — {report['gate']}",
        "",
        f"**Verdict: {report['verdict']}**",
        "",
        f"Project: `{report['project']}`  ",
        f"Schema: `{report['schema_version']}`  ",
        f"Checked: `{report['checked_at']}`",
        "",
        "## Checks",
        "",
    ]
    lines.extend(f"- {item}" for item in report["checks"])
    lines.extend(["", "## Blockers", ""])
    lines.extend(f"- {item}" for item in report["blockers"] or ["None"])
    lines.extend(["", "## Warnings", ""])
    lines.extend(f"- {item}" for item in report["warnings"] or ["None"])
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    try:
        data = load_project(project_path)
    except ValueError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1

    base = project_path.parent
    blockers: list[str] = []
    warnings: list[str] = []
    checks: list[str] = []

    if data.get("schema_version") not in {"1.5", "1.6"}:
        blockers.append("production gates require schema_version '1.5' or '1.6'; older manifests remain valid but do not claim this gate")
    else:
        checks.append(f"schema {data.get('schema_version')} motion and production-gate contract is active")

    validator_ok, validator_errors, validator_warnings = run_validator(project_path, args.gate)
    blockers.extend(validator_errors)
    warnings.extend(validator_warnings)
    checks.append(f"validator stage {GATE_TO_VALIDATOR_STAGE[args.gate]}: {'PASS' if validator_ok else 'BLOCKED'}")

    placeholder_paths = collect_placeholder_paths(data)
    if placeholder_paths:
        blockers.append("unresolved placeholders: " + ", ".join(placeholder_paths[:8]))
        if len(placeholder_paths) > 8:
            blockers.append(f"{len(placeholder_paths) - 8} additional placeholder field(s) remain")
    else:
        checks.append("creative, style, narration, and project identity contain no template placeholders")

    if args.gate in {"storyboard-generation", "video-generation", "assembly"}:
        storyboard = data.get("storyboard")
        if isinstance(storyboard, dict) and storyboard.get("provider") == "built-in-imagegen":
            if storyboard.get("model") == "gpt-image-2":
                checks.append("storyboard route is locked to direct built-in gpt-image-2 generation")
            else:
                blockers.append("direct storyboard generation requires storyboard.model='gpt-image-2'")
        else:
            warnings.append("legacy manual Image 2 storyboard route is active; no storyboard price gate is enforced")

    if args.gate in {"video-generation", "assembly"}:
        if not positive_cost(data.get("generation")):
            blockers.append("generation.credits_per_generation must be confirmed as a visible positive cost before generation")
        else:
            checks.append("video per-generation cost is visible and positive")
        replay_blockers = inspect_prompt_replay(data, base)
        blockers.extend(replay_blockers)
        if not replay_blockers:
            checks.append("all video prompts replay the per-beat motion contract")

    if args.gate == "video-generation":
        frames = [frame for clip in data.get("clips", []) if isinstance(clip, dict) for frame in clip.get("storyboard_frames", []) if isinstance(frame, dict)]
        if frames and all(frame.get("status") == "accepted" for frame in frames):
            checks.append("all storyboard frames are accepted")
    if args.gate == "assembly":
        clips = [clip for clip in data.get("clips", []) if isinstance(clip, dict)]
        if clips and all(clip.get("status") == "accepted" for clip in clips):
            checks.append("all generated clips are accepted")

    blockers = list(dict.fromkeys(blockers))
    warnings = list(dict.fromkeys(warnings))
    verdict = "PASS" if not blockers else "BLOCKED"
    report = {
        "gate_version": "vox-production-gate-v1",
        "gate": args.gate,
        "verdict": verdict,
        "project": str(project_path),
        "schema_version": data.get("schema_version"),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "blockers": blockers,
        "warnings": warnings,
    }

    if not args.no_write:
        output_dir = args.output_dir.expanduser().resolve() if args.output_dir else base / "handoff"
        output_dir.mkdir(parents=True, exist_ok=True)
        stem = f"production-gate-{args.gate}"
        json_path = output_dir / f"{stem}.json"
        md_path = output_dir / f"{stem}.md"
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(render_markdown(report), encoding="utf-8")
        print(f"REPORT_JSON: {json_path}")
        print(f"REPORT_MD: {md_path}")

    print(f"{verdict}: production gate '{args.gate}'")
    for blocker in blockers:
        print(f"BLOCKER: {blocker}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
