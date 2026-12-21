#!/usr/bin/env python3
"""Scaffold one approval gate of a manual-guided Vox editorial B-roll pack."""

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
    parser.add_argument("project", type=Path, help="Path to broll-pack.json")
    parser.add_argument("--gate", type=int, choices=(1, 2, 3), required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def load_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"B-roll pack does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("B-roll pack root must be an object")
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


def require_text(container: dict[str, Any], key: str, label: str) -> str:
    value = container.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{key} must be a non-empty string")
    return value.strip()


def bullet(values: list[Any]) -> str:
    return "、".join(str(value) for value in values)


def item_duration(data: dict[str, Any], item: dict[str, Any]) -> float:
    return float(item.get("duration_seconds", data["delivery"]["duration_seconds"]))


def resolved_theme(data: dict[str, Any]) -> dict[str, Any] | None:
    style = data["style"]
    theme_id = style.get("theme_id")
    if not theme_id:
        return None
    return resolve_theme(theme_id, "b-roll-template", data["pack"]["aspect_ratio"])["style"]


def post_text_summary(item: dict[str, Any]) -> str:
    overlays = item.get("post_text", [])
    if not overlays:
        return "无；画面保持无字"
    return "；".join(
        f"{entry['start_seconds']:g}–{entry['end_seconds']:g}s《{entry['text']}》"
        for entry in overlays
    )


def write_outputs(outputs: dict[Path, str], overwrite: bool) -> None:
    existing = [path for path in outputs if path.exists()]
    if existing and not overwrite:
        raise ValueError("output exists; pass --overwrite to replace: " + ", ".join(str(path) for path in existing))
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.rstrip() + "\n", encoding="utf-8")


