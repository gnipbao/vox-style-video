#!/usr/bin/env python3
"""Validate a manual-guided A-roll talking-head restyle project."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from theme_presets import verify_embedded_theme


RATIO_RESOLUTIONS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "3:4": (1080, 1440),
}
PLAN_STATUSES = {"planned", "approved", "revision-needed"}
VIDEO_STATUSES = {"planned", "revision-needed", "accepted"}
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PLACEHOLDERS = ("replace with", "untitled", "/absolute/path/to")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to aroll-project.json")
    parser.add_argument("--stage", choices=("plan", "handoff", "assemble"), default="plan")
    return parser.parse_args()


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def has_placeholder(value: Any) -> bool:
    if isinstance(value, str):
        lowered = value.lower()
        return any(marker in lowered for marker in PLACEHOLDERS)
    if isinstance(value, list):
        return any(has_placeholder(item) for item in value)
    return False


def safe_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    path = Path(value)
    return not path.is_absolute() and ".." not in path.parts


def resolve_project_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"A-roll project does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("A-roll project root must be an object")
    return value


def probe_media(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("required tool not found: ffprobe")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise ValueError(f"ffprobe failed for {path}: {result.stderr.strip()}")
    payload = json.loads(result.stdout)
    streams = payload.get("streams", [])
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if not video:
        raise ValueError("source_video has no video stream")
    duration = payload.get("format", {}).get("duration") or video.get("duration")
    if duration is None:
        raise ValueError("source_video duration is unavailable")
    return {
        "duration_seconds": float(duration),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "audio_present": audio is not None,
    }


def main() -> int:
    args = parse_args()
    manifest_path = args.project.expanduser().resolve()
    base = manifest_path.parent
    errors: list[str] = []
    warnings: list[str] = []

    try:
        data = read_object(manifest_path)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if data.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")
    for field in ("project", "generation", "audio", "style", "text", "handoff", "segments"):
        if field not in data:
            errors.append(f"missing root field: {field}")

    project = data.get("project")
    generation = data.get("generation")
    audio = data.get("audio")
    style = data.get("style")
    text_policy = data.get("text")
    handoff = data.get("handoff")
    segments = data.get("segments")
    for label, value in (
        ("project", project),
        ("generation", generation),
        ("audio", audio),
        ("style", style),
        ("text", text_policy),
        ("handoff", handoff),
    ):
        if not isinstance(value, dict):
            errors.append(f"{label} must be an object")
    if not isinstance(segments, list) or not segments:
        errors.append("segments must be a non-empty array")
        segments = []

    source_path: Path | None = None
    source_probe: dict[str, Any] | None = None
    ratio = None
    if isinstance(project, dict):
        slug = project.get("slug")
        if not isinstance(slug, str) or not SAFE_ID.fullmatch(slug):
            errors.append("project.slug must use lowercase letters, numbers and hyphens")
        for field in ("title", "language", "source_video"):
            if not isinstance(project.get(field), str) or not project[field].strip():
                errors.append(f"project.{field} must be a non-empty string")
        if project.get("mode") != "a-roll":
            errors.append("project.mode must be 'a-roll'")
        ratio = project.get("aspect_ratio")
        if ratio not in RATIO_RESOLUTIONS:
            errors.append(f"project.aspect_ratio must be one of {sorted(RATIO_RESOLUTIONS)}")
        resolution = project.get("target_resolution")
        if not isinstance(resolution, dict):
            errors.append("project.target_resolution must be an object")
        elif ratio in RATIO_RESOLUTIONS:
            actual = (resolution.get("width"), resolution.get("height"))
            if actual != RATIO_RESOLUTIONS[ratio]:
                expected = RATIO_RESOLUTIONS[ratio]
                errors.append(f"project.target_resolution must be {expected[0]}x{expected[1]} for {ratio}")
        fps = project.get("fps")
        if not isinstance(fps, int) or isinstance(fps, bool) or not 1 <= fps <= 120:
            errors.append("project.fps must be an integer between 1 and 120")
        if not isinstance(project.get("rights_confirmed"), bool):
            errors.append("project.rights_confirmed must be a boolean")
        elif not project["rights_confirmed"]:
            message = "project.rights_confirmed must be true before preparing source uploads"
            (errors if args.stage in {"handoff", "assemble"} else warnings).append(message)
        if not isinstance(project.get("aspect_reframe_confirmed"), bool):
            errors.append("project.aspect_reframe_confirmed must be a boolean")
        source_value = project.get("source_video")
        if isinstance(source_value, str) and source_value.strip():
            source_path = resolve_project_path(base, source_value)
            if not source_path.is_file():
                errors.append(f"project.source_video does not exist: {source_path}")
            else:
                try:
                    source_probe = probe_media(source_path)
                except (ValueError, json.JSONDecodeError) as exc:
                    errors.append(str(exc))
                if source_probe:
                    if not source_probe["audio_present"]:
                        errors.append("project.source_video must contain audio for restore-source-audio")
                    if ratio in RATIO_RESOLUTIONS and source_probe["width"] and source_probe["height"]:
                        expected_ratio = RATIO_RESOLUTIONS[ratio][0] / RATIO_RESOLUTIONS[ratio][1]
                        actual_ratio = source_probe["width"] / source_probe["height"]
                        if not math.isclose(actual_ratio, expected_ratio, rel_tol=0.025):
                            message = (
                                f"source ratio {source_probe['width']}:{source_probe['height']} differs from {ratio}; "
                                "set project.aspect_reframe_confirmed true after approval"
                            )
                            if project.get("aspect_reframe_confirmed"):
                                warnings.append(message + " (confirmed)")
                            else:
                                (errors if args.stage in {"handoff", "assemble"} else warnings).append(message)
        if has_placeholder(project.get("title")):
            warnings.append("project.title still looks like a template placeholder")

    maximum_duration = 0.0
    if isinstance(generation, dict):
        if generation.get("mode") != "manual-guided":
            errors.append("generation.mode must be 'manual-guided'")
        if generation.get("browser_automation") != "disabled":
            errors.append("generation.browser_automation must be 'disabled'")
        for field in ("provider", "model", "budget_unit"):
            if not isinstance(generation.get(field), str) or not generation[field].strip():
                errors.append(f"generation.{field} must be a non-empty string")
        for field in ("budget", "spent", "cost_per_generation"):
            value = generation.get(field)
            if not is_number(value) or float(value) < 0:
                errors.append(f"generation.{field} must be a finite non-negative number")
        retries = generation.get("retry_allowance")
        if not isinstance(retries, int) or isinstance(retries, bool) or retries < 0:
            errors.append("generation.retry_allowance must be a non-negative integer")
        maximum_duration = generation.get("max_segment_duration_seconds")
        if not is_number(maximum_duration) or not 1 <= float(maximum_duration) <= 10:
            errors.append("generation.max_segment_duration_seconds must be between 1 and 10")
            maximum_duration = 10.0
        else:
            maximum_duration = float(maximum_duration)
        if is_number(generation.get("spent")) and is_number(generation.get("budget")):
            if float(generation["spent"]) > float(generation["budget"]):
                errors.append("generation.spent cannot exceed generation.budget")

    if isinstance(audio, dict):
        if audio.get("policy") != "restore-source-audio":
            errors.append("audio.policy must be 'restore-source-audio'")
        if audio.get("generated_audio") != "discard":
            errors.append("audio.generated_audio must be 'discard'")
        if audio.get("codec") != "aac":
            errors.append("audio.codec must be 'aac'")

    if isinstance(style, dict):
        if style.get("base_prompt_signature") != "VOX_CORE_LOCK:vox-editorial-core-v1":
            errors.append("style.base_prompt_signature must preserve the Vox core lock")
        if style.get("presenter_lock_id") != "photographic-paper-cutout-v1":
            errors.append("style.presenter_lock_id must be 'photographic-paper-cutout-v1'")
        if style.get("presenter_prompt_signature") != "PRESENTER_LOCK:photographic-paper-cutout-v1":
            errors.append("style.presenter_prompt_signature does not match the presenter lock")
        for field in ("visual_identity",):
            if not isinstance(style.get(field), str) or not style[field].strip():
                errors.append(f"style.{field} must be a non-empty string")
        for field in ("protected_regions", "negative_prompt"):
            values = style.get(field)
            if not isinstance(values, list) or not values or not all(isinstance(item, str) and item.strip() for item in values):
                errors.append(f"style.{field} must be a non-empty string array")
        if ratio in RATIO_RESOLUTIONS:
            errors.extend(verify_embedded_theme(style, "a-roll", str(ratio)))

    if isinstance(text_policy, dict):
        if text_policy.get("mode") != "post-deterministic":
            errors.append("text.mode must be 'post-deterministic'")
        if not isinstance(text_policy.get("language"), str) or not text_policy["language"].strip():
            errors.append("text.language must be a non-empty string")

    if isinstance(handoff, dict):
        required_paths = (
            "root",
            "segment_plan",
            "jobs",
            "video_generation_guide",
            "qa_report",
            "download_dir",
            "normalized_dir",
            "output_video",
        )
        for field in required_paths:
            if not safe_relative_path(handoff.get(field)):
                errors.append(f"handoff.{field} must be a safe project-relative path")
        if safe_relative_path(handoff.get("root")):
            root = Path(handoff["root"])
            for field in required_paths[1:]:
                value = handoff.get(field)
                if safe_relative_path(value) and not Path(value).is_relative_to(root):
                    errors.append(f"handoff.{field} must stay under handoff.root")

    plan_approved = 0
    video_accepted = 0
    ids: set[str] = set()
    previous_end = -1.0
    for index, segment in enumerate(segments):
        label = f"segments[{index}]"
        if not isinstance(segment, dict):
            errors.append(f"{label} must be an object")
            continue
        segment_id = segment.get("id")
        if not isinstance(segment_id, str) or not SAFE_ID.fullmatch(segment_id):
            errors.append(f"{label}.id must use lowercase letters, numbers and hyphens")
        elif segment_id in ids:
            errors.append(f"duplicate segment id: {segment_id}")
        else:
            ids.add(segment_id)
            label = segment_id
        start = segment.get("start_seconds")
        end = segment.get("end_seconds")
        duration = 0.0
        if not is_number(start) or not is_number(end) or not 0 <= float(start) < float(end):
            errors.append(f"{label} must have finite 0 <= start_seconds < end_seconds")
        else:
            start = float(start)
            end = float(end)
            duration = end - start
            if start < previous_end - 0.001:
                errors.append(f"{label} overlaps or is out of chronological order")
            previous_end = end
            if duration > maximum_duration + 0.001:
                errors.append(f"{label} duration {duration:g}s exceeds the declared safe maximum {maximum_duration:g}s")
            if duration > 10.0:
                errors.append(f"{label} duration exceeds the universal 10-second ceiling")
            if source_probe and end > source_probe["duration_seconds"] + 0.05:
                errors.append(f"{label}.end_seconds exceeds the source duration")
        transcript = segment.get("transcript")
        if not isinstance(transcript, str) or not transcript.strip():
            errors.append(f"{label}.transcript must be a non-empty string")
        elif has_placeholder(transcript):
            warnings.append(f"{label}.transcript still looks like a template placeholder")
        content_beats = segment.get("content_beats")
        if not isinstance(content_beats, list) or not all(isinstance(item, str) and item.strip() for item in content_beats):
            errors.append(f"{label}.content_beats must be a string array")
        elif has_placeholder(content_beats):
            warnings.append(f"{label}.content_beats still look like template placeholders")
        overlays = segment.get("post_text")
        if not isinstance(overlays, list):
            errors.append(f"{label}.post_text must be an array")
        else:
            for overlay_index, overlay in enumerate(overlays):
                overlay_label = f"{label}.post_text[{overlay_index}]"
                if not isinstance(overlay, dict):
                    errors.append(f"{overlay_label} must be an object")
                    continue
                overlay_text = overlay.get("text")
                overlay_start = overlay.get("start_seconds")
                overlay_end = overlay.get("end_seconds")
                if not isinstance(overlay_text, str) or not overlay_text.strip():
                    errors.append(f"{overlay_label}.text must be a non-empty string")
                if not is_number(overlay_start) or not is_number(overlay_end) or not 0 <= float(overlay_start) < float(overlay_end) <= duration:
                    errors.append(f"{overlay_label} timing must fit inside the segment")
        approvals = segment.get("approvals")
        if not isinstance(approvals, dict):
            errors.append(f"{label}.approvals must be an object")
            approvals = {}
        plan_status = approvals.get("plan")
        video_status = approvals.get("video")
        if plan_status not in PLAN_STATUSES:
            errors.append(f"{label}.approvals.plan has an invalid status")
        if video_status not in VIDEO_STATUSES:
            errors.append(f"{label}.approvals.video has an invalid status")
        if video_status == "accepted" and plan_status != "approved":
            errors.append(f"{label} cannot accept video before plan approval")
        plan_approved += plan_status == "approved"
        video_accepted += video_status == "accepted"
        artifacts = segment.get("artifacts")
        artifact_fields = ("source_segment", "video_prompt", "downloaded_video", "review_sheet", "normalized_clip")
        if not isinstance(artifacts, dict):
            errors.append(f"{label}.artifacts must be an object")
            continue
        for field in artifact_fields:
            if not safe_relative_path(artifacts.get(field)):
                errors.append(f"{label}.artifacts.{field} must be a safe project-relative path")
        if isinstance(handoff, dict) and safe_relative_path(handoff.get("root")):
            root = Path(handoff["root"])
            for field in artifact_fields:
                value = artifacts.get(field)
                if safe_relative_path(value) and not Path(value).is_relative_to(root):
                    errors.append(f"{label}.artifacts.{field} must stay under handoff.root")
        if args.stage == "assemble" and video_status == "accepted":
            for field in ("source_segment", "downloaded_video", "review_sheet"):
                value = artifacts.get(field)
                if safe_relative_path(value) and not (base / value).is_file():
                    errors.append(f"{label}.artifacts.{field} does not exist: {base / value}")

    if args.stage in {"handoff", "assemble"} and plan_approved == 0:
        errors.append("handoff requires at least one plan-approved segment")
    if args.stage == "assemble" and video_accepted != len(segments):
        errors.append("assembly requires every segment video to be accepted")
    if args.stage in {"handoff", "assemble"} and isinstance(generation, dict):
        cost = generation.get("cost_per_generation")
        budget = generation.get("budget")
        spent = generation.get("spent")
        if not is_number(cost) or float(cost) <= 0:
            errors.append("handoff requires a positive generation.cost_per_generation confirmed from the visible UI")
        elif is_number(budget) and is_number(spent):
            minimum = plan_approved * float(cost)
            if float(budget) - float(spent) < minimum:
                errors.append(f"remaining generation budget cannot cover {plan_approved} approved base generation(s)")

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "passed",
                "stage": args.stage,
                "segments": len(segments),
                "plan_approved": plan_approved,
                "video_accepted": video_accepted,
                "source": str(source_path) if source_path else None,
                "source_duration_seconds": round(source_probe["duration_seconds"], 3) if source_probe else None,
                "warnings": len(warnings),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
