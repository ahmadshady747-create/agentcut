"""Batch Production Runner for AgentCut v4.7.0.

Executes multiple `autopilot_produce` jobs sequentially (safe for constrained
CPU/RAM machines without parallel Chromium OOM spikes), optionally exports
portable `.zip` project bundles per job, and writes a structured `batch_report.json`.
"""
from __future__ import annotations

import json
import os
import time
from typing import Any

from .autopilot import autopilot_produce
from .bundle import export_project_bundle


def load_batch_jobs(source: str | list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Load batch job definitions from a Python list, `.json` array, or `.jsonl` file."""
    if isinstance(source, list):
        return [dict(j) for j in source if isinstance(j, dict)]
    path = os.path.abspath(str(source))
    if not os.path.isfile(path):
        raise FileNotFoundError(f"batch manifest not found: {path}")
    raw = open(path, "r", encoding="utf-8").read().strip()
    if not raw:
        return []
    if path.endswith(".jsonl"):
        jobs = []
        for line in raw.splitlines():
            line = line.strip()
            if line:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    jobs.append(obj)
        return jobs
    parsed = json.loads(raw)
    if isinstance(parsed, dict) and isinstance(parsed.get("jobs"), list):
        return [dict(j) for j in parsed["jobs"] if isinstance(j, dict)]
    if isinstance(parsed, list):
        return [dict(j) for j in parsed if isinstance(j, dict)]
    raise ValueError("batch manifest must be a JSON array, {'jobs': [...]}, or JSONL file")


def batch_produce(
    jobs_source: str | list[dict[str, Any]],
    output_dir: str,
    default_options: dict[str, Any] | None = None,
    continue_on_error: bool = True,
    export_bundles: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Run multiple autopilot video production jobs sequentially and write `batch_report.json`."""
    try:
        jobs = load_batch_jobs(jobs_source)
    except Exception as exc:  # noqa: BLE001
        return False, {"code": "INVALID_BATCH_SOURCE", "message": str(exc)}

    if not jobs:
        return False, {"code": "EMPTY_BATCH", "message": "batch jobs list is empty"}

    out_dir = os.path.abspath(output_dir)
    os.makedirs(out_dir, exist_ok=True)
    defaults = dict(default_options or {})

    results: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0
    t_batch_start = time.monotonic()

    for idx, raw_job in enumerate(jobs, 1):
        job_id = str(raw_job.get("id") or f"job_{idx:03d}").strip()
        script_text = str(raw_job.get("script_text") or raw_job.get("script") or "").strip()
        job_dir = os.path.join(out_dir, job_id)
        os.makedirs(job_dir, exist_ok=True)
        out_mp4 = os.path.join(job_dir, f"{job_id}.mp4")
        t0 = time.monotonic()

        if not script_text:
            failed += 1
            results.append({
                "id": job_id,
                "ok": False,
                "code": "EMPTY_SCRIPT",
                "message": "missing script_text",
                "elapsed_sec": 0.0,
            })
            if not continue_on_error:
                break
            continue

        merged = {**defaults, **{k: v for k, v in raw_job.items() if k not in ("id", "script_text", "script")}}
        ok, info = autopilot_produce(
            script_text=script_text,
            output_mp4=out_mp4,
            work_dir=os.path.join(job_dir, "work"),
            title=str(merged.get("title") or ""),
            spec_id=job_id,
            brand_kit=str(merged.get("brand_kit") or "tab_ezzay"),
            format_name=str(merged.get("format_name") or "vertical"),
            voice=merged.get("voice"),
            deepgram_api_key=merged.get("deepgram_api_key"),
            strict_tts=bool(merged.get("strict_tts", False)),
            capture_format=str(merged.get("capture_format") or "jpeg"),
            jpeg_quality=int(merged.get("jpeg_quality", 92)),
            preset=str(merged.get("preset") or "fast"),
            workers=int(merged.get("workers", 1)),
            pipe_mode=bool(merged.get("pipe_mode", False)),
            use_scene_cache=bool(merged.get("use_scene_cache", True)),
            export_srt=bool(merged.get("export_srt", True)),
            export_otio=bool(merged.get("export_otio", False)),
        )

        bundle_path: str | None = None
        if ok and export_bundles and info.get("spec_path") and os.path.isfile(info["spec_path"]):
            with open(info["spec_path"], "r", encoding="utf-8") as sfh:
                spec_obj = json.load(sfh)
            b_out = os.path.join(job_dir, f"{job_id}.bundle.zip")
            ok_b, _ = export_project_bundle(
                spec_obj,
                b_out,
                base_dir=info.get("work_dir"),
                video_path=out_mp4 if os.path.isfile(out_mp4) else None,
                srt_path=info.get("srt_path"),
                otio_path=info.get("otio_path"),
            )
            if ok_b:
                bundle_path = b_out

        elapsed = round(time.monotonic() - t0, 3)
        if ok:
            succeeded += 1
        else:
            failed += 1
        results.append({
            "id": job_id,
            "ok": ok,
            "elapsed_sec": elapsed,
            "output_mp4": out_mp4 if ok else None,
            "bundle_zip": bundle_path,
            "info": info,
        })
        if not ok and not continue_on_error:
            break

    report = {
        "ok": failed == 0,
        "output_dir": out_dir,
        "total": len(jobs),
        "processed": len(results),
        "succeeded": succeeded,
        "failed": failed,
        "elapsed_sec": round(time.monotonic() - t_batch_start, 3),
        "results": results,
    }
    report_path = os.path.join(out_dir, "batch_report.json")
    with open(report_path, "w", encoding="utf-8") as rfh:
        json.dump(report, rfh, ensure_ascii=False, indent=2)
    report["report_path"] = report_path
    return failed == 0, report
