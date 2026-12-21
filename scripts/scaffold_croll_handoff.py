#!/usr/bin/env python3
"""Create gated C-roll plan, keyframe-edit prompts, and video prompts."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from theme_presets import render_distinctiveness_contract, resolve_theme


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to croll-project.json")
    parser.add_argument("--gate", choices=("1", "2", "3"), required=True)
    parser.add_argument("--shot", action="append", dest="shot_ids", help="Only scaffold this shot id; repeatable")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def load_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"C-roll project does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("C-roll project root must be an object")
    return value


def safe_path(base: Path, value: Any) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("artifact path must be a non-empty project-relative string")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"unsafe artifact path: {value}")
    return (base / path).resolve()


def write_text(path: Path, value: str, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        raise ValueError(f"output exists; pass --overwrite to replace it: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value.rstrip() + "\n", encoding="utf-8")


def write_json(path: Path, value: Any, overwrite: bool) -> None:
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2), overwrite)


def validate_first(project_path: Path, gate: str) -> None:
    validator = Path(__file__).resolve().with_name("validate_croll_project.py")
    stage = {"1": "plan", "2": "keyframe", "3": "video"}[gate]
    result = subprocess.run(
        [sys.executable, str(validator), str(project_path), "--stage", stage],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise ValueError(f"C-roll project validation failed before scaffolding:\n{message}")


def exact_post_text(items: Any) -> str:
    if not isinstance(items, list) or not items:
        return "- None"
    lines: list[str] = []
    for item in items:
        if isinstance(item, dict):
            lines.append(
                f"- {item.get('start_seconds', 0):g}-{item.get('end_seconds', 0):g}s: {item.get('text', '')}"
            )
    return "\n".join(lines) or "- None"


def subject_keyframe_lock(project: dict[str, Any], subject: dict[str, Any]) -> list[str]:
    if project.get("subject_type") == "product":
        labels = subject.get("label_lock", [])
        label_text = ", ".join(f"“{value}”" for value in labels) or "no readable label confirmed"
        return [
            "Use the attached product photo as an immutable PHOTOGRAPHIC sticker, never as a loose visual reference.",
            "Preserve its exact silhouette, proportions, materials, surface finish, reflections, cap/edge construction, color relationships and every visible label glyph pixel-faithfully.",
            f"Frozen label contract: {label_text}.",
            "Do not redraw, relight, translate, repair, typeset, rotate, open, deform or regenerate the product. Generate only the paper world around it.",
        ]
    return [
        "Use the attached portrait face and hair as an immutable clean PHOTOGRAPHIC sticker with the exact identity, facial features, expression and eye-line from the source.",
        "Never redraw, repaint, relight, age, beautify, animate or add print texture to the face, skin or hair.",
        f"From the neck down only, use a jointed paper-doll body wearing exactly: {subject.get('wardrobe_lock', '')}.",
        "Express every new pose or gesture through the neck-down paper-doll body only; the photographic face and hair remain frozen.",
    ]


def keyframe_prompt(data: dict[str, Any], shot: dict[str, Any], theme: dict[str, Any]) -> str:
    project = data["project"]
    subject = data["subject"]
    style = data["style"]
    theme_style = theme["style"]
    distinctiveness = render_distinctiveness_contract(
        theme_style,
        application_scope="background and surrounding paper only; never alter the protected photographic anchor",
        minimum_required=2,
        typography_mode="deterministic post only; generated media must remain free of invented text",
    )
    lines = [
        style["base_prompt_signature"],
        style["theme_prompt_signature"],
        distinctiveness[0],
        subject["anchor_prompt_signature"],
        "",
        "Create exactly one original editorial paper-collage C-roll keyframe by editing the attached anchor photo. Do not generate video, animation, multiple panels or a contact sheet.",
        f"Canvas: exact {project['aspect_ratio']}, target {project['target_resolution']['width']}x{project['target_resolution']['height']}; protect a 10% safe area.",
        f"Subject type: {project['subject_type']}",
        f"Subject description: {subject['description']}",
        "",
        "## Immutable anchor contract",
        "",
        *[f"- {value}" for value in subject_keyframe_lock(project, subject)],
        "",
        "## Approved shot meaning",
        "",
        f"- Narration context: {shot['narration_context']}",
        f"- Visual goal: {shot['visual_goal']}",
        f"- Allowed subject action: {shot['subject_action']}",
        f"- Background action implied by pose/layering: {shot['background_action']}",
        "",
        "## Registered theme — apply only outside the protected anchor",
        "",
        f"- Theme: {theme['id']} — {theme.get('label', '')}",
        f"- Idiom: {theme_style['idiom']}",
        f"- Palette: {', '.join(theme_style['palette'])}",
        f"- Materials: {', '.join(theme_style['materials'])}",
        f"- Composition: {theme_style['composition']}",
        f"- Finish: {theme_style['finish']}",
        f"- Post typography reference only; do not render it in generated media: {theme_style['distinctiveness']['typography_signature']}",
        "- Theme distinctiveness outside the protected anchor:",
        *[f"- {value}" for value in distinctiveness[1:]],
        "- Keep halftone, ink, grain and print wear on the background and surrounding paper only.",
        "- Keep every paper group separable, flat, rigid and visibly edged with a shallow paper shadow.",
        "",
        "TEXT_POLICY_LOCK:post-deterministic — generate no readable text, pseudo-characters, captions, data labels, logos or watermarks. Reserve clean areas for the exact post text listed below.",
        exact_post_text(shot.get("post_text")),
        "",
        f"Avoid: {', '.join(style.get('negative_prompt', []))}; {', '.join(theme_style['negative_prompt'])}",
    ]
    return "\n".join(lines)


def video_prompt(data: dict[str, Any], shot: dict[str, Any], theme: dict[str, Any]) -> str:
    project = data["project"]
    subject = data["subject"]
    style = data["style"]
    motion_options = theme["style"]["motion_grammar"]
    distinctiveness = render_distinctiveness_contract(
        theme["style"],
        application_scope="accepted surrounding paper only; the photographic anchor remains frozen",
        minimum_required=2,
        typography_mode="preserve clean deterministic post zones; do not generate or animate text",
    )
    anchor_rule = (
        "Freeze the entire photographic product sticker, its geometry, reflections and every label glyph for every frame. The product may only settle by a few pixels with its unchanged drop shadow."
        if project["subject_type"] == "product"
        else "Freeze the photographic face and hair sticker pixel-identically for every frame. No blinking, expression change, eye-line change, relighting or facial movement; only the neck-down paper-doll body may articulate slightly."
    )
    lines = [
        f"# {shot['id']} — C-roll anchored-photo video prompt",
        "",
        style["base_prompt_signature"],
        style["theme_prompt_signature"],
        distinctiveness[0],
        subject["anchor_prompt_signature"],
        subject["freeze_prompt_signature"],
        "MOTION_CONTRACT_LOCK:vox-paper-motion-v1",
        "",
        f"Create one silent {shot['duration_seconds']:g}-second editorial paper-collage C-roll clip in exact {project['aspect_ratio']} framing from the accepted keyframe only.",
        anchor_rule,
        "Keep the camera parallel to the flat poster plane. Use one continuous, stable camera state and no internal cuts or perspective changes.",
        f"Animate only the approved surrounding paper action: {shot['background_action']}",
        f"Safe registered motion choices: {', '.join(motion_options)}. Choose one compatible action, make it visibly settle, then hold the accepted composition.",
        "Treat every paper piece as a rigid flat layer. Do not melt, bend, morph, reconstruct or invent an object absent from the keyframe.",
        "Preserve all keyframe composition, palette, paper texture, keylines and protected negative space.",
        "Theme distinctiveness — preserve outside the frozen anchor:",
        *distinctiveness[1:],
        "TEXT_PRESERVATION_LOCK:post-deterministic — do not generate, redraw or animate any lettering. Keep post-text zones clean.",
        "No generated narration, dialogue, music, captions, logos or watermarks; delivery is silent.",
        f"Forbidden: {', '.join(style.get('negative_prompt', []))}",
        "End on a stable held frame with the protected anchor unchanged.",
    ]
    return "\n".join(lines)


def gate1(data: dict[str, Any], base: Path, overwrite: bool) -> list[Path]:
    project = data["project"]
    subject = data["subject"]
    style = data["style"]
    generation = data["generation"]
    lines = [
        f"# Gate 1 · {project['title']} C-roll 方案",
        "",
        f"- 主体类型：{project['subject_type']}",
        f"- 锚点照片：{project['anchor_photo']}",
        f"- 主体描述：{subject['description']}",
        f"- 身份／产品名：{subject['identity_or_product_name']}",
        f"- 主题：{style['theme_id']}",
        f"- 画幅：{project['aspect_ratio']} · {project['target_resolution']['width']}×{project['target_resolution']['height']}",
        f"- 总时长：{project['total_duration_seconds']:g} 秒",
        f"- 关键帧基础调用：{len(data['shots'])}",
        f"- 视频基础调用：{len(data['shots'])}",
        f"- 关键帧路由：{generation['keyframe']['route']} · {generation['keyframe']['provider']} / {generation['keyframe']['model']} · UI 已确认：{generation['keyframe']['ui_selection_confirmed']}",
        f"- 关键帧预算：{generation['keyframe']['budget']:g} {generation['keyframe']['budget_unit']}",
        f"- 视频预算：{generation['video']['budget']:g} {generation['video']['budget_unit']}",
        "",
        "## 锚点保护",
        "",
        f"- {subject['anchor_prompt_signature']}",
        f"- {subject['freeze_prompt_signature']}",
        f"- 允许动作：{subject['allowed_motion']}",
        "",
        "## 镜头",
        "",
    ]
    for shot in data["shots"]:
        lines.extend(
            [
                f"### {shot['id']} · {shot['duration_seconds']:g} 秒 · {shot['approvals']['plan']}",
                "",
                f"- 旁白语境：{shot['narration_context']}",
                f"- 视觉目标：{shot['visual_goal']}",
                f"- 主体动作：{shot['subject_action']}",
                f"- 背景动作：{shot['background_action']}",
                "- 后期文字：",
                exact_post_text(shot.get("post_text")),
                "",
            ]
        )
    path = safe_path(base, data["handoff"]["plan"])
    write_text(path, "\n".join(lines), overwrite)
    return [path]


def gate2(
    data: dict[str, Any], base: Path, selected: set[str] | None, overwrite: bool
) -> list[Path]:
    theme = resolve_theme(data["style"]["theme_id"], "c-roll", data["project"]["aspect_ratio"])
    jobs: list[dict[str, Any]] = []
    written: list[Path] = []
    for shot in data["shots"]:
        if shot["approvals"]["plan"] != "approved" or (selected and shot["id"] not in selected):
            continue
        prompt_path = safe_path(base, shot["artifacts"]["keyframe_prompt"])
        write_text(prompt_path, keyframe_prompt(data, shot, theme), overwrite)
        written.append(prompt_path)
        jobs.append(
            {
                "id": shot["id"],
                "input_anchor_photo": data["project"]["anchor_photo"],
                "prompt_file": shot["artifacts"]["keyframe_prompt"],
                "expected_output": shot["artifacts"]["keyframe_image"],
                "review_sheet": shot["artifacts"]["keyframe_review_sheet"],
                "aspect_ratio": data["project"]["aspect_ratio"],
                "route": data["generation"]["keyframe"]["route"],
                "provider": data["generation"]["keyframe"]["provider"],
                "model": data["generation"]["keyframe"]["model"],
            }
        )
    if not jobs:
        raise ValueError("Gate 2 found no explicitly plan-approved C-roll shots")
    path = safe_path(base, data["handoff"]["keyframe_jobs"])
    write_json(
        path,
        {
            "gate": 2,
            "manual_submission_required": True,
            "route": "manual-ui",
            "ui_selection_confirmed": data["generation"]["keyframe"]["ui_selection_confirmed"],
            "rights_confirmed": data["project"]["rights_confirmed"],
            "theme": theme["id"],
            "jobs": jobs,
        },
        overwrite,
    )
    written.append(path)
    return written


def gate3(
    data: dict[str, Any], base: Path, selected: set[str] | None, overwrite: bool
) -> list[Path]:
    theme = resolve_theme(data["style"]["theme_id"], "c-roll", data["project"]["aspect_ratio"])
    jobs: list[dict[str, Any]] = []
    written: list[Path] = []
    for shot in data["shots"]:
        if shot["approvals"]["keyframe"] != "accepted" or (selected and shot["id"] not in selected):
            continue
        keyframe = safe_path(base, shot["artifacts"]["keyframe_image"])
        review = safe_path(base, shot["artifacts"]["keyframe_review_sheet"])
        if not keyframe.is_file() or not review.is_file():
            raise ValueError(f"{shot['id']} needs an accepted keyframe and anchor comparison sheet before Gate 3")
        prompt_path = safe_path(base, shot["artifacts"]["video_prompt"])
        write_text(prompt_path, video_prompt(data, shot, theme), overwrite)
        written.append(prompt_path)
        jobs.append(
            {
                "id": shot["id"],
                "input_keyframe": shot["artifacts"]["keyframe_image"],
                "prompt_file": shot["artifacts"]["video_prompt"],
                "expected_download": shot["artifacts"]["downloaded_video"],
                "review_sheet": shot["artifacts"]["video_review_sheet"],
                "duration_seconds": shot["duration_seconds"],
                "aspect_ratio": data["project"]["aspect_ratio"],
                "model": data["generation"]["video"]["model"],
            }
        )
    if not jobs:
        raise ValueError("Gate 3 found no explicitly keyframe-accepted C-roll shots")
    jobs_path = safe_path(base, data["handoff"]["video_jobs"])
    write_json(
        jobs_path,
        {
            "gate": 3,
            "manual_submission_required": True,
            "generated_audio_policy": "discard",
            "theme": theme["id"],
            "jobs": jobs,
        },
        overwrite,
    )
    written.append(jobs_path)
    guide = [
        f"# Gate 3 · {data['project']['title']} C-roll 手动视频生成指南",
        "",
        "1. 每个任务只上传对应的已验收关键帧。",
        "2. 使用任务声明的画幅、时长和提示词；提交前以界面显示价格为准。",
        "3. 不让模型生成文字或声音；下载原文件并按 expected_download 命名。",
        "4. 对每段生成首／中／尾三帧表，逐帧核对人脸或产品标签。",
        "5. 只重试失败 ID，保留全部原始下载。",
        "",
        f"主体冻结锁：{data['subject']['freeze_prompt_signature']}",
    ]
    guide_path = safe_path(base, data["handoff"]["generation_guide"])
    write_text(guide_path, "\n".join(guide), overwrite)
    written.append(guide_path)
    return written


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    base = project_path.parent
    try:
        validate_first(project_path, args.gate)
        data = load_object(project_path)
        if data.get("schema_version") != "1.0" or data.get("project", {}).get("mode") != "c-roll":
            raise ValueError("C-roll scaffolding requires a schema 1.0 c-roll manifest")
        selected = set(args.shot_ids) if args.shot_ids else None
        known = {shot.get("id") for shot in data.get("shots", []) if isinstance(shot, dict)}
        if selected and selected - known:
            raise ValueError(f"unknown shot ids: {sorted(selected - known)}")
        if args.gate == "1":
            written = gate1(data, base, args.overwrite)
        elif args.gate == "2":
            written = gate2(data, base, selected, args.overwrite)
        else:
            written = gate3(data, base, selected, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"gate": int(args.gate), "written": [str(path) for path in written]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
