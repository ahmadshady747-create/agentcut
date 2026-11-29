"""Portable Project Bundle Exporter & Inspector for AgentCut v4.7.0.

Packages an entire video project (`spec.json`, `manifest.json` with SHA-256
checksums, standalone `preview.html`, narration/music/media assets, and optional
rendered `.mp4`, `.srt`, `.otio`) into a single reproducible `.zip` archive.
"""
from __future__ import annotations

import hashlib
import json
import os
import zipfile
from typing import Any

from . import __version__
from .flat_reels import build_video_html, compute_scene_timings


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_spec_asset_paths(spec: dict[str, Any]) -> list[str]:
    """Collect relative media/audio file paths referenced inside a spec."""
    rels: list[str] = []
    seen: set[str] = set()

    def _add(val: Any) -> None:
        if isinstance(val, str) and val.strip() and not val.startswith(("http://", "https://", "data:")):
            s = val.strip()
            if s not in seen:
                seen.add(s)
                rels.append(s)

    _add(spec.get("music"))
    for sc in spec.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        for key in ("narration", "words", "image", "video", "media", "backdrop_media", "avatar"):
            _add(sc.get(key))
        bd = sc.get("backdrop")
        if isinstance(bd, dict):
            _add(bd.get("src"))
            _add(bd.get("path"))
    return rels


