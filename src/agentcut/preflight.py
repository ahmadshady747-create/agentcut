"""Pre-Render Preflight Auditor & Environment Doctor for AgentCut (v3.4.5).

Provides:
- `preflight_audit(spec, base_dir='.')`: comprehensive pre-render check
  verifying spec schema, scene type & icon variety (no consecutive
  duplicate templates), real narration audio pace (`measure_narration_pace`
  with script-trim recommendations instead of audio speed-up), and HTML
  `setTime(t)` determinism / WCAG contrast (`audit_html_motion_continuity`).
- `doctor_environment()`: checks Python version, FFmpeg/FFprobe availability,
  Playwright/Chromium availability, `/dev/shm` RAM-disk space, and bundled
  OFL Arabic fonts (`Cairo.ttf`, `NotoSansArabic-Bold.ttf`).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from typing import Any

from .brand_kits import apply_brand_kit
from .browser_render import PLAYWRIGHT_AVAILABLE, chromium_available, get_fast_scratch_dir
from .flat_reels import (
    build_video_html,
    compute_scene_timings,
    even_word_timings,
    measure_narration_pace,
    validate_reel_spec,
)
from .visual_qc import audit_html_motion_continuity


def preflight_audit(
    spec: dict[str, Any],
    base_dir: str = ".",
    require_audio_files: bool = True,
) -> dict[str, Any]:
    """Run pre-render audit on a spec dict before launching browser capture."""
    applied = apply_brand_kit(spec)
    ok_spec, spec_errors = validate_reel_spec(applied)
    warnings: list[str] = []
    errors: list[str] = list(spec_errors)

    scenes = applied.get("scenes") or []
    # Check scene template variety & icon variety
    consecutive_dup_types: list[str] = []
    used_types: list[str] = []
    used_icons: list[str] = []
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        st = str(sc.get("type", ""))
        used_types.append(st)
        if i > 0 and st and st == used_types[i - 1]:
            consecutive_dup_types.append(f"{scenes[i - 1].get('id')}->{sc.get('id')} ({st})")
        ic = str(sc.get("icon", ""))
        if ic:
            used_icons.append(ic)

    if consecutive_dup_types:
        warnings.append(
            "consecutive scenes share identical template type: "
            + ", ".join(consecutive_dup_types)
        )

    distinct_types = len(set(used_types))
    variety_score = round(100.0 * distinct_types / max(1, len(scenes)), 1)

    # Probe audio timings if files exist, otherwise synthesize 2.5s preview timings
    timings, total_dur, timing_errors = compute_scene_timings(applied, base_dir)
    audio_probed = not bool(timing_errors)
    if timing_errors:
        if require_audio_files:
            errors.extend(timing_errors)
        else:
            warnings.extend(timing_errors)
        # Build estimated timings from 1.85 wps natural Arabic pace for dry-run HTML audit
        timings = []
        cursor = 0.0
        for sc in scenes:
            if not isinstance(sc, dict):
                continue
            w_list = str(sc.get("text", "")).split()
            est_dur = round(max(1.5, len(w_list) / 1.85), 3)
            timings.append({
                "id": sc.get("id", "s"),
                "start": round(cursor, 3),
                "duration": est_dur,
                "words": even_word_timings(w_list, cursor, cursor + est_dur),
            })
            cursor += est_dur
        total_dur = round(cursor, 3)

    pace = measure_narration_pace(
        applied, timings, target_duration=applied.get("target_duration")
    )
    warnings.extend(pace.get("warnings") or [])

    html_audit = {"ok": False, "issues": ["spec invalid"]}
    if ok_spec and timings:
        html = build_video_html(applied, timings, embed_font=False)
        html_audit = audit_html_motion_continuity(html, applied)
        if not html_audit["ok"]:
            errors.extend(html_audit["issues"])

    return {
        "ok": len(errors) == 0,
        "audio_probed": audio_probed,
        "total_duration": total_dur,
        "scene_count": len(scenes),
        "distinct_scene_types": distinct_types,
        "template_variety_score": variety_score,
        "consecutive_duplicate_types": consecutive_dup_types,
        "pace": pace,
        "html_audit": html_audit,
        "warnings": warnings,
        "errors": errors,
    }


AUDIO_DIR_EXTS = (".wav", ".mp3", ".m4a", ".ogg")


def check_audio_dir(
    audio_dir: str,
    scene_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Validate a directory of real/cloned pre-recorded scene audio files before rendering.

    Checks that `audio_dir` exists, matches expected scene IDs (`s1..sN` or `1..N`,
    `.wav`/`.mp3`/`.m4a`/`.ogg`), and flags missing scenes or empty (0-byte) files.
    """
    warnings: list[str] = []
    matched: dict[str, str] = {}
    missing: list[str] = []
    empty: list[str] = []

    if not audio_dir or not os.path.isdir(audio_dir):
        msg = f"audio_dir not found: {audio_dir!r}"
        warnings.append(msg)
        return {
            "ok": False,
            "audio_dir": str(audio_dir or ""),
            "matched": matched,
            "missing": list(scene_ids or []),
            "empty": empty,
            "warnings": warnings,
        }

    ids = list(scene_ids) if scene_ids else []
    if not ids:
        for fname in sorted(os.listdir(audio_dir)):
            stem, ext = os.path.splitext(fname)
            if ext.lower() in AUDIO_DIR_EXTS:
                fpath = os.path.join(audio_dir, fname)
                if os.path.getsize(fpath) <= 0:
                    empty.append(stem)
                    warnings.append(f"Empty (0-byte) audio file: {fpath}")
                else:
                    matched[stem] = fpath
        if not matched and not empty:
            warnings.append(f"No audio files ({', '.join(AUDIO_DIR_EXTS)}) found in {audio_dir!r}")
        return {
            "ok": bool(matched) and not empty,
            "audio_dir": audio_dir,
            "matched": matched,
            "missing": missing,
            "empty": empty,
            "warnings": warnings,
        }

    for idx, sid in enumerate(ids, 1):
        stems = [sid, f"scene_{idx}", str(idx), f"{idx:02d}"]
        found_path = None
        for st in stems:
            for ext in AUDIO_DIR_EXTS:
                cand = os.path.join(audio_dir, st + ext)
                if os.path.isfile(cand):
                    found_path = cand
                    break
            if found_path:
                break
        if not found_path:
            missing.append(sid)
            warnings.append(f"Missing audio file for scene {sid!r} in {audio_dir!r} (expected e.g. {sid}.wav or {sid}.mp3)")
        elif os.path.getsize(found_path) <= 0:
            empty.append(sid)
            warnings.append(f"Empty (0-byte) audio file for scene {sid!r}: {found_path}")
        else:
            matched[sid] = found_path

    return {
        "ok": (not missing) and (not empty) and bool(matched),
        "audio_dir": audio_dir,
        "matched": matched,
        "missing": missing,
        "empty": empty,
        "warnings": warnings,
    }


