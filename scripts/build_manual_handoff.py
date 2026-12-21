#!/usr/bin/env python3
"""Build a direct storyboard task ledger and manual video-generation guide."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from production_profiles import (
    DIRECTOR_LOCK,
    MATERIAL_PROVENANCE_LOCK,
    MATERIAL_SUBSTITUTION_LOCK,
    craft_contract_fields_present,
    craft_profile_active,
    director_contract_active,
)
from text_policy import ACTIVE_TEXT_MODE, beat_has_text, clip_has_text, resolve_text_language


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to schema 1.4, 1.5, or 1.6 project.json")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def require_text(container: dict[str, Any], key: str, label: str) -> str:
    value = container.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{key} must be a non-empty string")
    return value.strip()


def require_project_relative(base: Path, value: str, label: str) -> Path:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"{label} must be a safe project-relative path")
    resolved = (base / path).resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"{label} resolves outside the project")
    return resolved


def read_prompt(base: Path, value: Any, label: str) -> tuple[str, str]:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a non-empty path")
    path = resolve_path(base, value)
    if not path.is_file():
        raise ValueError(f"prompt file does not exist: {value}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"prompt file is empty: {value}")
    return value, text


def fenced(text: str) -> str:
    runs = [len(match.group(0)) for match in re.finditer(r"`+", text)]
    fence = "`" * max(3, (max(runs) + 1) if runs else 3)
    return f"{fence}text\n{text.rstrip()}\n{fence}"


def expected_filename(identifier: str, target_value: str, default_suffix: str) -> str:
    suffix = Path(target_value).suffix.lower() or default_suffix
    return f"{identifier}{suffix}"


def unique_in_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    if not project_path.is_file():
        print(f"ERROR: project file does not exist: {project_path}", file=sys.stderr)
        return 1

    try:
        project = json.loads(project_path.read_text(encoding="utf-8"))
        schema_version = project.get("schema_version")
        if schema_version not in {"1.4", "1.5", "1.6"}:
            raise ValueError("manual handoff generation requires schema_version '1.4', '1.5', or '1.6'")
        base = project_path.parent
        project_data = project.get("project")
        generation = project.get("generation")
        storyboard = project.get("storyboard")
        style = project.get("style")
        handoff = project.get("manual_handoff")
        clips = project.get("clips")
        assets = project.get("assets", [])
        if not all(isinstance(value, dict) for value in (project_data, generation, storyboard, style, handoff)):
            raise ValueError("project, generation, storyboard, style, and manual_handoff must be objects")
        if not isinstance(clips, list) or not clips:
            raise ValueError("clips must be a non-empty array")
        if handoff.get("mode") != "manual-guided" or handoff.get("browser_automation") != "disabled":
            raise ValueError("manual_handoff must disable browser automation and use manual-guided mode")
        if handoff.get("filename_policy") != "id-with-target-extension":
            raise ValueError("manual_handoff.filename_policy must be 'id-with-target-extension'")
        if schema_version in {"1.4", "1.5"} and style.get("topic_style_id") == "unset-topic-style":
            raise ValueError("select a topic style before building the manual handoff")
        if schema_version == "1.6" and not style.get("theme_prompt_signature"):
            raise ValueError("select one registered shared theme before building the manual handoff")
        style_signatures = [
            require_text(style, "prompt_signature", "style"),
            require_text(style, "core_prompt_signature", "style"),
        ]
        style_signatures.append(
            require_text(
                style,
                "theme_prompt_signature" if schema_version == "1.6" else "topic_prompt_signature",
                "style",
            )
        )
        contract_signatures: list[str] = []
        if director_contract_active(project):
            contract_signatures.append(DIRECTOR_LOCK)
        if craft_contract_fields_present(project) and not craft_profile_active(style):
            raise ValueError(
                "paper_mechanism/depth_plan fields require an explicit craft profile id and signature"
            )
        if craft_profile_active(style):
            contract_signatures.append(require_text(style, "craft_prompt_signature", "style"))
        handoff_gate = project.get("production_gate")
        if isinstance(handoff_gate, dict) and handoff_gate.get("material_provenance_required") is True:
            contract_signatures.append(MATERIAL_PROVENANCE_LOCK)
            contract_signatures.append(MATERIAL_SUBSTITUTION_LOCK)
        all_prompt_signatures = style_signatures + contract_signatures
        text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
        text_language_requested = storyboard.get("text_language", "auto")
        text_language = resolve_text_language(project)
        reference_pack_mode = storyboard.get("reference_pack_mode", "anchor-plus-beats")
        direct_storyboards = (
            storyboard.get("provider") == "built-in-imagegen" and storyboard.get("model") == "gpt-image-2"
        )
        if reference_pack_mode == "three-frame-integrated" and text_mode not in {ACTIVE_TEXT_MODE, "integrated-exact"}:
            raise ValueError("three-frame-integrated handoff requires an integrated storyboard text mode")

        storyboard_script_path = require_project_relative(
            base, require_text(handoff, "storyboard_script", "manual_handoff"), "manual_handoff.storyboard_script"
        )
        video_guide_path = require_project_relative(
            base,
            require_text(handoff, "video_generation_guide", "manual_handoff"),
            "manual_handoff.video_generation_guide",
        )
        download_manifest_path = require_project_relative(
            base, require_text(handoff, "download_manifest", "manual_handoff"), "manual_handoff.download_manifest"
        )
        storyboard_download_dir = require_project_relative(
            base,
            require_text(handoff, "storyboard_download_dir", "manual_handoff"),
            "manual_handoff.storyboard_download_dir",
        )
        video_download_dir = require_project_relative(
            base,
            require_text(handoff, "video_download_dir", "manual_handoff"),
            "manual_handoff.video_download_dir",
        )
        output_paths = [storyboard_script_path, video_guide_path, download_manifest_path]
        existing = [path for path in output_paths if path.exists()]
        if existing and not args.overwrite:
            raise ValueError("handoff output exists; pass --overwrite: " + ", ".join(str(path) for path in existing))

        asset_paths: dict[str, str] = {}
        if isinstance(assets, list):
            for asset in assets:
                if isinstance(asset, dict) and isinstance(asset.get("id"), str) and isinstance(asset.get("path"), str):
                    asset_paths[asset["id"]] = asset["path"]

        storyboard_tasks: list[dict[str, Any]] = []
        video_tasks: list[dict[str, Any]] = []
        storyboard_sections: list[str] = []
        video_sections: list[str] = []
        frame_counter = 0

        for clip in clips:
            if not isinstance(clip, dict):
                raise ValueError("every clip must be an object")
            clip_id = require_text(clip, "id", "clip")
            frames = clip.get("storyboard_frames")
            if not isinstance(frames, list) or not frames:
                raise ValueError(f"{clip_id}.storyboard_frames must be a non-empty array")
            if reference_pack_mode in {"three-frame", "three-frame-integrated"} and len(frames) != 3:
                raise ValueError(f"{clip_id} must contain exactly three reference frames")
            if reference_pack_mode == "first-last":
                beats = clip.get("beats", [])
                expected_indices = [0, len(beats) - 1] if isinstance(beats, list) and len(beats) >= 2 else []
                actual_indices = [frame.get("beat_index") for frame in frames if isinstance(frame, dict)]
                if len(frames) != 2 or actual_indices != expected_indices:
                    raise ValueError(f"{clip_id} must contain exactly opening and closing reference frames")

            beats = clip.get("beats", [])
            for frame_index, frame in enumerate(frames):
                if not isinstance(frame, dict):
                    raise ValueError(f"{clip_id} contains an invalid storyboard frame")
                beat_index = frame.get("beat_index")
                if not isinstance(beat_index, int) or isinstance(beat_index, bool):
                    raise ValueError(f"{frame.get('id', clip_id)}.beat_index must be an integer")
                beat = (
                    beats[beat_index]
                    if isinstance(beats, list)
                    and isinstance(beat_index, int)
                    and 0 <= beat_index < len(beats)
                    else {}
                )
                frame_has_text = beat_has_text(beat)
                frame_counter += 1
                frame_id = require_text(frame, "id", "storyboard_frame")
                prompt_value, prompt_text = read_prompt(base, frame.get("prompt_file"), f"{frame_id}.prompt_file")
                for signature in all_prompt_signatures:
                    if signature not in prompt_text:
                        raise ValueError(f"{frame_id} prompt is missing production signature: {signature}")
                image_value = require_text(frame, "image_file", frame_id)
                source_filename = expected_filename(frame_id, image_value, ".png")
                if frame_counter == 1:
                    reference = "无；这是总风格锚点"
                elif direct_storyboards:
                    reference = f"referenced_image_paths：{storyboard.get('style_anchor_image')}"
                else:
                    reference = f"上传总风格锚点：{storyboard.get('style_anchor_image')}"
                storyboard_tasks.append(
                    {
                        "id": frame_id,
                        "clip_id": clip_id,
                        "beat_index": beat_index,
                        "frame_role": (
                            (["opening", "closing"][frame_index])
                            if reference_pack_mode == "first-last"
                            else (["opening", "middle", "closing"][frame_index])
                            if reference_pack_mode in {"three-frame", "three-frame-integrated"}
                            else f"beat-{int(beat_index) + 1}"
                        ),
                        "prompt_file": prompt_value,
                        "download_filename": source_filename,
                        "target_file": image_value,
                        "delivery_mode": "direct-workspace" if direct_storyboards else "manual-download",
                        "text_required": frame_has_text,
                        "onscreen_text": beat.get("onscreen_text") if frame_has_text else None,
                        "text_layout": beat.get("text_layout") if frame_has_text else None,
                    }
                )
                storyboard_sections.append(
                    "\n".join(
                        [
                            f"## S{frame_counter:02d} · {frame_id}",
                            "",
                            f"- 模型：{storyboard.get('model')}",
                            f"- 画幅：{project_data.get('aspect_ratio')}（{project_data.get('orientation')}）",
                            f"- 输出数量：{storyboard.get('outputs_per_prompt')} 张",
                            f"- 参考图：{reference}",
                            (
                                f"- 直接保存：`{image_value}`"
                                if direct_storyboards
                                else f"- 下载后重命名：`{source_filename}`"
                            ),
                            f"- 最终导入位置：`{image_value}`",
                            f"- 提示词来源：`{prompt_value}`",
                            "",
                            fenced(prompt_text),
                            "",
                            (
                                f"验收：画幅正确；主体在安全区；指定 `{text_language}` 文字逐字清晰、无乱码、无镜像、无额外文字；大小写、标点、换行与双语配对完全一致；图文属于同一张生成图；风格与锚点一致。"
                                if frame_has_text
                                else "验收：画幅正确；主体在安全区；本镜头按内容判定为纯视觉，不得出现模型臆造的文字、数字、标签或水印；风格与锚点一致。"
                            ),
                        ]
                    )
                )

            prompt_value, prompt_text = read_prompt(base, clip.get("prompt_file"), f"{clip_id}.prompt_file")
            for signature in all_prompt_signatures:
                if signature not in prompt_text:
                    raise ValueError(f"{clip_id} prompt is missing production signature: {signature}")
            if schema_version in {"1.5", "1.6"} and "MOTION_CONTRACT_LOCK:vox-paper-motion-v1" not in prompt_text:
                raise ValueError(f"{clip_id} prompt is missing MOTION_CONTRACT_LOCK:vox-paper-motion-v1")
            frame_files = [
                frame.get("image_file", "") for frame in frames if isinstance(frame, dict) and isinstance(frame.get("image_file"), str)
            ]
            if reference_pack_mode in {"three-frame", "three-frame-integrated"}:
                attachments = frame_files[:3]
            elif reference_pack_mode == "first-last":
                attachments = frame_files[:2]
            else:
                attachments = [str(storyboard.get("style_anchor_image", ""))]
                if frame_files:
                    attachments.append(frame_files[0])
                    if len(frame_files) > 1:
                        attachments.append(frame_files[-1])
                    if len(frame_files) > 2:
                        attachments.append(frame_files[len(frame_files) // 2])
                references = clip.get("references", [])
                if isinstance(references, list):
                    attachments.extend(asset_paths[asset_id] for asset_id in references if asset_id in asset_paths)
            attachments = unique_in_order(attachments)
            output_value = require_text(clip, "output_file", clip_id)
            source_filename = expected_filename(clip_id, output_value, ".mp4")
            video_tasks.append(
                {
                    "id": clip_id,
                    "prompt_file": prompt_value,
                    "download_filename": source_filename,
                    "target_file": output_value,
                    "duration_seconds": clip.get("duration_seconds"),
                    "attachments": attachments,
                }
            )
            video_sections.append(
                "\n".join(
                    [
                        f"## V{len(video_tasks):02d} · {clip_id} · {clip.get('purpose')}",
                        "",
                        f"- 模型：{generation.get('model')}",
                        f"- 时长：{clip.get('duration_seconds')} 秒",
                        f"- 画幅：{project_data.get('aspect_ratio')}（{project_data.get('orientation')}）",
                        f"- 输出数量：{generation.get('outputs_per_request')}",
                        "- 上传顺序：" + " → ".join(f"`{value}`" for value in attachments),
                        f"- 下载后重命名：`{source_filename}`",
                        f"- 最终导入位置：`{output_value}`",
                        f"- 提示词来源：`{prompt_value}`",
                        (
                            f"- 动画契约：镜头 `{clip.get('motion_contract', {}).get('camera_policy')}`；"
                            f"最多并发 `{clip.get('motion_contract', {}).get('max_simultaneous_actions')}` 个动作；"
                            f"收尾定帧 `{clip.get('motion_contract', {}).get('closing_hold_seconds')}` 秒。"
                            if schema_version in {"1.5", "1.6"}
                            else ""
                        ),
                        "",
                        fenced(prompt_text),
                        "",
                        (
                            f"验收：旁白含义完整；已批准的 `{text_language}` 文字逐字保持清晰、无乱码、无镜像、无新增文字或语言互换；无黑帧/冻结；结尾可自然接入下一段。"
                            if clip_has_text(clip)
                            else "验收：旁白含义完整；该段为纯视觉，不得臆造文字；无黑帧/冻结；画幅正确；不重绘已批准分镜；结尾可自然接入下一段。"
                        ),
                    ]
                )
            )

        storyboard_script = "\n".join(
            [
                f"# {project_data.get('title')} · image2 分镜任务清单",
                "",
                (
                    "本文件记录由 Codex 直接调用内置 image2 的分镜任务；不控制浏览器、不登录账号、不要求人工下载。"
                    if direct_storyboards
                    else "本文件用于人工复制提示词。Codex 不控制浏览器、不登录账号、不提交生成请求。"
                ),
                "",
                f"统一设置：`{storyboard.get('model')}`，`{project_data.get('aspect_ratio')}`，每次只生成 1 张。",
                (
                    f"文字策略：`{text_mode}`；请求语言 `{text_language_requested}`，解析语言 `{text_language}`。按镜头内容决定是否带字；有字镜头逐字验收，纯视觉镜头禁止臆造字。"
                    if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"}
                    else f"文字策略：`{text_mode}` / `{text_language}`；仅保留为已验收旧项目的兼容快照。"
                ),
                f"风格与制作锁：{' / '.join(f'`{value}`' for value in all_prompt_signatures)}。",
                (
                    f"先完成 S01 并确认它为总风格锚点，再把锚点作为 referenced_image_paths 传给所有后续分镜任务。需要文字的镜头在同一次生成中完成画面与 `{text_language}` 精确文字；不需要文字的镜头明确禁止臆造字。"
                    if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"}
                    else (
                        "先完成 S01 并确认它为总风格锚点，再把锚点作为 referenced_image_paths 传给所有后续分镜任务。每次直接执行当前任务。"
                        if direct_storyboards
                        else "先完成 S01 并确认它为总风格锚点，再把锚点上传给所有后续分镜任务。每次只复制当前任务的提示词。"
                    )
                ),
                "",
                *storyboard_sections,
                "",
                (
                    "全部图片直接写入清单中的目标路径，再运行 inspect_direct_storyboards.py 并逐张做视觉验收。"
                    if direct_storyboards
                    else "全部下载后，把文件放入分镜下载目录并按任务名重命名，再由本地导入脚本校验和复制。"
                ),
            ]
        ).rstrip() + "\n"

        video_guide = "\n".join(
            [
                f"# {project_data.get('title')} · 手动视频生成指导",
                "",
                "## 边界",
                "",
                "此流程替代 Browser / Computer Use。用户亲自在 Google Flow 或 Gemini 中登录、上传、粘贴、确认费用、提交和下载；Codex 只生成任务包、接收下载文件、校验并本地合成。",
                "",
                "## 开始前",
                "",
                f"- 服务：{generation.get('provider')}；模型：{generation.get('model')}。",
                f"- 画幅：{project_data.get('aspect_ratio')}；输出数：{generation.get('outputs_per_request')}。",
                f"- 文字策略：{text_mode}；请求语言：{text_language_requested}；解析语言：{text_language}。",
                (
                    "- 每段严格上传 3 张图文一体参考帧，顺序为 opening → middle → closing；不再额外上传全局风格锚点。"
                    if reference_pack_mode in {"three-frame", "three-frame-integrated"}
                    else (
                        "- 每段严格上传 2 张图文一体参考帧，顺序为 opening → closing；中间节拍由动作合同驱动，不再生成或上传中间帧。"
                        if reference_pack_mode == "first-last"
                        else "- 按任务清单上传总风格锚点和该段关键帧。"
                    )
                ),
                f"- 已批准视频预算上限：{generation.get('credit_budget')} {generation.get('budget_unit')}；当前已用：{generation.get('credits_spent')}。",
                "- 以页面显示的实时费用为准。超过清单预算或需要额外重试时停止并重新确认。",
                "- 必须先完成全部 image2 分镜、通过直接分镜检查并完成视觉验收。",
                (
                    "- 提交视频前必须运行 `python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate video-generation`，且报告必须为 PASS。"
                    if schema_version in {"1.5", "1.6"}
                    else ""
                ),
                "",
                "## 逐段任务",
                "",
                *video_sections,
                "",
                "## 下载与本地合成",
                "",
                f"1. 将视频放入 `{handoff.get('video_download_dir')}`，严格使用 V01/V02/V03 指定文件名。",
                "2. 先运行下载导入脚本的 dry-run；全部画幅、时长和文件数量通过后，再使用 `--apply`。脚本只复制，不移动或删除原下载。",
                "3. 对导入片段生成 review sheet 并按 QA rubric 检查；不合格片段只修该段。",
                "4. 运行 assemble 阶段校验，再按 manifest 顺序合成最终视频。",
                "",
                "```bash",
                "python3 scripts/ingest_generated_media.py /absolute/path/to/project.json --phase clips",
                "python3 scripts/ingest_generated_media.py /absolute/path/to/project.json --phase clips --apply",
                "python3 scripts/validate_project.py /absolute/path/to/project.json --stage assemble",
                (
                    "python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate assembly"
                    if schema_version in {"1.5", "1.6"}
                    else ""
                ),
                "python3 scripts/assemble_project.py /absolute/path/to/project.json",
                "```",
            ]
        ).rstrip() + "\n"

        reference_packs = []
        if reference_pack_mode in {"three-frame", "three-frame-integrated", "first-last"}:
            frame_roles = (
                ["opening", "closing"]
                if reference_pack_mode == "first-last"
                else ["opening", "middle", "closing"]
            )
            reference_packs = [
                {
                    "clip_id": task["id"],
                    "frame_roles": frame_roles,
                    "frames": task["attachments"],
                    "video_prompt_file": task["prompt_file"],
                }
                for task in video_tasks
            ]

        download_manifest = {
            "schema_version": "1.0",
            "project_slug": project_data.get("slug"),
            "filename_policy": handoff.get("filename_policy"),
            "storyboard_delivery_mode": "direct-workspace" if direct_storyboards else "manual-download",
            "text_mode": text_mode,
            "text_language": text_language,
            "text_language_requested": text_language_requested,
            "text_language_resolved": text_language,
            "storyboards": storyboard_tasks,
            "clips": video_tasks,
            "reference_packs": reference_packs,
        }

        for path in output_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
        storyboard_download_dir.mkdir(parents=True, exist_ok=True)
        video_download_dir.mkdir(parents=True, exist_ok=True)
        storyboard_script_path.write_text(storyboard_script, encoding="utf-8")
        video_guide_path.write_text(video_guide, encoding="utf-8")
        download_manifest_path.write_text(
            json.dumps(download_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "storyboard_script": str(storyboard_script_path),
                "video_generation_guide": str(video_guide_path),
                "download_manifest": str(download_manifest_path),
                "storyboard_tasks": len(storyboard_tasks),
                "video_tasks": len(video_tasks),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
