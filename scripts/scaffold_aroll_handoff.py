#!/usr/bin/env python3
"""Scaffold one approval gate for a manual-guided A-roll restyle project."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from theme_presets import render_distinctiveness_contract, resolve_theme


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to aroll-project.json")
    parser.add_argument("--gate", type=int, choices=(1, 2), required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"A-roll project does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("A-roll project root must be an object")
    return value


def resolve_output(base: Path, value: Any, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty path")
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"{label} must be a safe project-relative path")
    output = (base / relative).resolve()
    if not output.is_relative_to(base):
        raise ValueError(f"{label} resolves outside the project")
    return output


def resolve_source(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def segment_duration(segment: dict[str, Any]) -> float:
    return float(segment["end_seconds"]) - float(segment["start_seconds"])


def post_text_summary(segment: dict[str, Any]) -> str:
    overlays = segment.get("post_text", [])
    if not overlays:
        return "无；保持画面无字"
    return "；".join(
        f"{entry['start_seconds']:g}–{entry['end_seconds']:g}s《{entry['text']}》"
        for entry in overlays
    )


def validate_first(project_path: Path, gate: int) -> None:
    validator = Path(__file__).resolve().with_name("validate_aroll_project.py")
    stage = "plan" if gate == 1 else "handoff"
    result = subprocess.run(
        [sys.executable, str(validator), str(project_path), "--stage", stage],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise ValueError(f"A-roll validation failed before scaffolding:\n{message}")


def write_outputs(outputs: dict[Path, str], overwrite: bool) -> None:
    for path in outputs:
        if path.is_symlink():
            raise ValueError(f"refusing to overwrite symlink: {path}")
        if path.exists() and not overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace: {path}")
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.rstrip() + "\n", encoding="utf-8")


def gate1_outputs(base: Path, data: dict[str, Any]) -> dict[Path, str]:
    project = data["project"]
    generation = data["generation"]
    handoff = data["handoff"]
    lines = [
        f"# Gate 1 · {project['title']} A-roll 分段审批",
        "",
        f"- 源视频：`{project['source_video']}`",
        f"- 交付：{project['aspect_ratio']} / {project['target_resolution']['width']}×{project['target_resolution']['height']} / {project['fps']} fps",
        f"- 主题：{data['style']['theme_id']}；{data['style']['theme_prompt_signature']}",
        f"- 音频合同：{data['audio']['policy']}；生成视频自带音轨一律 {data['audio']['generated_audio']}",
        f"- 计划基础视频调用：{len(data['segments'])}；重试额度：{generation['retry_allowance']}；每次可见价格：{generation['cost_per_generation']} {generation['budget_unit']}",
        "- 本阶段只审批时间边界、逐字稿、背景内容与后期文字；不切上传片段，不提交视频生成。",
        "",
    ]
    for index, segment in enumerate(data["segments"], start=1):
        lines.extend(
            [
                f"## {index:02d} · {segment['id']}",
                "",
                f"- 时间：{segment['start_seconds']:g}–{segment['end_seconds']:g}s（{segment_duration(segment):g}s）",
                f"- 原文：{segment['transcript']}",
                f"- 背景内容：{'；'.join(segment['content_beats']) or '无额外道具'}",
                f"- 后期确定性文字：{post_text_summary(segment)}",
                f"- 当前状态：{segment['approvals']['plan']}",
                "",
            ]
        )
    lines.extend(
        [
            "## 回复协议",
            "",
            "请明确列出通过与修改的 ID。只有 `approvals.plan: approved` 的片段能进入 Gate 2。",
        ]
    )
    return {resolve_output(base, handoff["segment_plan"], "handoff.segment_plan"): "\n".join(lines)}


def video_prompt(data: dict[str, Any], segment: dict[str, Any]) -> str:
    project = data["project"]
    style = data["style"]
    theme = resolve_theme(style["theme_id"], "a-roll", project["aspect_ratio"])["style"]
    content = "; ".join(segment["content_beats"]) or "restrained theme-compatible paper accents"
    motion_energy = (
        "very subtle background paper placement"
        if theme["motion_energy"] == "calm"
        else "crisp background paper placements timed between spoken phrases"
    )
    distinctiveness = render_distinctiveness_contract(
        theme,
        application_scope="background and props only; never alter, cover or texture the photographic presenter",
        minimum_required=2,
        typography_mode="deterministic post only; generated media must remain free of invented text",
    )
    return "\n".join(
        [
            style["base_prompt_signature"],
            theme["prompt_signature"],
            distinctiveness[0],
            style["presenter_prompt_signature"],
            "",
            f"Restyle this {segment_duration(segment):g}-second source talking-head segment as an original editorial paper-collage motion graphic in exact {project['aspect_ratio']} framing.",
            "The source presenter remains the same photographic person and performance in every frame: identical identity, facial features, expression, mouth shapes, lip timing, eye-line, hair, hands, gestures, body movement, chronology, framing and direction.",
            "Treat the presenter as one photographic paper-cutout sticker. Preserve the original photographic pixels of the face, skin and hair. Apply the paper treatment only to the outer silhouette edge, background and props.",
            "Keep the source camera, shot size and continuous timing unchanged. The result is one stable source-matched shot. Background layers remain behind the presenter and outside the face and hand protection zones.",
            f"Theme art direction for background and props only: {theme['idiom']}. Palette: {theme['palette_description']}. Materials: {', '.join(theme['materials'])}. Finish: {theme['finish']}. Mood: {theme['mood']}.",
            "Theme distinctiveness — apply outside the presenter protection zone:",
            *distinctiveness[1:],
            f"Approved background content: {content}. Use {motion_energy}; each background group performs one rigid paper slide or pivot and visibly settles while the presenter performance remains untouched.",
            f"Composition: {theme['composition']}",
            f"Text contract: {data['text']['mode']}. Reserve clean space for {post_text_summary(segment)} and leave that space blank in generated media. Preserve the source image without invented captions, labels, logos or watermarks.",
            "Audio contract: visual edit only. The generated soundtrack is discarded and the exact matching source audio is restored locally after approval.",
            "Final stability state: photographic presenter unchanged; original performance and framing intact; background paper collage settled; face and hands fully visible; flat 2D paper world with camera parallel to the source frame.",
        ]
    )


def cut_source_segment(ffmpeg: str, source: Path, output: Path, segment: dict[str, Any], overwrite: bool) -> None:
    if output.is_symlink():
        raise ValueError(f"refusing to overwrite symlink: {output}")
    if output.exists() and not overwrite:
        raise ValueError(f"source segment exists; pass --overwrite to replace: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y" if overwrite else "-n",
        "-i",
        str(source),
        "-ss",
        f"{float(segment['start_seconds']):.6f}",
        "-t",
        f"{segment_duration(segment):.6f}",
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise ValueError(f"ffmpeg failed while cutting {segment['id']}: {result.stderr.strip()}")


def gate2_outputs(base: Path, data: dict[str, Any], overwrite: bool) -> dict[Path, str]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("required tool not found: ffmpeg")
    source = resolve_source(base, data["project"]["source_video"])
    handoff = data["handoff"]
    generation = data["generation"]
    approved = [segment for segment in data["segments"] if segment["approvals"]["plan"] == "approved"]
    outputs: dict[Path, str] = {}
    jobs: list[dict[str, Any]] = []

    guide = [
        f"# Gate 2 · {data['project']['title']} A-roll 手动视频编辑指南",
        "",
        f"- Provider / model：{generation['provider']} / {generation['model']}",
        f"- 主题：{data['style']['theme_id']}；交付 {data['project']['aspect_ratio']} / {data['project']['fps']} fps",
        f"- 预算：{generation['budget']} {generation['budget_unit']}；已支出 {generation['spent']}；每次 {generation['cost_per_generation']}；重试额度 {generation['retry_allowance']}",
        "- 手动边界：浏览器自动化 disabled；用户亲自确认页面中的模型、时长、画幅和价格并提交。",
        "- 每条任务只上传对应 source.mp4；不上传别的片段，不使用模型音轨。",
        "",
    ]
    prompt_paths: list[Path] = []
    source_paths: list[tuple[Path, dict[str, Any]]] = []
    for segment in approved:
        artifacts = segment["artifacts"]
        source_path = resolve_output(base, artifacts["source_segment"], f"{segment['id']}.artifacts.source_segment")
        prompt_path = resolve_output(base, artifacts["video_prompt"], f"{segment['id']}.artifacts.video_prompt")
        prompt_paths.append(prompt_path)
        source_paths.append((source_path, segment))
        outputs[prompt_path] = video_prompt(data, segment)
        jobs.append(
            {
                "id": segment["id"],
                "provider": generation["provider"],
                "model": generation["model"],
                "manual_submission_required": True,
                "input_video": artifacts["source_segment"],
                "prompt_file": artifacts["video_prompt"],
                "output": artifacts["downloaded_video"],
                "aspect_ratio": data["project"]["aspect_ratio"],
                "duration_seconds": segment_duration(segment),
                "generated_audio": "discard",
            }
        )
        guide.extend(
            [
                f"## {segment['id']} · {segment_duration(segment):g}s",
                "",
                f"1. 上传：`{artifacts['source_segment']}`。",
                f"2. 粘贴：`{artifacts['video_prompt']}`。",
                "3. 选择一个输出；提交前核对可见价格。",
                f"4. 保留原下载并放到：`{artifacts['downloaded_video']}`。",
                f"5. 运行三帧审查并保存到：`{artifacts['review_sheet']}`。",
                "6. 对照源片检查身份、首中末口型、眼神、手势、面部/手部遮挡和内部重构。",
                "",
            ]
        )

    jobs_path = resolve_output(base, handoff["jobs"], "handoff.jobs")
    guide_path = resolve_output(base, handoff["video_generation_guide"], "handoff.video_generation_guide")
    outputs[jobs_path] = json.dumps(
        {
            "schema_version": "1.0",
            "manual_submission_required": True,
            "browser_automation": "disabled",
            "jobs": jobs,
        },
        ensure_ascii=False,
        indent=2,
    )
    outputs[guide_path] = "\n".join(guide)

    for path in [*prompt_paths, jobs_path, guide_path]:
        if path.is_symlink():
            raise ValueError(f"refusing to overwrite symlink: {path}")
        if path.exists() and not overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace: {path}")
    for source_path, _ in source_paths:
        if source_path.is_symlink():
            raise ValueError(f"refusing to overwrite symlink: {source_path}")
        if source_path.exists() and not overwrite:
            raise ValueError(f"source segment exists; pass --overwrite to replace: {source_path}")

    for source_path, segment in source_paths:
        cut_source_segment(ffmpeg, source, source_path, segment, overwrite)
    write_outputs(outputs, overwrite)
    return outputs


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    base = project_path.parent
    try:
        validate_first(project_path, args.gate)
        data = read_object(project_path)
        if args.gate == 1:
            outputs = gate1_outputs(base, data)
            write_outputs(outputs, args.overwrite)
        else:
            outputs = gate2_outputs(base, data, args.overwrite)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {"status": "scaffolded", "gate": args.gate, "outputs": [str(path) for path in outputs]},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