def doctor_environment(
    probe_browser: bool = False,
    audio_dir: str | None = None,
    scene_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Inspect local runtime readiness for AgentCut v3.4.5."""
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    node_path = shutil.which("node")
    chromium_bin = (
        shutil.which("chromium")
        or shutil.which("chromium-browser")
        or shutil.which("google-chrome")
    )

    here = os.path.dirname(os.path.abspath(__file__))
    fonts_dir = os.path.normpath(os.path.join(here, "..", "..", "fonts"))
    cairo_ok = os.path.isfile(os.path.join(fonts_dir, "Cairo.ttf"))
    noto_ok = os.path.isfile(os.path.join(fonts_dir, "NotoSansArabic-Bold.ttf"))

    shm_free_mb = 0.0
    if os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK):
        try:
            st = os.statvfs("/dev/shm")
            shm_free_mb = round((st.f_bavail * st.f_frsize) / (1024 * 1024), 1)
        except OSError:
            pass

    browser_launch_ok = chromium_available() if probe_browser else PLAYWRIGHT_AVAILABLE
    core_ok = bool(ffmpeg_path and ffprobe_path and cairo_ok)

    import importlib.util
    edge_installed = importlib.util.find_spec("edge_tts") is not None
    edge_version = None
    if edge_installed:
        try:
            import importlib.metadata as _im
            edge_version = _im.version("edge-tts")
        except Exception:
            edge_version = "installed"
    espeak_bin = shutil.which("espeak-ng") or shutil.which("espeak")
    espeak_version = None
    if espeak_bin:
        try:
            _ep = subprocess.run([espeak_bin, "--version"], capture_output=True, text=True, timeout=5)
            _raw_out = (_ep.stdout or _ep.stderr or "").strip()
            _vm = re.search(r"(\d+\.\d+(?:\.\d+)?)", _raw_out)
            if _vm:
                espeak_version = _vm.group(1)
            else:
                _lines = _raw_out.splitlines()
                espeak_version = _lines[0].strip() if _lines else "installed"
        except Exception:
            espeak_version = "installed"

    return {
        "ok": core_ok,
        "python_version": sys.version.split()[0],
        "ffmpeg": ffmpeg_path,
        "ffprobe": ffprobe_path,
        "node": node_path,
        "chromium_binary": chromium_bin,
        "playwright_installed": PLAYWRIGHT_AVAILABLE,
        "browser_ready": browser_launch_ok,
        "fonts": {
            "Cairo.ttf": cairo_ok,
            "NotoSansArabic-Bold.ttf": noto_ok,
        },
        "ram_disk_shm_free_mb": shm_free_mb,
        "fast_scratch_dir": ("/dev/shm" if (os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK)) else __import__("tempfile").gettempdir()),
        "tts_providers": {
            "edge_tts_installed": edge_installed,
            "edge_tts_version": edge_version,
            "espeak_binary": espeak_bin,
            "espeak_version": espeak_version,
            "offline_speech_ready": bool(espeak_bin),
            "speech_warning": (
                None if espeak_bin else (
                    "espeak-ng is missing (offline_speech_ready=false): if edge-tts is unavailable, renders will fall back to sine tones instead of speech."
                    if edge_installed else
                    "No speech engine detected (espeak-ng and edge-tts are both missing): renders will fall back to sine tones (offline_fallback) with NO spoken voice."
                )
            ),
            "speech_install_hint": (
                None if espeak_bin else
                "Install espeak-ng (e.g. apt-get install -y espeak-ng or dpkg -i espeak-ng*.deb) or pip install edge-tts before rendering."
            ),
        },
        "audio_dir_check": (check_audio_dir(audio_dir, scene_ids=scene_ids) if audio_dir is not None else None),
        "warnings": (
            ([] if espeak_bin else [
                (
                    "espeak-ng is missing (offline_speech_ready=false): renders will fall back to sine tones if edge-tts is unreachable. Install espeak-ng to keep offline speech ready."
                    if edge_installed else
                    "No speech engine detected (espeak-ng and edge-tts are both missing): renders will fall back to sine tones (offline_fallback) with NO spoken voice. Install espeak-ng or edge-tts before rendering."
                )
            ])
            + (check_audio_dir(audio_dir, scene_ids=scene_ids)["warnings"] if audio_dir is not None else [])
        ),
    }