def validate_first(project_path: Path, gate: int) -> None:
    validator = Path(__file__).resolve().with_name("validate_broll_pack.py")
    result = subprocess.run(
        [sys.executable, str(validator), str(project_path), "--stage", f"gate{gate}"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise ValueError(f"B-roll pack validation failed before scaffolding:\n{message}")


def gate1_outputs(base: Path, data: dict[str, Any]) -> dict[Path, str]:
    pack = data["pack"]
    handoff = data["handoff"]
    narrative = data.get("narrative", {})
    total_duration = data["delivery"].get(
        "total_duration_seconds",
        sum(item_duration(data, item) for item in data["items"]),
    )
    lines = [
        f"# Gate 1 · {pack['title']} 视觉隐喻审批",
        "",
        f"- 交付：{pack['aspect_ratio']} / 总计 {total_duration:g} 秒 / {data['delivery']['audio']} audio",
        f"- 叙事弧：{narrative.get('arc', 'single-metaphor')}；中心结论：{narrative.get('central_claim', '见逐条含义')}",
        f"- 主题：{data['style'].get('theme_id', 'legacy-unset')}；锁：{data['style'].get('theme_prompt_signature', 'legacy-two-lock')}",
        "- 本阶段只审批隐喻、物件、色彩与组装顺序；不得生成图片或视频。",
        "- 批量可部分通过；只把明确通过的 ID 标为 `approvals.metaphor: approved`。",
        "",
    ]
    facts = narrative.get("fact_table", [])
    if facts:
        lines.extend(["## 事实表", ""])
        for fact in facts:
            lines.append(
                f"- `{fact['id']}` [{fact['status']}] {fact['claim']}（来源：{fact['source']}）"
            )
        lines.append("")
    for index, item in enumerate(data["items"], start=1):
        palette = item["palette"]
        lines.extend(
            [
                f"## {index:02d} · {item['id']}",
                "",
                f"- 时长 / 叙事作用：{item_duration(data, item):g} 秒 / {item.get('narrative_role', 'single-metaphor')}",
                f"- 事实引用：{bullet(item.get('fact_refs', [])) or '无，仅作视觉隐喻'}",
                f"- 口播：{item['voiceover']}",
                f"- 核心意思：{item['meaning']}",
                f"- 情绪：{item['emotion']}",
                f"- 视觉命题：{item['visual_thesis']}",
                f"- 动作动词：{item['action_verb']}",
                f"- 关键物件：{bullet(item['objects'])}",
                f"- 色彩：背景 {palette['background_hex']}；点色 {bullet(palette['accent_colors'])}",
                f"- 组装顺序：{' → '.join(item['assembly_order'])}",
                f"- 后期确定性文字：{post_text_summary(item)}",
                f"- 当前状态：{item['approvals']['metaphor']}",
                "",
            ]
        )
    lines.extend(
        [
            "## 回复协议",
            "",
            "请回复全部通过，或列出通过的 ID 与需要修改的 ID。未明确通过的条目不得进入 Gate 2。",
        ]
    )
    return {resolve_output(base, handoff["gate1_proposals"], "handoff.gate1_proposals"): "\n".join(lines)}


def visual_spec(data: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    style = data["style"]
    pack = data["pack"]
    palette = item["palette"]
    theme = resolved_theme(data)
    style_locks = [style["base_prompt_signature"], style["broll_prompt_signature"]]
    if theme:
        style_locks.append(theme["prompt_signature"])
    spec = {
        "id": item["id"],
        "duration_seconds": item_duration(data, item),
        "narrative_role": item.get("narrative_role", "single-metaphor"),
        "fact_refs": item.get("fact_refs", []),
        "script_meaning": item["meaning"],
        "voiceover_context": item["voiceover"],
        "visual_metaphor": item["visual_thesis"],
        "emotion": item["emotion"],
        "action_verb": item["action_verb"],
        "aspect_ratio": pack["aspect_ratio"],
        "target_resolution": pack["target_resolution"],
        "style_locks": style_locks,
        "visual_identity": style["visual_identity"],
        "palette": palette,
        "materials": style["materials"],
        "elements": [
            {
                "id": f"group-{index + 1:02d}",
                "what": value,
                "role": "approved explanatory paper group",
                "motion_order": index + 1,
            }
            for index, value in enumerate(item["assembly_order"])
        ],
        "composition": {
            "focal_rule": "one dominant visual relationship readable without text",
            "safe_area": "keep critical objects inside the middle 80 percent",
            "negative_space": "preserve a clean flat color field around separable groups",
            "final_frame": item["visual_thesis"],
        },
        "motion_grammar": style["motion_grammar"],
        "avoid": style["negative_prompt"],
        "post_text": item.get("post_text", []),
    }
    if theme:
        spec["theme"] = {
            "id": style["theme_id"],
            "idiom": theme["idiom"],
            "palette": theme["palette"],
            "typography_policy": theme["typography_policy"],
            "finish": theme["finish"],
            "mood": theme["mood"],
            "composition": theme["composition"],
            "materials": theme["materials"],
            "evidence_objects": theme["evidence_objects"],
            "avoid": theme["negative_prompt"],
            "distinctiveness": theme["distinctiveness"],
        }
    return spec


def still_prompt(data: dict[str, Any], item: dict[str, Any]) -> str:
    pack = data["pack"]
    style = data["style"]
    palette = item["palette"]
    theme = resolved_theme(data)
    lines = [
            f"# {item['id']} · approved final still prompt",
            "",
            style["base_prompt_signature"],
            style["broll_prompt_signature"],
    ]
    if theme:
        distinctiveness = render_distinctiveness_contract(
            theme,
            application_scope="the full B-roll paper world while preserving the approved visual metaphor",
            minimum_required=3,
            typography_mode="deterministic post only; generated media must remain free of invented text",
        )
        lines.extend([theme["prompt_signature"], distinctiveness[0]])
    lines.extend(
        [
            "",
            f"Use case: editorial B-roll final still for a {pack['aspect_ratio']} image-to-video asset.",
            f"Primary visual thesis: {item['visual_thesis']}",
            f"Meaning to preserve without text: {item['meaning']}",
            f"Scene: perfectly flat {palette['background_hex']} uncoated paper field with subtle fiber.",
            f"Objects: {bullet(item['objects'])}.",
            f"Composition: one dominant metaphor, 3–6 separable paper groups, critical objects inside the middle 80 percent, clean negative space, exact {pack['aspect_ratio']} framing.",
            f"Style and materials: {style['visual_identity']}; {bullet(style['materials'])}.",
            f"Accent colors: {bullet(palette['accent_colors'])}.",
            f"The completed frame must support this assembly order: {' → '.join(item['assembly_order'])}.",
            f"Avoid: {bullet(style['negative_prompt'])}.",
            "Do not add any unlisted object. Produce one completed still, not a contact sheet or storyboard grid.",
        ]
    )
    if theme:
        lines[lines.index(f"Accent colors: {bullet(palette['accent_colors'])}.") + 1:lines.index(f"Accent colors: {bullet(palette['accent_colors'])}.") + 1] = [
            f"Theme: {theme['idiom']}; {theme['palette_description']}; {theme['finish']}; mood {theme['mood']}.",
            f"Theme composition: {theme['composition']}.",
            f"Theme materials and evidence language: {bullet(theme['materials'])}; {bullet(theme['evidence_objects'])}.",
            "Theme distinctiveness — prevent convergence with neighboring presets:",
            *distinctiveness[1:],
            f"Post typography reference only; do not render it in generated media: {theme['distinctiveness']['typography_signature']}",
            f"Theme avoid: {bullet(theme['negative_prompt'])}.",
            "TEXT_POLICY_LOCK:post-deterministic — generate no readable text, pseudo-characters, captions, labels, logos or watermarks; leave approved post-text zones clean.",
        ]
    return "\n".join(lines)


def gate2_outputs(base: Path, data: dict[str, Any]) -> dict[Path, str]:
    handoff = data["handoff"]
    approved = [item for item in data["items"] if item["approvals"]["metaphor"] == "approved"]
    outputs: dict[Path, str] = {}
    checklist = [
        "# Gate 2 · 静帧生成与审批清单",
        "",
        "只处理 Gate 1 已通过的条目。文件通过技术检查后仍需逐张视觉验收。",
        "",
    ]
    for item in approved:
        artifacts = item["artifacts"]
        spec_path = resolve_output(base, artifacts["visual_spec"], f"{item['id']}.artifacts.visual_spec")
        prompt_path = resolve_output(base, artifacts["still_prompt"], f"{item['id']}.artifacts.still_prompt")
        outputs[spec_path] = json.dumps(visual_spec(data, item), ensure_ascii=False, indent=2)
        outputs[prompt_path] = still_prompt(data, item)
        checklist.extend(
            [
                f"## {item['id']}",
                "",
                f"- Visual spec：`{artifacts['visual_spec']}`",
                f"- Still prompt：`{artifacts['still_prompt']}`",
                f"- 通过后保存为：`{artifacts['approved_still']}`",
                "- 验收：隐喻一眼可读；3–6 个大组；无假字/Logo/UI；色场、半调、描边、纸影统一；构图与画幅正确。",
                "",
            ]
        )
    checklist.extend(
        [
            f"视觉结论写入：`{handoff['gate2_qa']}`",
            *(
                [
                    "每个通过的条目只能写一条终态：`<item-id>: still=approved`；"
                    "重复、rejected 与 approved 冲突均会阻断 Gate 3。"
                ]
                if data.get("schema_version") == "1.2"
                else []
            ),
            "只有完成视觉验收的 ID 才能设为 `approvals.still: approved`。",
        ]
    )
    outputs[resolve_output(base, handoff["gate2_checklist"], "handoff.gate2_checklist")] = "\n".join(checklist)
    return outputs


def video_prompt(data: dict[str, Any], item: dict[str, Any]) -> str:
    pack = data["pack"]
    style = data["style"]
    palette = item["palette"]
    theme = resolved_theme(data)
    duration = item_duration(data, item)
    lines = [
            style["base_prompt_signature"],
            style["broll_prompt_signature"],
    ]
    if theme:
        distinctiveness = render_distinctiveness_contract(
            theme,
            application_scope="the accepted B-roll paper groups and background; preserve the approved final composition",
            minimum_required=3,
            typography_mode="preserve deterministic post zones; do not create or animate text",
        )
        lines.extend([theme["prompt_signature"], distinctiveness[0]])
    lines.extend(
        [
            "",
            f"Create one {duration:g}-second silent editorial paper-collage B-roll clip in exact {pack['aspect_ratio']} framing.",
            f"Use Image 1 as the exact empty {palette['background_hex']} first frame and Image 2 as the exact approved completed last frame.",
            "Keep one continuous locked-off shot. Assemble the scene one physical paper group at a time with crisp stop-motion timing:",
            " → ".join(item["assembly_order"]) + ".",
            "Timing lock: hold Image 1 unchanged for the first 10 percent; assemble the named groups separately across the middle 70 percent; hold Image 2 completely still for the final 20 percent.",
            f"Motion grammar: {bullet(style['motion_grammar'])}.",
            "Every named group enters as one coherent rigid paper unit with one distinct slide, unfold, stitch or place action, makes brief physical contact, adds at most one restrained micro-rebound, presses flat, settles and locks before the next group appears.",
            "End by holding Image 2's completed composition. Preserve its objects, positions, palette, halftone dots, cream keylines, cut edges, paper grain and shadows.",
            f"Text policy: {data.get('narrative', {}).get('text_policy', 'visual-only')}. Leave clean reserved space for these post overlays: {post_text_summary(item)}. Do not generate substitute lettering.",
            "Material provenance lock: paper stock, aging intensity, grain, wrinkles and stains must come only from Image 2 and the selected registered theme. Never substitute unapproved kraft paper, yellowing, dirt, heavy wrinkles or distressed texture; preserve an approved aged/newsprint finish when the selected theme requires it.",
            f"Pack avoid: {bullet(style['negative_prompt'])}.",
            "Stability contract: locked camera, one continuous shot, flat rigid paper groups, approved objects only, clean reserved text space, and silent delivery.",
        ]
    )
    if theme:
        lines[4:4] = [
            f"Theme art direction: {theme['idiom']}; {theme['palette_description']}; {theme['finish']}; mood {theme['mood']}.",
            "Theme distinctiveness — keep every accepted marker stable during motion:",
            *distinctiveness[1:],
            f"Theme motion: {bullet(theme['motion_grammar'])}. Apply its {theme['motion_energy']} energy through paper groups while keeping the camera locked and the shot continuous.",
            "Theme stability: preserve the registered palette, material finish, flat-paper depth and composition while one declared group moves and settles at a time.",
            f"Theme avoid: {bullet(theme['negative_prompt'])}.",
        ]
    return "\n".join(lines)


def gate3_outputs(base: Path, data: dict[str, Any]) -> dict[Path, str]:
    handoff = data["handoff"]
    generation = data["generation"]
    pack = data["pack"]
    delivery = data["delivery"]
    approved = [item for item in data["items"] if item["approvals"]["still"] == "approved"]
    outputs: dict[Path, str] = {}
    jobs: list[dict[str, Any]] = []
    guide = [
        f"# Gate 3 · {data['pack']['title']} 手动视频生成指南",
        "",
        f"- Provider / model：{generation['provider']} / {generation['model']}",
        f"- 交付：{pack['aspect_ratio']} / 总计 {delivery.get('total_duration_seconds', sum(item_duration(data, item) for item in data['items'])):g} 秒 / {delivery['fps']} fps / 无声 {delivery['container']}",
        f"- 预算：{generation['budget']} {generation['budget_unit']}；已记录支出 {generation['spent']}；每次生成 {generation['cost_per_generation']}（0 表示尚未从 UI 确认）",
        "- 浏览器自动化：disabled；用户在提交前亲自核对当前 UI 的模型、时长、画幅和价格。",
        "",
    ]
    enhanced_qa = data.get("schema_version") == "1.2"
    for item in approved:
        artifacts = item["artifacts"]
        prompt = video_prompt(data, item)
        prompt_path = resolve_output(base, artifacts["video_prompt"], f"{item['id']}.artifacts.video_prompt")
        outputs[prompt_path] = prompt
        job = {
            "id": item["id"],
            "provider": generation["provider"],
            "model": generation["model"],
            "manual_submission_required": True,
            "prompt_file": artifacts["video_prompt"],
            "image": [artifacts["empty_first_frame"], artifacts["approved_still"]],
            "output": artifacts["output_video"],
            "aspect_ratio": pack["aspect_ratio"],
            "duration_seconds": item_duration(data, item),
            "audio": delivery["audio"],
        }
        if enhanced_qa:
            job["qa_artifacts"] = {
                "actual_first_frame": artifacts["actual_first_frame"],
                "contact_sheet": artifacts["contact_sheet"],
                "actual_last_frame": artifacts["actual_last_frame"],
                "end_frame_comparison": artifacts["end_frame_comparison"],
                "decision_log": handoff["gate3_qa"],
            }
        jobs.append(job)
        item_guide = [
            f"## {item['id']}",
            "",
            f"0. 在页面中选择 {item_duration(data, item):g} 秒；每次生成前核对可见价格。",
            f"1. 准备与背景色一致的空首帧：`{artifacts['empty_first_frame']}`。",
            f"2. 上传已批准尾帧：`{artifacts['approved_still']}`。",
            f"3. 粘贴：`{artifacts['video_prompt']}`。",
            f"4. 下载并保留原件；无声交付目标：`{artifacts['output_video']}`。",
        ]
        if enhanced_qa:
            item_guide.extend(
                [
                    f"5. 保存实际首帧：`{artifacts['actual_first_frame']}`；逐秒检查：`{artifacts['contact_sheet']}`。",
                    f"6. 保存实际末帧：`{artifacts['actual_last_frame']}`；生成批准静帧对照：`{artifacts['end_frame_comparison']}`。",
                    f"7. 在 `{handoff['gate3_qa']}` 中只写一条终态："
                    f"`{item['id']}: video=accepted`；重复或冲突终态会阻断交付，"
                    "带瑕疵通过理由写在其他非终态说明行。",
                ]
            )
        else:
            item_guide.append(
                f"5. 逐秒检查 `{artifacts['contact_sheet']}`，并比较批准静帧与实际末帧。"
            )
        item_guide.append("")
        guide.extend(item_guide)
    guide.extend(
        [
            f"逐条 QA 写入：`{handoff['gate3_qa']}`。",
            *(
                ["schema 1.2 每个 accepted ID 必须恰好一条 `<item-id>: video=accepted` 终态。"]
                if enhanced_qa
                else []
            ),
            "只重跑失败的 ID；完成运动 QA 和末帧对照后，才设为 `approvals.video: accepted`。",
        ]
    )
    jobs_payload = {
        "schema_version": "1.1" if enhanced_qa else "1.0",
        "manual_submission_required": True,
        "browser_automation": "disabled",
        "jobs": jobs,
    }
    outputs[resolve_output(base, handoff["gate3_jobs"], "handoff.gate3_jobs")] = json.dumps(
        jobs_payload, ensure_ascii=False, indent=2
    )
    outputs[resolve_output(base, handoff["video_generation_guide"], "handoff.video_generation_guide")] = "\n".join(guide)
    return outputs


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    base = project_path.parent
    try:
        validate_first(project_path, args.gate)
        data = load_object(project_path)
        if args.gate == 1:
            outputs = gate1_outputs(base, data)
        elif args.gate == 2:
            outputs = gate2_outputs(base, data)
        else:
            outputs = gate3_outputs(base, data)
        write_outputs(outputs, args.overwrite)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "scaffolded",
                "gate": args.gate,
                "outputs": [str(path) for path in outputs],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
