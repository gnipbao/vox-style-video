#!/usr/bin/env python3
"""Validate a manual-guided C-roll anchored portrait or product project."""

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
KEYFRAME_STATUSES = {"planned", "revision-needed", "accepted"}
VIDEO_STATUSES = {"planned", "revision-needed", "accepted"}
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PLACEHOLDERS = ("replace with", "untitled", "/absolute/path/to")
UNSELECTED_GENERATION_VALUES = {"unselected", "unset", "unknown", "tbd"}
SUBJECT_LOCKS = {
    "portrait": {
        "id": "portrait-photo-anchor-v1",
        "anchor": "CROLL_ANCHOR_LOCK:portrait-photo-anchor-v1",
        "freeze": "CROLL_FREEZE_LOCK:portrait-photo-anchor-v1",
        "motion": "neck-down-paper-doll-only",
    },
    "product": {
        "id": "product-photo-anchor-v1",
        "anchor": "CROLL_ANCHOR_LOCK:product-photo-anchor-v1",
        "freeze": "CROLL_FREEZE_LOCK:product-photo-anchor-v1",
        "motion": "frozen-sticker-gentle-settle-only",
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to croll-project.json")
    parser.add_argument("--stage", choices=("plan", "keyframe", "video", "deliver"), default="plan")
    return parser.parse_args()


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def has_placeholder(value: Any) -> bool:
    if isinstance(value, str):
        return any(marker in value.lower() for marker in PLACEHOLDERS)
    if isinstance(value, list):
        return any(has_placeholder(item) for item in value)
    return False


def safe_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    path = Path(value)
    return not path.is_absolute() and ".." not in path.parts


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"C-roll project does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("C-roll project root must be an object")
    return value


def probe_image(path: Path) -> tuple[int, int]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("required tool not found: ffprobe")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise ValueError(f"ffprobe failed for anchor_photo: {result.stderr.strip()}")
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise ValueError("project.anchor_photo has no visual stream")
    width = streams[0].get("width")
    height = streams[0].get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError("project.anchor_photo has invalid dimensions")
    return width, height


def validate_budget(
    block: Any,
    label: str,
    errors: list[str],
) -> tuple[float, float, float, int]:
    if not isinstance(block, dict):
        errors.append(f"generation.{label} must be an object")
        return 0.0, 0.0, 0.0, 0
    for field in ("provider", "model", "budget_unit"):
        if not isinstance(block.get(field), str) or not block[field].strip():
            errors.append(f"generation.{label}.{field} must be a non-empty string")
    values: dict[str, float] = {}
    for field in ("budget", "spent", "cost_per_generation"):
        value = block.get(field)
        if not is_number(value) or float(value) < 0:
            errors.append(f"generation.{label}.{field} must be a finite non-negative number")
            values[field] = 0.0
        else:
            values[field] = float(value)
    retries = block.get("retry_allowance")
    if not isinstance(retries, int) or isinstance(retries, bool) or retries < 0:
        errors.append(f"generation.{label}.retry_allowance must be a non-negative integer")
        retries = 0
    if values["spent"] > values["budget"]:
        errors.append(f"generation.{label}.spent cannot exceed its budget")
    return values["budget"], values["spent"], values["cost_per_generation"], retries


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
    for field in ("project", "generation", "subject", "style", "text", "handoff", "shots"):
        if field not in data:
            errors.append(f"missing root field: {field}")

    project = data.get("project")
    generation = data.get("generation")
    subject = data.get("subject")
    style = data.get("style")
    text_policy = data.get("text")
    handoff = data.get("handoff")
    shots = data.get("shots")
    for label, value in (
        ("project", project),
        ("generation", generation),
        ("subject", subject),
        ("style", style),
        ("text", text_policy),
        ("handoff", handoff),
    ):
        if not isinstance(value, dict):
            errors.append(f"{label} must be an object")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty array")
        shots = []

    ratio = None
    subject_type = None
    if isinstance(project, dict):
        slug = project.get("slug")
        if not isinstance(slug, str) or not SAFE_ID.fullmatch(slug):
            errors.append("project.slug must use lowercase letters, numbers and hyphens")
        for field in ("title", "language", "anchor_photo"):
            if not isinstance(project.get(field), str) or not project[field].strip():
                errors.append(f"project.{field} must be a non-empty string")
        if project.get("mode") != "c-roll":
            errors.append("project.mode must be 'c-roll'")
        subject_type = project.get("subject_type")
        if subject_type not in SUBJECT_LOCKS:
            errors.append("project.subject_type must be 'portrait' or 'product'")
        ratio = project.get("aspect_ratio")
        if ratio not in RATIO_RESOLUTIONS:
            errors.append(f"project.aspect_ratio must be one of {sorted(RATIO_RESOLUTIONS)}")
        resolution = project.get("target_resolution")
        if not isinstance(resolution, dict):
            errors.append("project.target_resolution must be an object")
        elif ratio in RATIO_RESOLUTIONS:
            actual = (resolution.get("width"), resolution.get("height"))
            expected = RATIO_RESOLUTIONS[ratio]
            if actual != expected:
                errors.append(f"project.target_resolution must be {expected[0]}x{expected[1]} for {ratio}")
        fps = project.get("fps")
        if not isinstance(fps, int) or isinstance(fps, bool) or not 1 <= fps <= 120:
            errors.append("project.fps must be an integer between 1 and 120")
        total_duration = project.get("total_duration_seconds")
        if not is_number(total_duration) or not 0 < float(total_duration) <= 60:
            errors.append("project.total_duration_seconds must be greater than 0 and at most 60")
        if not isinstance(project.get("rights_confirmed"), bool):
            errors.append("project.rights_confirmed must be a boolean")
        elif not project["rights_confirmed"]:
            message = "project.rights_confirmed must be true before keyframe editing"
            (errors if args.stage in {"keyframe", "video", "deliver"} else warnings).append(message)
        anchor = project.get("anchor_photo")
        if isinstance(anchor, str) and anchor.strip():
            anchor_path = resolve_path(base, anchor)
            if not anchor_path.is_file():
                errors.append(f"project.anchor_photo does not exist: {anchor_path}")
            else:
                try:
                    probe_image(anchor_path)
                except (ValueError, json.JSONDecodeError) as exc:
                    errors.append(str(exc))
        if has_placeholder(project.get("title")):
            warnings.append("project.title still looks like a template placeholder")

    key_budget = key_spent = key_cost = 0.0
    key_retries = 0
    video_budget = video_spent = video_cost = 0.0
    video_retries = 0
    max_duration = 10.0
    if isinstance(generation, dict):
        if generation.get("mode") != "manual-guided":
            errors.append("generation.mode must be 'manual-guided'")
        if generation.get("browser_automation") != "disabled":
            errors.append("generation.browser_automation must be 'disabled'")
        key_budget, key_spent, key_cost, key_retries = validate_budget(
            generation.get("keyframe"), "keyframe", errors
        )
        keyframe_block = generation.get("keyframe")
        if isinstance(keyframe_block, dict):
            if keyframe_block.get("route") != "manual-ui":
                errors.append("generation.keyframe.route must be 'manual-ui'")
            if keyframe_block.get("provider") == "built-in-imagegen":
                errors.append(
                    "generation.keyframe.provider must not use built-in-imagegen; C-roll keyframes are manual-ui jobs"
                )
            confirmed = keyframe_block.get("ui_selection_confirmed")
            if not isinstance(confirmed, bool):
                errors.append("generation.keyframe.ui_selection_confirmed must be a boolean")
            provider = str(keyframe_block.get("provider", "")).strip().lower()
            model = str(keyframe_block.get("model", "")).strip().lower()
            if args.stage in {"keyframe", "video", "deliver"}:
                if confirmed is not True:
                    errors.append(
                        "generation.keyframe.ui_selection_confirmed must be true before C-roll keyframe work"
                    )
                if provider in UNSELECTED_GENERATION_VALUES or model in UNSELECTED_GENERATION_VALUES:
                    errors.append(
                        "generation.keyframe.provider and model must match the user's current visible UI before keyframe work"
                    )
            elif confirmed is not True:
                warnings.append(
                    "select the current manual image-edit UI/provider and model before C-roll keyframe work"
                )
        video_budget, video_spent, video_cost, video_retries = validate_budget(
            generation.get("video"), "video", errors
        )
        video_block = generation.get("video")
        if isinstance(video_block, dict):
            declared = video_block.get("max_shot_duration_seconds")
            if not is_number(declared) or not 1 <= float(declared) <= 10:
                errors.append("generation.video.max_shot_duration_seconds must be between 1 and 10")
            else:
                max_duration = float(declared)

    if isinstance(subject, dict) and subject_type in SUBJECT_LOCKS:
        expected = SUBJECT_LOCKS[subject_type]
        for field in ("description", "identity_or_product_name"):
            if not isinstance(subject.get(field), str) or not subject[field].strip():
                errors.append(f"subject.{field} must be a non-empty string")
            elif has_placeholder(subject[field]):
                warnings.append(f"subject.{field} still looks like a template placeholder")
        for field, value in (
            ("anchor_lock_id", expected["id"]),
            ("anchor_prompt_signature", expected["anchor"]),
            ("freeze_prompt_signature", expected["freeze"]),
            ("allowed_motion", expected["motion"]),
        ):
            if subject.get(field) != value:
                errors.append(f"subject.{field} must be {value!r} for {subject_type} mode")
        protected = subject.get("protected_attributes")
        if not isinstance(protected, list) or not protected or not all(
            isinstance(item, str) and item.strip() for item in protected
        ):
            errors.append("subject.protected_attributes must be a non-empty string array")
        labels = subject.get("label_lock")
        if not isinstance(labels, list) or not all(isinstance(item, str) and item.strip() for item in labels):
            errors.append("subject.label_lock must be a string array")
            labels = []
        no_label = subject.get("no_readable_label_confirmed")
        if not isinstance(no_label, bool):
            errors.append("subject.no_readable_label_confirmed must be a boolean")
        wardrobe = subject.get("wardrobe_lock")
        if subject_type == "portrait":
            if not isinstance(wardrobe, str) or not wardrobe.strip():
                errors.append("subject.wardrobe_lock must be non-empty for portrait mode")
            if labels:
                errors.append("subject.label_lock must be empty for portrait mode")
        else:
            if wardrobe is not None and wardrobe != "":
                errors.append("subject.wardrobe_lock must be empty for product mode")
            if not labels and no_label is not True:
                errors.append(
                    "product mode requires at least one exact label_lock string or no_readable_label_confirmed: true"
                )

    if isinstance(style, dict):
        if style.get("base_prompt_signature") != "VOX_CORE_LOCK:vox-editorial-core-v1":
            errors.append("style.base_prompt_signature must preserve the Vox core lock")
        for field in ("visual_identity",):
            if not isinstance(style.get(field), str) or not style[field].strip():
                errors.append(f"style.{field} must be a non-empty string")
        negatives = style.get("negative_prompt")
        if not isinstance(negatives, list) or not negatives or not all(
            isinstance(item, str) and item.strip() for item in negatives
        ):
            errors.append("style.negative_prompt must be a non-empty string array")
        if ratio in RATIO_RESOLUTIONS:
            errors.extend(verify_embedded_theme(style, "c-roll", str(ratio)))

    if isinstance(text_policy, dict):
        if text_policy.get("mode") != "post-deterministic":
            errors.append("text.mode must be 'post-deterministic'")
        if not isinstance(text_policy.get("language"), str) or not text_policy["language"].strip():
            errors.append("text.language must be a non-empty string")

    if isinstance(handoff, dict):
        path_fields = (
            "root",
            "plan",
            "keyframe_jobs",
            "video_jobs",
            "generation_guide",
            "qa_report",
            "download_dir",
            "normalized_dir",
            "output_video",
        )
        for field in path_fields:
            if not safe_relative_path(handoff.get(field)):
                errors.append(f"handoff.{field} must be a safe project-relative path")
        if safe_relative_path(handoff.get("root")):
            root = Path(handoff["root"])
            for field in path_fields[1:]:
                value = handoff.get(field)
                if safe_relative_path(value) and not Path(value).is_relative_to(root):
                    errors.append(f"handoff.{field} must stay under handoff.root")

    ids: set[str] = set()
    duration_sum = 0.0
    plan_approved = keyframe_accepted = video_accepted = 0
    for index, shot in enumerate(shots):
        label = f"shots[{index}]"
        if not isinstance(shot, dict):
            errors.append(f"{label} must be an object")
            continue
        shot_id = shot.get("id")
        if not isinstance(shot_id, str) or not SAFE_ID.fullmatch(shot_id):
            errors.append(f"{label}.id must use lowercase letters, numbers and hyphens")
        elif shot_id in ids:
            errors.append(f"duplicate shot id: {shot_id}")
        else:
            ids.add(shot_id)
            label = shot_id
        duration = shot.get("duration_seconds")
        if not is_number(duration) or not 1 <= float(duration) <= max_duration:
            errors.append(f"{label}.duration_seconds must be between 1 and {max_duration:g}")
            duration = 0.0
        else:
            duration = float(duration)
            duration_sum += duration
        for field in ("narration_context", "visual_goal", "subject_action", "background_action"):
            value = shot.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{label}.{field} must be a non-empty string")
            elif has_placeholder(value):
                warnings.append(f"{label}.{field} still looks like a template placeholder")
        overlays = shot.get("post_text")
        if not isinstance(overlays, list):
            errors.append(f"{label}.post_text must be an array")
        else:
            for overlay_index, overlay in enumerate(overlays):
                overlay_label = f"{label}.post_text[{overlay_index}]"
                if not isinstance(overlay, dict):
                    errors.append(f"{overlay_label} must be an object")
                    continue
                start = overlay.get("start_seconds")
                end = overlay.get("end_seconds")
                if not isinstance(overlay.get("text"), str) or not overlay["text"].strip():
                    errors.append(f"{overlay_label}.text must be a non-empty string")
                if not is_number(start) or not is_number(end) or not 0 <= float(start) < float(end) <= duration:
                    errors.append(f"{overlay_label} timing must fit inside the shot")
        approvals = shot.get("approvals")
        if not isinstance(approvals, dict):
            errors.append(f"{label}.approvals must be an object")
            approvals = {}
        plan_status = approvals.get("plan")
        key_status = approvals.get("keyframe")
        video_status = approvals.get("video")
        if plan_status not in PLAN_STATUSES:
            errors.append(f"{label}.approvals.plan has an invalid status")
        if key_status not in KEYFRAME_STATUSES:
            errors.append(f"{label}.approvals.keyframe has an invalid status")
        if video_status not in VIDEO_STATUSES:
            errors.append(f"{label}.approvals.video has an invalid status")
        if key_status == "accepted" and plan_status != "approved":
            errors.append(f"{label} cannot accept a keyframe before plan approval")
        if video_status == "accepted" and key_status != "accepted":
            errors.append(f"{label} cannot accept video before keyframe approval")
        plan_approved += plan_status == "approved"
        keyframe_accepted += key_status == "accepted"
        video_accepted += video_status == "accepted"
        artifacts = shot.get("artifacts")
        fields = (
            "keyframe_prompt",
            "keyframe_image",
            "keyframe_review_sheet",
            "video_prompt",
            "downloaded_video",
            "video_review_sheet",
            "normalized_clip",
        )
        if not isinstance(artifacts, dict):
            errors.append(f"{label}.artifacts must be an object")
            artifacts = {}
        for field in fields:
            value = artifacts.get(field)
            if not safe_relative_path(value):
                errors.append(f"{label}.artifacts.{field} must be a safe project-relative path")
            elif isinstance(handoff, dict) and safe_relative_path(handoff.get("root")):
                if not Path(value).is_relative_to(Path(handoff["root"])):
                    errors.append(f"{label}.artifacts.{field} must stay under handoff.root")
        if args.stage in {"video", "deliver"} and key_status == "accepted":
            for field in ("keyframe_image", "keyframe_review_sheet"):
                value = artifacts.get(field)
                if safe_relative_path(value) and not resolve_path(base, value).is_file():
                    errors.append(f"{label} accepted keyframe artifact does not exist: {value}")
        if args.stage == "deliver" and video_status == "accepted":
            for field in ("downloaded_video", "video_review_sheet"):
                value = artifacts.get(field)
                if safe_relative_path(value) and not resolve_path(base, value).is_file():
                    errors.append(f"{label} accepted video artifact does not exist: {value}")

    declared_total = project.get("total_duration_seconds") if isinstance(project, dict) else None
    if is_number(declared_total) and not math.isclose(duration_sum, float(declared_total), abs_tol=0.001):
        errors.append(
            f"shot durations sum to {duration_sum:g}s but project.total_duration_seconds is {float(declared_total):g}s"
        )

    if args.stage in {"keyframe", "video", "deliver"}:
        if plan_approved == 0:
            errors.append("at least one shot must have approvals.plan='approved'")
        if key_cost <= 0:
            errors.append("generation.keyframe.cost_per_generation must be positive before keyframe work")
        required = plan_approved * key_cost
        if key_budget - key_spent + 1e-9 < required:
            errors.append("remaining keyframe budget does not cover the approved base keyframe calls")
    if args.stage in {"video", "deliver"}:
        if keyframe_accepted == 0:
            errors.append("at least one shot must have approvals.keyframe='accepted'")
        if video_cost <= 0:
            errors.append("generation.video.cost_per_generation must be positive before video work")
        required = keyframe_accepted * video_cost
        if video_budget - video_spent + 1e-9 < required:
            errors.append("remaining video budget does not cover the accepted-keyframe base video calls")
    if args.stage == "deliver":
        if video_accepted != len(shots):
            errors.append("every C-roll shot must be accepted before delivery")

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        for warning in warnings:
            print(f"WARNING: {warning}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    print(
        json.dumps(
            {
                "status": "valid",
                "stage": args.stage,
                "subject_type": subject_type,
                "theme": style.get("theme_id") if isinstance(style, dict) else None,
                "shots": len(shots),
                "duration_seconds": duration_sum,
                "plan_approved": plan_approved,
                "keyframes_accepted": keyframe_accepted,
                "videos_accepted": video_accepted,
                "manual_submission_required": True,
                "keyframe_route": generation.get("keyframe", {}).get("route") if isinstance(generation, dict) else None,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
