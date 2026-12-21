#!/usr/bin/env python3
"""Replay the B-roll gate contract against the bundled example fixture."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = ROOT / "scripts" / "validate_broll_pack.py"
SCAFFOLDER = ROOT / "scripts" / "scaffold_broll_pack.py"
FIXTURE = ROOT / "examples" / "broll-pack-example.json"


def run(*args: str, expect: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if result.returncode != expect:
        raise AssertionError(
            f"unexpected exit {result.returncode}, expected {expect}: {' '.join(args)}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    return result


def assert_contains(path: Path, expected: str, unexpected: str | None = None) -> None:
    text = path.read_text(encoding="utf-8")
    if expected not in text:
        raise AssertionError(f"{path} does not contain {expected!r}")
    if unexpected is not None and unexpected in text:
        raise AssertionError(f"{path} unexpectedly contains {unexpected!r}")


def write_fixture(path: Path, content: bytes = b"fixture") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def make_image(path: Path, size: str = "180x320") -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the B-roll regression test")
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c=#E8DFC8:s={size}",
            "-frames:v",
            "1",
            "-y",
            str(path),
        ],
        check=True,
    )


def make_video(path: Path, duration: float) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the B-roll regression test")
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=#202020:s=1080x1920:r=24",
            "-t",
            str(duration),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "40",
            "-pix_fmt",
            "yuv420p",
            "-y",
            str(path),
        ],
        check=True,
    )


def make_multiframe_png_stream(path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssertionError("ffmpeg is required for the B-roll regression test")
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=#E8DFC8:s=180x320:r=2",
            "-frames:v",
            "2",
            "-c:v",
            "png",
            "-f",
            "image2pipe",
            "-y",
            str(path),
        ],
        check=True,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="vox-broll-test-") as temp:
        project_dir = Path(temp)
        project = project_dir / "broll-pack.json"
        shutil.copy2(FIXTURE, project)

        run(str(VALIDATOR), str(project), "--stage", "gate1")
        run(str(SCAFFOLDER), str(project), "--gate", "1")
        assert_contains(project_dir / "broll" / "gate-1-metaphors.md", "broll-01", "browser automation")
        assert_contains(project_dir / "broll" / "gate-1-metaphors.md", "broll-02")

        run(str(VALIDATOR), str(project), "--stage", "gate2")
        run(str(SCAFFOLDER), str(project), "--gate", "2")
        assert (project_dir / "broll" / "broll-01" / "visual-spec.json").is_file()
        assert (project_dir / "broll" / "broll-01" / "still-prompt.md").is_file()
        assert not (project_dir / "broll" / "broll-02" / "visual-spec.json").exists()
        assert_contains(project_dir / "broll" / "broll-01" / "still-prompt.md", "VOX_CORE_LOCK")
        assert_contains(project_dir / "broll" / "broll-01" / "still-prompt.md", "BROLL_STYLE_LOCK")
        assert_contains(project_dir / "broll" / "broll-01" / "still-prompt.md", "THEME_LOCK:swiss-modern")
        assert_contains(
            project_dir / "broll" / "broll-01" / "still-prompt.md",
            "Post typography reference only",
            "Typography policy:",
        )
        assert_contains(
            project_dir / "broll" / "broll-01" / "still-prompt.md",
            "TEXT_POLICY_LOCK:post-deterministic",
        )
        assert_contains(project_dir / "broll" / "broll-01" / "visual-spec.json", '"post_text"')

        make_image(project_dir / "broll" / "broll-01" / "frames" / "last-frame.png")
        make_image(project_dir / "broll" / "broll-01" / "frames" / "first-frame.png")
        missing_gate2 = json.loads(project.read_text(encoding="utf-8"))
        missing_gate2["handoff"]["gate2_qa"] = "broll/missing-gate-2-qa.md"
        missing_gate2_project = project_dir / "missing-gate2-pack.json"
        missing_gate2_project.write_text(
            json.dumps(missing_gate2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        missing_gate2_result = run(
            str(VALIDATOR), str(missing_gate2_project), "--stage", "gate3", expect=1
        )
        if "gate2_qa" not in missing_gate2_result.stderr:
            raise AssertionError("Gate 3 must require item-bound Gate 2 QA evidence")
        write_fixture(project_dir / "broll" / "gate-2-qa.md", b"broll-01: still=rejected\n")
        rejected_gate2 = run(str(VALIDATOR), str(project), "--stage", "gate3", expect=1)
        if "still=approved" not in rejected_gate2.stderr:
            raise AssertionError("a rejected Gate 2 decision must not authorize video work")
        write_fixture(project_dir / "broll" / "gate-2-qa.md", b"broll-01: still=approved\n")
        write_fixture(
            project_dir / "broll" / "gate-2-qa.md",
            b"broll-01: still=approved\nbroll-01: still=rejected\n",
        )
        conflicting_gate2 = run(str(VALIDATOR), str(project), "--stage", "gate3", expect=1)
        if "duplicate or conflicting decision" not in conflicting_gate2.stderr:
            raise AssertionError("a correct Gate 2 line must not hide a conflicting terminal decision")
        write_fixture(project_dir / "broll" / "gate-2-qa.md", b"broll-01: still=approved\n")
        fake_media = json.loads(project.read_text(encoding="utf-8"))
        fake_media_path = "broll/broll-01/frames/fake-last-frame.png"
        fake_media["items"][0]["artifacts"]["approved_still"] = fake_media_path
        write_fixture(project_dir / fake_media_path, b"not real media")
        fake_media_project = project_dir / "fake-media-pack.json"
        fake_media_project.write_text(
            json.dumps(fake_media, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        fake_media_result = run(
            str(VALIDATOR), str(fake_media_project), "--stage", "gate3", expect=1
        )
        if "not decodable visual evidence" not in fake_media_result.stderr:
            raise AssertionError("Gate 3 must reject fake bytes masquerading as a still image")
        timed_media_source = project_dir / "broll" / "timed-media.mp4"
        make_video(timed_media_source, 1)
        timed_media = json.loads(project.read_text(encoding="utf-8"))
        timed_still_path = "broll/broll-01/frames/timed-media.png"
        shutil.copyfile(timed_media_source, project_dir / timed_still_path)
        timed_media["items"][0]["artifacts"]["approved_still"] = timed_still_path
        timed_media_project = project_dir / "timed-media-pack.json"
        timed_media_project.write_text(
            json.dumps(timed_media, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        timed_media_result = run(
            str(VALIDATOR), str(timed_media_project), "--stage", "gate3", expect=1
        )
        if "must be a single PNG/JPEG still image" not in timed_media_result.stderr:
            raise AssertionError("Gate 3 must reject timed video bytes disguised with an image suffix")
        multiframe = json.loads(project.read_text(encoding="utf-8"))
        multiframe_path = "broll/broll-01/frames/multiframe.png"
        make_multiframe_png_stream(project_dir / multiframe_path)
        multiframe["items"][0]["artifacts"]["approved_still"] = multiframe_path
        multiframe_project = project_dir / "multiframe-pack.json"
        multiframe_project.write_text(
            json.dumps(multiframe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        multiframe_result = run(
            str(VALIDATOR), str(multiframe_project), "--stage", "gate3", expect=1
        )
        if "must be a single PNG/JPEG still image" not in multiframe_result.stderr:
            raise AssertionError("Gate 3 must reject concatenated multi-frame PNG streams")
        run(str(VALIDATOR), str(project), "--stage", "gate3")
        run(str(SCAFFOLDER), str(project), "--gate", "3")
        jobs = json.loads((project_dir / "broll" / "omni-jobs.json").read_text(encoding="utf-8"))
        if [job["id"] for job in jobs["jobs"]] != ["broll-01"]:
            raise AssertionError("Gate 3 must include only still-approved items")
        if jobs.get("schema_version") != "1.1":
            raise AssertionError("schema 1.2 packs must emit the enhanced Gate 3 job schema")
        if not jobs.get("manual_submission_required") or jobs.get("browser_automation") != "disabled":
            raise AssertionError("Gate 3 must preserve manual-guided submission boundaries")
        if jobs["jobs"][0]["duration_seconds"] != 5:
            raise AssertionError("Gate 3 must use each item's explicit duration")
        expected_qa = {
            "actual_first_frame": "broll/broll-01/actual-first-frame.png",
            "contact_sheet": "broll/broll-01/contact-sheet.jpg",
            "actual_last_frame": "broll/broll-01/actual-last-frame.png",
            "end_frame_comparison": "broll/broll-01/end-frame-comparison.jpg",
            "decision_log": "broll/gate-3-qa.md",
        }
        if jobs["jobs"][0].get("qa_artifacts") != expected_qa:
            raise AssertionError("Gate 3 job must expose the complete schema 1.2 QA evidence contract")
        video_prompt = (project_dir / "broll" / "broll-01" / "video-prompt.md").read_text(encoding="utf-8").lower()
        for required in (
            "brief physical contact",
            "micro-rebound",
            "presses flat",
            "material provenance lock",
            "pack avoid:",
            "theme avoid:",
        ):
            if required not in video_prompt:
                raise AssertionError(f"B-roll prompt is missing required physical/material lock: {required}")
        for risky in ("snap zoom", "quick zoom", "slam", "whip-pan", "violent whip", "sudden punch-in"):
            if risky in video_prompt:
                raise AssertionError(f"B-roll prompt contains risky motion language: {risky}")

        mismatched = json.loads(project.read_text(encoding="utf-8"))
        mismatched["items"][0]["assembly_order"][-1] = "未批准的新物件"
        mismatch_project = project_dir / "mismatched-pack.json"
        mismatch_project.write_text(json.dumps(mismatched, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mismatch_result = run(str(VALIDATOR), str(mismatch_project), "--stage", "gate1", expect=1)
        if "exactly the approved objects" not in mismatch_result.stderr:
            raise AssertionError("validator must reject assembly groups outside the approved object set")

        collision = json.loads(project.read_text(encoding="utf-8"))
        collision["items"][1]["artifacts"]["video_prompt"] = collision["items"][0]["artifacts"]["video_prompt"]
        collision_project = project_dir / "collision-pack.json"
        collision_project.write_text(
            json.dumps(collision, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        collision_result = run(str(VALIDATOR), str(collision_project), "--stage", "gate1", expect=1)
        if "artifact path collision" not in collision_result.stderr:
            raise AssertionError("schema 1.2 must reject cross-item artifact path aliases")

        case_alias = json.loads(project.read_text(encoding="utf-8"))
        case_alias["items"][1]["artifacts"]["video_prompt"] = (
            case_alias["items"][0]["artifacts"]["video_prompt"].replace(
                "video-prompt.md", "VIDEO-PROMPT.MD"
            )
        )
        case_alias_project = project_dir / "case-alias-pack.json"
        case_alias_project.write_text(
            json.dumps(case_alias, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        case_alias_result = run(
            str(VALIDATOR), str(case_alias_project), "--stage", "gate1", expect=1
        )
        if "artifact path collision" not in case_alias_result.stderr:
            raise AssertionError("schema 1.2 must reject case-insensitive artifact aliases")

        outside_root = json.loads(project.read_text(encoding="utf-8"))
        outside_root["items"][0]["artifacts"]["video_prompt"] = "outside-broll/video-prompt.md"
        outside_root_project = project_dir / "outside-root-pack.json"
        outside_root_project.write_text(
            json.dumps(outside_root, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        outside_root_result = run(
            str(VALIDATOR), str(outside_root_project), "--stage", "gate1", expect=1
        )
        if "must stay under handoff.root" not in outside_root_result.stderr:
            raise AssertionError("schema 1.2 artifacts must remain inside handoff.root")

        outside_dir = project_dir / "outside-root"
        outside_dir.mkdir()
        link_path = project_dir / "broll" / "link"
        link_path.symlink_to(Path("..") / "outside-root", target_is_directory=True)
        handoff_escape = json.loads(project.read_text(encoding="utf-8"))
        handoff_escape["handoff"]["gate1_proposals"] = "broll/link/gate-1.md"
        handoff_escape_project = project_dir / "handoff-escape-pack.json"
        handoff_escape_project.write_text(
            json.dumps(handoff_escape, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        handoff_escape_result = run(
            str(VALIDATOR), str(handoff_escape_project), "--stage", "gate1", expect=1
        )
        if "symlink escape" not in handoff_escape_result.stderr:
            raise AssertionError("handoff paths must not escape handoff.root through a parent symlink")

        invalid = json.loads(project.read_text(encoding="utf-8"))
        invalid["items"][1]["approvals"]["video"] = "accepted"
        invalid_project = project_dir / "invalid-pack.json"
        invalid_project.write_text(json.dumps(invalid, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(VALIDATOR), str(invalid_project), "--stage", "gate3"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 or "before the still" not in result.stderr:
            raise AssertionError("validator must reject a video accepted before still approval")

        deliverable = json.loads(project.read_text(encoding="utf-8"))
        deliverable["items"] = deliverable["items"][:1]
        deliverable["delivery"]["total_duration_seconds"] = 5
        deliverable["items"][0]["approvals"]["video"] = "accepted"
        deliverable["generation"].update({"budget": 15, "spent": 15, "retry_allowance": 0})
        deliverable_project = project_dir / "deliverable-pack.json"
        deliverable_project.write_text(
            json.dumps(deliverable, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        missing_evidence = run(
            str(VALIDATOR), str(deliverable_project), "--stage", "deliver", expect=1
        )
        if "accepted delivery evidence" not in missing_evidence.stderr or "gate3_qa" not in missing_evidence.stderr:
            raise AssertionError("delivery must fail closed when schema 1.2 evidence files are missing")
        artifacts = deliverable["items"][0]["artifacts"]
        for field in (
            "contact_sheet",
            "actual_first_frame",
            "actual_last_frame",
            "end_frame_comparison",
        ):
            make_image(project_dir / artifacts[field])
        write_fixture(
            project_dir / deliverable["handoff"]["gate3_qa"],
            b"broll-01: video=rejected\n",
        )
        rejected_gate3 = run(
            str(VALIDATOR), str(deliverable_project), "--stage", "deliver", expect=1
        )
        if "video=accepted" not in rejected_gate3.stderr:
            raise AssertionError("a rejected Gate 3 decision must not authorize delivery")
        write_fixture(project_dir / deliverable["handoff"]["gate3_qa"], b"ok\n")
        generic_qa = run(
            str(VALIDATOR), str(deliverable_project), "--stage", "deliver", expect=1
        )
        if "video=accepted" not in generic_qa.stderr:
            raise AssertionError("delivery QA must name every accepted B-roll item")
        write_fixture(
            project_dir / deliverable["handoff"]["gate3_qa"],
            b"broll-01: video=accepted\n",
        )
        write_fixture(
            project_dir / deliverable["handoff"]["gate3_qa"],
            b"broll-01: video=accepted\nbroll-01: video=rejected\n",
        )
        conflicting_gate3 = run(
            str(VALIDATOR), str(deliverable_project), "--stage", "deliver", expect=1
        )
        if "duplicate or conflicting decision" not in conflicting_gate3.stderr:
            raise AssertionError("a correct Gate 3 line must not hide a conflicting terminal decision")
        write_fixture(
            project_dir / deliverable["handoff"]["gate3_qa"],
            b"broll-01: video=accepted\n",
        )
        write_fixture(project_dir / artifacts["output_video"], b"")
        empty_evidence = run(
            str(VALIDATOR), str(deliverable_project), "--stage", "deliver", expect=1
        )
        if "non-empty accepted delivery evidence" not in empty_evidence.stderr:
            raise AssertionError("delivery must reject an empty file masquerading as accepted evidence")
        make_video(project_dir / artifacts["output_video"], 5)
        run(str(VALIDATOR), str(deliverable_project), "--stage", "deliver")

        legacy_dir = project_dir / "legacy"
        legacy_dir.mkdir()
        legacy = json.loads(project.read_text(encoding="utf-8"))
        legacy["schema_version"] = "1.1"
        for item in legacy["items"]:
            for field in ("actual_first_frame", "actual_last_frame", "end_frame_comparison"):
                item["artifacts"].pop(field)
        legacy_project = legacy_dir / "broll-pack.json"
        legacy_project.write_text(json.dumps(legacy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        run(str(VALIDATOR), str(legacy_project), "--stage", "gate3")
        run(str(SCAFFOLDER), str(legacy_project), "--gate", "3")
        legacy_jobs = json.loads((legacy_dir / "broll" / "omni-jobs.json").read_text(encoding="utf-8"))
        if legacy_jobs.get("schema_version") != "1.0":
            raise AssertionError("schema 1.1 packs must retain the legacy Gate 3 job schema")
        if "qa_artifacts" in legacy_jobs["jobs"][0]:
            raise AssertionError("schema 1.1 jobs must retain their original shape")
        assert_contains(legacy_dir / "broll" / "video-generation-guide.md", "逐秒检查", "legacy-unset")

        legacy_mismatch = json.loads(json.dumps(legacy))
        legacy_mismatch["items"][0]["assembly_order"][-1] = "historically-allowed-different-object"
        legacy_mismatch_path = legacy_dir / "mismatched-1.1.json"
        legacy_mismatch_path.write_text(
            json.dumps(legacy_mismatch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        run(str(VALIDATOR), str(legacy_mismatch_path), "--stage", "gate1")

        legacy10_dir = project_dir / "legacy-1.0"
        legacy10_dir.mkdir()
        legacy10 = json.loads(project.read_text(encoding="utf-8"))
        legacy10["schema_version"] = "1.0"
        legacy10.pop("narrative")
        legacy10["delivery"].pop("total_duration_seconds")
        for field in ("theme_registry_version", "theme_id", "theme_prompt_signature"):
            legacy10["style"].pop(field)
        for item in legacy10["items"]:
            for field in ("duration_seconds", "narrative_role", "fact_refs", "post_text"):
                item.pop(field)
            for field in ("actual_first_frame", "actual_last_frame", "end_frame_comparison"):
                item["artifacts"].pop(field)
        legacy10_project = legacy10_dir / "broll-pack.json"
        legacy10_project.write_text(
            json.dumps(legacy10, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        run(str(VALIDATOR), str(legacy10_project), "--stage", "gate3")
        run(str(SCAFFOLDER), str(legacy10_project), "--gate", "3")
        legacy10_jobs = json.loads(
            (legacy10_dir / "broll" / "omni-jobs.json").read_text(encoding="utf-8")
        )
        if legacy10_jobs.get("schema_version") != "1.0" or "qa_artifacts" in legacy10_jobs["jobs"][0]:
            raise AssertionError("real schema 1.0 shape must retain the legacy Gate 3 job contract")

        schema_dir = ROOT / "references"
        facade = json.loads((schema_dir / "broll-template-schema.json").read_text(encoding="utf-8"))
        expected_refs = {
            "broll-template-schema-1.0.json",
            "broll-template-schema-1.1.json",
            "broll-template-schema-1.2.json",
        }
        if {entry.get("$ref") for entry in facade.get("oneOf", [])} != expected_refs:
            raise AssertionError("the canonical B-roll schema must dispatch all three compatible versions")
        for version in ("1.0", "1.1", "1.2"):
            versioned = json.loads(
                (schema_dir / f"broll-template-schema-{version}.json").read_text(encoding="utf-8")
            )
            if versioned.get("properties", {}).get("schema_version", {}).get("const") != version:
                raise AssertionError(f"versioned B-roll schema {version} does not lock its own version")

    print("B-roll workflow fixture replay passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