def export_project_bundle(
    spec: dict[str, Any],
    output_zip: str,
    base_dir: str | None = None,
    video_path: str | None = None,
    srt_path: str | None = None,
    otio_path: str | None = None,
    include_html: bool = True,
    extra_exports: dict[str, str | None] | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Package a self-contained portable AgentCut project bundle `.zip`."""
    if not isinstance(spec, dict) or not spec.get("scenes"):
        return False, {"code": "INVALID_SPEC", "message": "spec must contain a non-empty 'scenes' list"}

    out_abs = os.path.abspath(output_zip)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)
    bdir = os.path.abspath(base_dir) if base_dir else None

    files_manifest: list[dict[str, Any]] = []
    missing_assets: list[str] = []

    with zipfile.ZipFile(out_abs, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 1. spec.json
        spec_bytes = json.dumps(spec, ensure_ascii=False, indent=2).encode("utf-8")
        zf.writestr("spec.json", spec_bytes)
        files_manifest.append({"path": "spec.json", "bytes": len(spec_bytes), "sha256": _sha256_bytes(spec_bytes)})

        # 2. Optional preview.html
        if include_html:
            timings: list[dict[str, Any]] = []
            total = 0.0
            if bdir and os.path.isdir(bdir):
                t_res, t_tot, t_err = compute_scene_timings(spec, bdir)
                if not t_err and t_res:
                    timings, total = t_res, t_tot
            if not timings:
                cur = 0.0
                for sc in spec.get("scenes") or []:
                    dur = max(2.0, round(len(str(sc.get("text", "")).split()) * 0.42, 3))
                    timings.append({"id": sc["id"], "start": round(cur, 3), "duration": dur, "words": []})
                    cur += dur
                total = round(cur, 3)
            html_str = build_video_html(spec, timings, embed_font=False)
            html_bytes = html_str.encode("utf-8")
            zf.writestr("preview.html", html_bytes)
            files_manifest.append({"path": "preview.html", "bytes": len(html_bytes), "sha256": _sha256_bytes(html_bytes)})

        # 3. Referenced assets under base_dir
        if bdir and os.path.isdir(bdir):
            for rel in _collect_spec_asset_paths(spec):
                full = os.path.normpath(os.path.join(bdir, rel))
                if not full.startswith(bdir) or not os.path.isfile(full):
                    missing_assets.append(rel)
                    continue
                clean_rel = rel.lstrip("/\\")
                arcname = f"assets/{clean_rel}"
                zf.write(full, arcname)
                files_manifest.append({
                    "path": arcname,
                    "bytes": os.path.getsize(full),
                    "sha256": _sha256_file(full),
                })

        # 4. Optional rendered outputs (core + extra_exports such as landscape MP4, thumbnail, metadata, contact_sheet)
        export_items: list[tuple[str, str | None, str]] = [
            ("video", video_path, "output.mp4"),
            ("srt", srt_path, "subtitles.srt"),
            ("otio", otio_path, "timeline.otio"),
        ]
        if isinstance(extra_exports, dict):
            for role_k, ep in extra_exports.items():
                export_items.append((str(role_k), ep, os.path.basename(ep) if ep else str(role_k)))
        seen_exports: set[str] = set()
        for label, opt_path, default_name in export_items:
            if opt_path and os.path.isfile(opt_path):
                arcname = f"exports/{os.path.basename(opt_path) or default_name}"
                if arcname in seen_exports:
                    continue
                seen_exports.add(arcname)
                zf.write(opt_path, arcname)
                files_manifest.append({
                    "path": arcname,
                    "role": label,
                    "bytes": os.path.getsize(opt_path),
                    "sha256": _sha256_file(opt_path),
                })

        # 5. manifest.json
        manifest = {
            "schema": "agentcut.bundle.v1",
            "agentcut_version": __version__,
            "spec_id": spec.get("id", ""),
            "title": spec.get("title", ""),
            "scene_count": len(spec.get("scenes") or []),
            "files": files_manifest,
            "missing_assets": missing_assets,
        }
        man_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
        zf.writestr("manifest.json", man_bytes)

    return True, {
        "output": out_abs,
        "size_bytes": os.path.getsize(out_abs),
        "file_count": len(files_manifest) + 1,
        "missing_assets": missing_assets,
    }


def inspect_project_bundle(bundle_zip: str) -> tuple[bool, dict[str, Any]]:
    """Inspect a portable AgentCut `.zip` bundle and verify its manifest."""
    abs_zip = os.path.abspath(bundle_zip)
    if not os.path.isfile(abs_zip):
        return False, {"code": "MISSING_BUNDLE", "message": f"bundle not found: {abs_zip}"}
    try:
        with zipfile.ZipFile(abs_zip, "r") as zf:
            names = zf.namelist()
            manifest = json.loads(zf.read("manifest.json").decode("utf-8")) if "manifest.json" in names else {}
            spec = json.loads(zf.read("spec.json").decode("utf-8")) if "spec.json" in names else {}
    except Exception as exc:  # noqa: BLE001
        return False, {"code": "CORRUPT_BUNDLE", "message": str(exc)}

    return True, {
        "bundle": abs_zip,
        "valid": "manifest.json" in names and "spec.json" in names,
        "file_count": len(names),
        "files": names,
        "schema": manifest.get("schema"),
        "agentcut_version": manifest.get("agentcut_version"),
        "spec_id": spec.get("id"),
        "scene_count": len(spec.get("scenes") or []),
    }


def import_project_bundle(
    bundle_zip: str,
    max_bytes: int = 20 * 1024 * 1024,
) -> tuple[bool, dict[str, Any]]:
    """Safely load `spec.json` and `manifest.json` from a portable AgentCut `.zip` bundle."""
    abs_zip = os.path.abspath(bundle_zip)
    if not os.path.isfile(abs_zip):
        return False, {"code": "MISSING_BUNDLE", "message": f"bundle not found: {abs_zip}"}
    sz = os.path.getsize(abs_zip)
    if sz > max_bytes:
        return False, {"code": "BUNDLE_TOO_LARGE", "message": f"bundle size {sz} exceeds limit {max_bytes}"}
    try:
        with zipfile.ZipFile(abs_zip, "r") as zf:
            names = zf.namelist()
            if "spec.json" not in names:
                return False, {"code": "INVALID_BUNDLE", "message": "bundle missing spec.json"}
            spec = json.loads(zf.read("spec.json").decode("utf-8"))
            manifest = json.loads(zf.read("manifest.json").decode("utf-8")) if "manifest.json" in names else {}
    except Exception as exc:  # noqa: BLE001
        return False, {"code": "CORRUPT_BUNDLE", "message": str(exc)}
    if not isinstance(spec, dict) or not spec.get("scenes"):
        return False, {"code": "INVALID_SPEC", "message": "bundle spec.json has no scenes"}
    return True, {
        "bundle": abs_zip,
        "spec": spec,
        "manifest": manifest,
        "file_count": len(names),
        "files": names,
    }


def _parse_srt_seconds(ts: str) -> float:
    h, m, rest = ts.strip().split(":")
    s, ms = rest.replace(".", ",").split(",")
    return int(h) * 3600.0 + int(m) * 60.0 + int(s) + int(ms) / 1000.0


def _probe_mp4_duration(path: str) -> float | None:
    import subprocess
    if not os.path.isfile(path):
        return None
    try:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, timeout=15,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return round(float(proc.stdout.strip()), 3)
    except Exception:
        pass
    return None


def verify_publish_kit(
    kit_dir: str,
    duration_tolerance_sec: float = 0.25,
    require_square: bool = False,
    require_speech: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Audit a --publish-kit output folder: metadata files, video duration parity,
    overlap-free SRT cues, and project.bundle.zip integrity (zero missing_assets)."""
    import re as _re

    abs_dir = os.path.abspath(kit_dir)
    if not os.path.isdir(abs_dir):
        return False, {
            "ok": False,
            "code": "KIT_NOT_FOUND",
            "kit_dir": abs_dir,
            "issues": [f"Publish kit directory not found: {abs_dir}"],
        }

    issues: list[str] = []
    meta_path = os.path.join(abs_dir, "metadata.json")
    metadata_ok = os.path.isfile(meta_path)
    meta: dict[str, Any] = {}
    missing_files: list[str] = []
    if metadata_ok:
        try:
            meta = json.loads(open(meta_path, encoding="utf-8").read())
            for key, rel_or_abs in (meta.get("files") or {}).items():
                if not rel_or_abs:
                    continue
                cand = str(rel_or_abs)
                if not os.path.isabs(cand):
                    cand = os.path.join(abs_dir, cand)
                if not os.path.isfile(cand):
                    missing_files.append(f"{key}:{rel_or_abs}")
        except Exception as exc:  # noqa: BLE001
            metadata_ok = False
            issues.append(f"metadata.json parse error: {exc}")
    else:
        issues.append("metadata.json missing")

    if missing_files:
        issues.append(f"Missing files listed in metadata.json: {', '.join(missing_files)}")

    durations: dict[str, float] = {}
    for fname in ("vertical_9x16.mp4", "landscape_16x9.mp4", "square_1x1.mp4"):
        fpath = os.path.join(abs_dir, fname)
        if os.path.isfile(fpath):
            dur = _probe_mp4_duration(fpath)
            if dur is not None:
                durations[fname] = dur
            else:
                issues.append(f"Could not probe duration for {fname}")

    duration_spread_sec = 0.0
    durations_match = True
    if len(durations) >= 2:
        vals = list(durations.values())
        duration_spread_sec = round(max(vals) - min(vals), 3)
        durations_match = duration_spread_sec <= duration_tolerance_sec
        if not durations_match:
            issues.append(
                f"Video durations mismatch (spread {duration_spread_sec}s > {duration_tolerance_sec}s): {durations}"
            )
    elif len(durations) == 0:
        durations_match = False
        issues.append("No rendered MP4 files found in publish kit")

    srt_path = os.path.join(abs_dir, "subtitles.srt")
    srt_cues = 0
    srt_overlaps = 0
    if os.path.isfile(srt_path):
        srt_txt = open(srt_path, encoding="utf-8").read()
        spans: list[tuple[float, float]] = []
        for m in _re.finditer(r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})", srt_txt):
            spans.append((_parse_srt_seconds(m.group(1)), _parse_srt_seconds(m.group(2))))
        srt_cues = len(spans)
        for i in range(len(spans) - 1):
            if spans[i][1] > spans[i + 1][0] + 0.001:
                srt_overlaps += 1
        if srt_overlaps > 0:
            issues.append(f"subtitles.srt has {srt_overlaps} overlapping cue(s)")
    else:
        issues.append("subtitles.srt missing")

    bundle_path = os.path.join(abs_dir, "project.bundle.zip")
    bundle_ok = False
    bundle_missing_assets: list[str] = []
    bundle_files_count = 0
    if os.path.isfile(bundle_path):
        b_ok, b_info = inspect_project_bundle(bundle_path)
        bundle_ok = bool(b_ok)
        if b_ok:
            bundle_files_count = int(b_info.get("file_count") or 0)
            manifest = b_info.get("manifest") or {}
            bundle_missing_assets = list(manifest.get("missing_assets") or [])
            if bundle_missing_assets:
                issues.append(f"project.bundle.zip has missing_assets: {bundle_missing_assets}")
        else:
            issues.append(f"project.bundle.zip invalid: {b_info.get('message')}")
    else:
        issues.append("project.bundle.zip missing")

    expect_square = bool(require_square or meta.get("include_square"))
    square_ok = True
    if expect_square:
        sq_meta_val = (meta.get("files") or {}).get("square_mp4")
        sq_file = os.path.join(abs_dir, "square_1x1.mp4")
        if not sq_meta_val or not os.path.isfile(sq_file) or "square_1x1.mp4" not in durations:
            square_ok = False
            issues.append("Expected square_1x1.mp4 is missing or files.square_mp4 is null")

    kit_tts_mode = str(meta.get("tts_mode") or "unknown")
    warnings: list[str] = []
    _verified_speech_modes = {"edge_tts", "espeak", "espeak_fallback", "audio_dir"}
    if kit_tts_mode in _verified_speech_modes:
        speech_ok = True
    elif kit_tts_mode == "unknown":
        speech_ok = False
        msg = "metadata.json does not record tts_mode (legacy kit; speech unverified)"
        warnings.append(msg)
        if require_speech:
            issues.append(msg)
    else:
        speech_ok = False
        msg = f"Audio tts_mode is '{kit_tts_mode}' (sine-tone fallback, no speech)"
        warnings.append(msg)
        if require_speech:
            issues.append(msg)

    ok = bool(
        metadata_ok
        and not missing_files
        and durations_match
        and square_ok
        and (speech_ok or not require_speech)
        and os.path.isfile(srt_path)
        and srt_overlaps == 0
        and bundle_ok
        and not bundle_missing_assets
    )
    return ok, {
        "ok": ok,
        "kit_dir": abs_dir,
        "metadata_ok": metadata_ok,
        "missing_files": missing_files,
        "require_square": expect_square,
        "square_ok": square_ok,
        "tts_mode": kit_tts_mode,
        "require_speech": bool(require_speech),
        "speech_ok": speech_ok,
        "durations": durations,
        "duration_spread_sec": duration_spread_sec,
        "durations_match": durations_match,
        "srt_cues": srt_cues,
        "srt_overlaps": srt_overlaps,
        "bundle_ok": bundle_ok,
        "bundle_files_count": bundle_files_count,
        "bundle_missing_assets": bundle_missing_assets,
        "warnings": warnings,
        "issues": issues,
    }
