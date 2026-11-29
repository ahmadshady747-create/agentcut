"""Minimal MCP stdio server for AgentCut v3.4.1 (Browser-only production engine with Acoustic Beat-Sync)."""
from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .autopilot import autopilot_produce, export_spec_srt
from .otio import export_otio_timeline
from .youtube_publisher import publish_video_to_youtube
from .beat_sync import analyze_audio_beats, build_scene_beat_profile
from .browser_render import DEFAULT_LOUDNESS_TARGET, audit_audio_mix
from .flat_reels import (
    FORMATS,
    MOTION_PRESETS,
    PALETTES,
    CAMERA_MOVES,
    PHYSICS_MODES,
    SCENE_TYPES,
    TRANSITIONS,
    build_video_html,
    compute_scene_timings,
    measure_narration_pace,
    render_video,
    render_video_frame,
    validate_reel_spec,
)
from .brand_kits import BRAND_KITS, apply_brand_kit, list_brand_kits
from .captions import CAPTION_STYLES
from .director_browser import script_to_spec
from .preflight import doctor_environment, preflight_audit
from .multi_export import export_multi_format, render_thumbnail_html, render_thumbnail_png
from .scene_patch import generate_hook_ab_variants, patch_scene
from .visual_qc import (
    audit_html_motion_continuity,
    audit_rendered_frames,
    auto_heal_spec,
    inspect_dom_layout,
    render_contact_sheet,
)
from .script_polisher import clean_spoken_text, polish_script_scenes
from .tts import list_voices as list_tts_voices_fn, synthesize_speech
from .deepgram_align import align_scene_audio
from .media_resolver import resolve_spec_media
from .geo_maps import list_geojson_countries
from .editorial_media import list_map_regions
from .plugins import list_plugins, load_plugins_from_dir, register_custom_brand_kit
from .bundle import export_project_bundle, inspect_project_bundle
from .batch import batch_produce
from .icons import list_icons, list_illustrations, search_icons
from .soundscape import (
    generate_ambient_music_bed,
    generate_room_tone,
    list_music_presets,
    list_sfx_kinds,
    synthesize_sfx,
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "script_to_spec",
        "description": "Convert raw Arabic or mixed script text into a varied multi-template AgentCut spec.json with automatic domain icon matching.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "script_text": {"type": "string"},
                "title": {"type": "string"},
                "spec_id": {"type": "string"},
                "brand_kit": {"type": "string"},
                "format_name": {"type": "string"},
                "target_duration": {"type": "number"},
            },
            "required": ["script_text"],
        },
    },
    {
        "name": "preflight_audit",
        "description": "Run pre-render audit checking spec schema, template variety, narration pace (WPS & trim recommendations), and setTime HTML determinism.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "base_dir": {"type": "string"},
                "require_audio_files": {"type": "boolean"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "doctor_environment",
        "description": "Inspect runtime readiness (Python, FFmpeg, FFprobe, Playwright/Chromium, bundled OFL Arabic fonts, /dev/shm RAM-disk).",
        "inputSchema": {
            "type": "object",
            "properties": {"probe_browser": {"type": "boolean"}},
        },
    },
    {
        "name": "patch_scene",
        "description": "Surgically patch a single scene by ID and return the updated spec plus SHA-256 scene cache hit/invalidation breakdown.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "scene_id": {"type": "string"},
                "updates": {"type": "object"},
            },
            "required": ["spec", "scene_id", "updates"],
        },
    },
    {
        "name": "generate_hook_ab",
        "description": "Generate A/B hook variants for Scene 1 (first 3-5 seconds) while sharing cached fingerprints for Scenes 2..N.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "variants": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "visual_qc",
        "description": "Audit generated HTML or rendered PNG frames for setTime determinism, continuous motion, WCAG contrast, or build a grid contact sheet.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "frames_dir": {"type": "string"},
                "contact_sheet_source": {"type": "string"},
                "contact_sheet_output": {"type": "string"},
                "cols": {"type": "integer"},
                "rows": {"type": "integer"},
            },
        },
    },
    {
        "name": "list_brand_kits",
        "description": "List all reusable channel Brand Kits (palette, caption_style, motion, physics, camera_move, transition, music_bed).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "render_thumbnail",
        "description": "Generate a high-contrast flat-editorial Thumbnail HTML or PNG (1280x720 or 720x1280) from a video spec.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "output_path": {"type": "string"},
                "format_name": {"type": "string"},
                "html_only": {"type": "boolean"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "export_multi_format",
        "description": "Export a single video spec into multiple aspect-ratio MP4 files (16:9, 9:16, 1:1) plus a Thumbnail PNG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "output_dir": {"type": "string"},
                "base_dir": {"type": "string"},
                "formats": {"type": "array", "items": {"type": "string"}},
                "include_thumbnail": {"type": "boolean"},
            },
            "required": ["spec", "output_dir"],
        },
    },
    {
        "name": "render_video",
        "description": "Render any AgentCut video (vertical 9:16 reel, landscape 16:9 explainer, or square 1:1) in headless Chromium and encode with FFmpeg.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "output_path": {"type": "string"},
                "base_dir": {"type": "string"},
                "scale": {"type": "number"},
                "keep_frames": {"type": "boolean"},
                "workers": {"type": "integer", "default": 1},
                "capture_format": {"type": "string", "enum": ["png", "jpeg"], "default": "png"},
                "jpeg_quality": {"type": "integer", "default": 92},
                "pipe_mode": {"type": "boolean", "default": False},
                "use_scene_cache": {"type": "boolean", "default": False},
                "preset": {"type": "string", "default": "medium"},
            },
            "required": ["spec", "output_path"],
        },
    },
    {
        "name": "render_video_frame",
        "description": "Capture a single deterministic preview frame at time t (seconds).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "t": {"type": "number"},
                "output_path": {"type": "string"},
                "base_dir": {"type": "string"},
                "scale": {"type": "number"},
            },
            "required": ["spec", "t", "output_path"],
        },
    },
    {
        "name": "validate_spec",
        "description": "Validate a video spec JSON before rendering.",
        "inputSchema": {
            "type": "object",
            "properties": {"spec": {"type": "object"}},
            "required": ["spec"],
        },
    },
    {
        "name": "measure_narration_pace",
        "description": "Measure actual words-per-second per scene from probed audio files and recommend script trimming if over target_duration.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "base_dir": {"type": "string"},
                "target_duration": {"type": "number"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "analyze_audio_beats",
        "description": "Extract physical RMS energy peaks, natural pauses, and beat-synced visual/SFX anchor timings from a narration WAV or full spec.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "audio_path": {"type": "string"},
                "spec": {"type": "object"},
                "base_dir": {"type": "string"},
            },
        },
    },
    {
        "name": "audit_audio_mix",
        "description": "Audit a WAV/MP4 audio track for EBU R128 integrated loudness (-14 LUFS) and True Peak ceiling (-1.0 dBTP).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "audio_path": {"type": "string"},
                "target_lufs": {"type": "number"},
                "tolerance_lufs": {"type": "number"},
                "max_true_peak_dbtp": {"type": "number"},
            },
            "required": ["audio_path"],
        },
    },
    {
        "name": "list_design_system",
        "description": "List all palettes, formats, scene types, transitions, motion presets, icons, SFX kinds, and music bed presets.",
        "inputSchema": {"type": "object", "properties": {"icon_query": {"type": "string"}}},
    },
    {
        "name": "synthesize_sfx",
        "description": "Synthesize a procedural cinema SFX WAV using pure FFmpeg lavfi.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string"},
                "output_path": {"type": "string"},
                "duration": {"type": "number"},
                "volume_db": {"type": "number"},
            },
            "required": ["kind", "output_path"],
        },
    },
    {
        "name": "generate_music_bed",
        "description": "Generate an ambient harmonic music bed WAV.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_path": {"type": "string"},
                "duration": {"type": "number"},
                "preset": {"type": "string"},
                "volume_db": {"type": "number"},
            },
            "required": ["output_path", "duration"],
        },
    },
    {
        "name": "generate_room_tone",
        "description": "Generate a subtle organic room-tone audio bed WAV.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_path": {"type": "string"},
                "duration": {"type": "number"},
                "preset": {"type": "string"},
                "volume_db": {"type": "number"},
            },
            "required": ["output_path", "duration"],
        },
    },
    {
        "name": "autopilot_produce",
        "description": "One-command script-to-video pipeline: polish script, direct spec, synthesize TTS, align words (Deepgram or balanced fallback), export .srt/.otio, and render fast cached MP4.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "script_text": {"type": "string"},
                "output_path": {"type": "string"},
                "work_dir": {"type": "string"},
                "title": {"type": "string"},
                "brand_kit": {"type": "string", "default": "tab_ezzay"},
                "format": {"type": "string", "enum": ["vertical", "landscape", "square"], "default": "vertical"},
                "voice": {"type": "string"},
                "capture_format": {"type": "string", "enum": ["png", "jpeg"], "default": "jpeg"},
                "preset": {"type": "string", "default": "fast"},
                "workers": {"type": "integer", "default": 1},
                "use_scene_cache": {"type": "boolean", "default": True},
                "export_srt": {"type": "boolean", "default": True},
                "strict_tts": {"type": "boolean", "default": False},
                "tts_provider": {"type": "string", "enum": ["auto", "edge", "espeak", "audio-dir"], "default": "auto"},
                "tts_rate": {"type": "string", "default": "+0%"},
                "audio_dir": {"type": "string"},
                "with_soundscape": {"type": "boolean", "default": False},
                "auto_heal": {"type": "boolean", "default": False},
                "publish_kit": {"type": "boolean", "default": False},
                "ab_hooks": {"type": "boolean", "default": False},
                "include_square": {"type": "boolean", "default": False},
                "language": {"type": "string", "enum": ["auto", "ar", "en"], "default": "auto"},
                "export_otio": {"type": "boolean", "default": False},
            },
            "required": ["script_text", "output_path"],
        },
    },
    {
        "name": "export_otio",
        "description": "Export an AgentCut spec to a standards-compliant OpenTimelineIO (.otio) timeline with Video/Audio tracks and scene markers.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "output_path": {"type": "string"},
                "base_dir": {"type": "string", "default": "."},
                "video_path": {"type": "string"},
                "fps": {"type": "integer", "default": 30},
            },
            "required": ["spec", "output_path"],
        },
    },
    {
        "name": "export_srt",
        "description": "Export a unified, balanced .srt subtitle file for all scenes in an AgentCut spec.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "output_path": {"type": "string"},
                "base_dir": {"type": "string", "default": "."},
                "max_words_per_cue": {"type": "integer", "default": 5},
            },
            "required": ["spec", "output_path"],
        },
    },
    {
        "name": "publish_youtube",
        "description": "Prepare metadata or upload a rendered MP4 to YouTube (safe dry-run unless confirm_publish=true).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "video_path": {"type": "string"},
                "brief": {"type": "object"},
                "title": {"type": "string"},
                "description": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "privacy_status": {"type": "string", "enum": ["private", "unlisted", "public"], "default": "private"},
                "confirm_publish": {"type": "boolean", "default": False},
            },
            "required": ["video_path"],
        },
    },
    {
        "name": "polish_script",
        "description": "Clean and polish raw Arabic/English spoken script text (remove stage directions, normalize punctuation, optionally split scenes).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "script_text": {"type": "string"},
                "split_scenes": {"type": "boolean", "default": False},
            },
            "required": ["script_text"],
        },
    },
    {
        "name": "synthesize_speech",
        "description": "Synthesize Arabic/English speech audio via edge-tts with loud fallback reporting and optional strict=True mode.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "output_audio": {"type": "string"},
                "output_srt": {"type": "string"},
                "voice": {"type": "string"},
                "strict": {"type": "boolean", "default": False},
            },
            "required": ["text", "output_audio"],
        },
    },
    {
        "name": "list_tts_voices",
        "description": "List available neural TTS voices, optionally filtered by language prefix (e.g. 'ar', 'en').",
        "inputSchema": {
            "type": "object",
            "properties": {"language_prefix": {"type": "string"}},
        },
    },
    {
        "name": "align_audio",
        "description": "Align narration audio to exact word-level timestamps via Deepgram or fallback aligner.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "audio_path": {"type": "string"},
                "provider": {"type": "string", "default": "deepgram"},
                "api_key": {"type": "string"},
                "language": {"type": "string", "default": "ar"},
            },
            "required": ["text", "audio_path"],
        },
    },
    {
        "name": "inspect_dom_layout",
        "description": "Run real Chromium getBoundingClientRect() DOM inspection (or static fallback) to detect clipping, overflow, and element overlap.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "base_dir": {"type": "string"},
                "sample_offset": {"type": "number", "default": 0.5},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "auto_heal_spec",
        "description": "Automatically repair clipping, overflow, and overlap defects detected in a video spec.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "defects": {"type": "array", "items": {"type": "object"}},
                "base_dir": {"type": "string"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "resolve_media",
        "description": "Resolve local/remote media assets and PDF pages inside a video spec into embedded data URIs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "base_dir": {"type": "string", "default": "."},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "list_geo_countries",
        "description": "List all built-in GeoJSON countries and editorial map regions available for map_spotlight scenes.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "manage_plugins",
        "description": "List registered custom plugins, load declarative JSON plugins from a directory, or register a custom brand kit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "load_dir", "register_brand_kit"], "default": "list"},
                "plugins_dir": {"type": "string"},
                "name": {"type": "string"},
                "config": {"type": "object"},
                "description": {"type": "string"},
            },
        },
    },
    {
        "name": "export_project_bundle",
        "description": "Package or inspect a self-contained portable AgentCut project .zip bundle (spec, preview HTML, assets, exports, SHA-256 manifest).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["export", "inspect"], "default": "export"},
                "spec": {"type": "object"},
                "bundle_zip": {"type": "string"},
                "base_dir": {"type": "string"},
                "video_path": {"type": "string"},
                "srt_path": {"type": "string"},
                "otio_path": {"type": "string"},
            },
            "required": ["bundle_zip"],
        },
    },
    {
        "name": "batch_produce",
        "description": "Run sequential batch autopilot production across multiple scripts (list or JSON/JSONL manifest) and write batch_report.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "jobs": {"type": "array", "items": {"type": "object"}},
                "manifest_path": {"type": "string"},
                "output_dir": {"type": "string"},
                "default_options": {"type": "object"},
                "continue_on_error": {"type": "boolean", "default": True},
                "export_bundles": {"type": "boolean", "default": False},
            },
            "required": ["output_dir"],
        },
    },
]


def dispatch_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "render_video":
        ok, info = render_video(
            args["spec"], args["output_path"],
            base_dir=args.get("base_dir", "."),
            scale=float(args.get("scale", 1.0)),
            keep_frames=bool(args.get("keep_frames", False)),
            workers=int(args.get("workers", 1)),
            capture_format=str(args.get("capture_format", "png")),
            jpeg_quality=int(args.get("jpeg_quality", 92)),
            pipe_mode=bool(args.get("pipe_mode", False)),
            use_scene_cache=bool(args.get("use_scene_cache", False)),
            preset=str(args.get("preset", "medium")),
        )
        return {"ok": ok, **info}
    if name == "render_video_frame":
        ok, info = render_video_frame(
            args["spec"], float(args["t"]), args["output_path"],
            base_dir=args.get("base_dir", "."),
            scale=float(args.get("scale", 1.0)))
        return {"ok": ok, **info}
    if name == "validate_spec":
        ok, errors = validate_reel_spec(args["spec"])
        return {"ok": ok, "errors": errors}
    if name == "measure_narration_pace":
        timings, _tot, errs = compute_scene_timings(args["spec"], args.get("base_dir", "."))
        if errs:
            return {"ok": False, "errors": errs}
        return {"ok": True, **measure_narration_pace(
            args["spec"], timings, target_duration=args.get("target_duration"))}
    if name == "analyze_audio_beats":
        if "spec" in args and isinstance(args["spec"], dict):
            base_dir = args.get("base_dir", ".")
            timings, _tot, errs = compute_scene_timings(args["spec"], base_dir)
            if errs:
                return {"ok": False, "errors": errs}
            prof = build_scene_beat_profile(args["spec"], timings, base_dir=base_dir)
            return {"ok": True, "scenes": prof}
        audio_path = str(args.get("audio_path", ""))
        res = analyze_audio_beats(audio_path)
        return {"ok": res["duration"] > 0, **res}
    if name == "audit_audio_mix":
        return audit_audio_mix(
            args["audio_path"],
            target_lufs=float(args.get("target_lufs", DEFAULT_LOUDNESS_TARGET)),
            tolerance_lufs=float(args.get("tolerance_lufs", 1.5)),
            max_true_peak_dbtp=float(args.get("max_true_peak_dbtp", -1.0)),
        )
    if name == "script_to_spec":
        spec = script_to_spec(
            args["script_text"],
            title=str(args.get("title", "")),
            spec_id=str(args.get("spec_id", "auto-reel")),
            brand_kit=str(args.get("brand_kit", "tab_ezzay")),
            format_name=str(args.get("format_name", "vertical")),
            target_duration=args.get("target_duration"),
        )
        return {"ok": True, "spec": spec}
    if name == "preflight_audit":
        return preflight_audit(
            args["spec"],
            base_dir=str(args.get("base_dir", ".")),
            require_audio_files=bool(args.get("require_audio_files", False)),
        )
    if name == "doctor_environment":
        return doctor_environment(probe_browser=bool(args.get("probe_browser", False)))
    if name == "patch_scene":
        ok, info = patch_scene(args["spec"], args["scene_id"], args["updates"])
        return {"ok": ok, **info}
    if name == "generate_hook_ab":
        variants = generate_hook_ab_variants(args["spec"], args.get("variants"))
        return {"ok": bool(variants), "count": len(variants), "variants": variants}
    if name == "visual_qc":
        out: dict[str, Any] = {"ok": True}
        if isinstance(args.get("spec"), dict):
            spec = args["spec"]
            fake_timings = [
                {"id": sc["id"], "start": i * 2.0, "duration": 2.0, "words": []}
                for i, sc in enumerate(spec.get("scenes") or [])
            ]
            html = build_video_html(spec, fake_timings, embed_font=False)
            ha = audit_html_motion_continuity(html, spec)
            out["html_audit"] = ha
            out["ok"] = out["ok"] and ha["ok"]
        if args.get("frames_dir"):
            fa = audit_rendered_frames(args["frames_dir"])
            out["frames_audit"] = fa
            out["ok"] = out["ok"] and fa["ok"]
        if args.get("contact_sheet_source") and args.get("contact_sheet_output"):
            ok_cs, cs_info = render_contact_sheet(
                args["contact_sheet_source"],
                args["contact_sheet_output"],
                cols=int(args.get("cols", 3)),
                rows=int(args.get("rows", 2)),
            )
            out["contact_sheet"] = cs_info
            out["ok"] = out["ok"] and ok_cs
        return out
    if name == "list_brand_kits":
        return {"ok": True, "brand_kits": list_brand_kits()}
    if name == "render_thumbnail":
        fmt = str(args.get("format_name", "landscape"))
        if args.get("html_only") or not args.get("output_path"):
            html = render_thumbnail_html(args["spec"], format_name=fmt, embed_font=False)
            return {"ok": True, "format": fmt, "html": html}
        ok, info = render_thumbnail_png(args["spec"], args["output_path"], format_name=fmt)
        return {"ok": ok, **info}
    if name == "export_multi_format":
        fmts = tuple(args.get("formats") or ("landscape", "vertical", "square"))
        ok, info = export_multi_format(
            args["spec"], args["output_dir"],
            base_dir=args.get("base_dir", "."),
            formats=fmts,
            include_thumbnail=bool(args.get("include_thumbnail", True)),
        )
        return {"ok": ok, **info}
    if name == "list_design_system":
        q = args.get("icon_query", "")
        return {
            "version": __version__,
            "palettes": sorted(PALETTES),
            "formats": {k: list(v) for k, v in FORMATS.items()},
            "scene_types": list(SCENE_TYPES),
            "transitions": list(TRANSITIONS),
            "motion_presets": sorted(MOTION_PRESETS),
            "physics_modes": list(PHYSICS_MODES),
            "camera_moves": list(CAMERA_MOVES),
            "brand_kits": sorted(BRAND_KITS),
            "caption_styles": list(CAPTION_STYLES),
            "illustrations": list_illustrations(),
            "icons": search_icons(q) if q else list_icons(),
            "sfx": list_sfx_kinds(),
            "music_beds": list_music_presets(),
        }
    if name == "synthesize_sfx":
        ok, info = synthesize_sfx(
            args["kind"], args["output_path"],
            duration=args.get("duration"), volume_db=args.get("volume_db"))
        return {"ok": ok, **info}
    if name == "generate_music_bed":
        ok, info = generate_ambient_music_bed(
            args["output_path"], float(args["duration"]),
            preset=args.get("preset", "documentary_drone"),
            volume_db=args.get("volume_db"))
        return {"ok": ok, **info}
    if name == "generate_room_tone":
        ok, info = generate_room_tone(
            args["output_path"], float(args["duration"]),
            preset=args.get("preset", "warm_studio"),
            volume_db=args.get("volume_db"))
        return {"ok": ok, **info}
    if name == "autopilot_produce":
        ok, info = autopilot_produce(
            args["script_text"],
            args["output_path"],
            work_dir=args.get("work_dir"),
            title=str(args.get("title", "")),
            brand_kit=str(args.get("brand_kit", "tab_ezzay")),
            format_name=str(args.get("format", "vertical")),
            voice=args.get("voice"),
            strict_tts=bool(args.get("strict_tts", False)),
            tts_provider=str(args.get("tts_provider", "auto")),
            tts_rate=str(args.get("tts_rate", "+0%")),
            audio_dir=args.get("audio_dir"),
            with_soundscape=bool(args.get("with_soundscape", False)),
            auto_heal=bool(args.get("auto_heal", False)),
            publish_kit=bool(args.get("publish_kit", False)),
            ab_hooks=bool(args.get("ab_hooks", False)),
            include_square=bool(args.get("include_square", False)),
            language=str(args.get("language", "auto")),
            capture_format=str(args.get("capture_format", "jpeg")),
            preset=str(args.get("preset", "fast")),
            workers=int(args.get("workers", 1)),
            use_scene_cache=bool(args.get("use_scene_cache", True)),
            export_srt=bool(args.get("export_srt", True)),
            export_otio=bool(args.get("export_otio", False)),
        )
        return {"ok": ok, **info}
    if name == "export_otio":
        from .flat_reels import compute_scene_timings
        base_dir = str(args.get("base_dir", "."))
        timings, _tot, errs = compute_scene_timings(args["spec"], base_dir)
        if errs:
            return {"ok": False, "code": "TIMING_FAILED", "message": "; ".join(errs)}
        ok, info = export_otio_timeline(
            args["spec"], timings, args["output_path"],
            video_path=args.get("video_path"), base_dir=base_dir,
            fps=args.get("fps"),
        )
        return {"ok": ok, **info}
    if name == "export_srt":
        from .flat_reels import compute_scene_timings
        base_dir = str(args.get("base_dir", "."))
        timings, _tot, errs = compute_scene_timings(args["spec"], base_dir)
        if errs:
            return {"ok": False, "code": "TIMING_FAILED", "message": "; ".join(errs)}
        ok, info = export_spec_srt(
            args["spec"], timings, args["output_path"],
            max_words_per_cue=int(args.get("max_words_per_cue", 5)),
        )
        return {"ok": ok, **info}
    if name == "publish_youtube":
        ok, info = publish_video_to_youtube(
            args["video_path"],
            brief=args.get("brief"),
            title=args.get("title"),
            description=args.get("description"),
            tags=args.get("tags"),
            privacy_status=args.get("privacy_status"),
            confirm_publish=bool(args.get("confirm_publish", False)),
        )
        return {"ok": ok, **info}
    if name == "polish_script":
        cleaned = clean_spoken_text(args["script_text"])
        out: dict[str, Any] = {"ok": True, "cleaned_text": cleaned}
        if args.get("split_scenes"):
            out["scenes"] = polish_script_scenes(args["script_text"])
        return out
    if name == "synthesize_speech":
        res = synthesize_speech(
            args["text"],
            args["output_audio"],
            output_srt=args.get("output_srt"),
            voice=args.get("voice"),
            strict=bool(args.get("strict", False)),
        )
        return {"ok": not bool(res.get("error")), **res}
    if name == "list_tts_voices":
        voices = list_tts_voices_fn(args.get("language_prefix"))
        return {"ok": True, "count": len(voices), "voices": voices}
    if name == "align_audio":
        res = align_scene_audio(
            args["text"],
            audio_path=args["audio_path"],
            provider=str(args.get("provider", "deepgram")),
            api_key=args.get("api_key"),
            language=str(args.get("language", "ar")),
        )
        return {"ok": True, **res}
    if name == "inspect_dom_layout":
        return inspect_dom_layout(
            args["spec"],
            base_dir=args.get("base_dir"),
            sample_offset=float(args.get("sample_offset", 0.5)),
        )
    if name == "auto_heal_spec":
        healed, report = auto_heal_spec(
            args["spec"],
            defects=args.get("defects"),
            base_dir=args.get("base_dir"),
        )
        return {"ok": True, "spec": healed, **report}
    if name == "resolve_media":
        resolved = resolve_spec_media(args["spec"], base_dir=str(args.get("base_dir", ".")))
        return {"ok": True, "spec": resolved}
    if name == "list_geo_countries":
        countries = list_geojson_countries()
        regions = list_map_regions()
        return {"ok": True, "countries": countries, "country_count": len(countries), "regions": regions}
    if name == "manage_plugins":
        action = str(args.get("action", "list")).strip().lower()
        if action == "load_dir":
            ok, info = load_plugins_from_dir(str(args.get("plugins_dir", "")))
            return {"ok": ok, **info}
        if action == "register_brand_kit":
            meta = register_custom_brand_kit(
                str(args.get("name", "")),
                args.get("config") or {},
                description=str(args.get("description", "")),
            )
            return {"ok": True, "plugin": meta}
        return {"ok": True, **list_plugins()}
    if name == "export_project_bundle":
        action = str(args.get("action", "export")).strip().lower()
        if action == "inspect":
            ok, info = inspect_project_bundle(args["bundle_zip"])
            return {"ok": ok, **info}
        ok, info = export_project_bundle(
            args.get("spec") or {},
            args["bundle_zip"],
            base_dir=args.get("base_dir"),
            video_path=args.get("video_path"),
            srt_path=args.get("srt_path"),
            otio_path=args.get("otio_path"),
        )
        return {"ok": ok, **info}
    if name == "batch_produce":
        src = args.get("jobs") if args.get("jobs") is not None else args.get("manifest_path", "")
        ok, report = batch_produce(
            src,
            args["output_dir"],
            default_options=args.get("default_options"),
            continue_on_error=bool(args.get("continue_on_error", True)),
            export_bundles=bool(args.get("export_bundles", False)),
        )
        return {"ok": ok, **report}
    return {"ok": False, "error": f"Unknown tool: {name}"}


def run_stdio_server() -> None:
    """Minimal JSON-RPC 2.0 MCP stdio loop."""
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except ValueError:
            continue
        req_id = req.get("id")
        method = req.get("method", "")
        if method == "initialize":
            res = {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "agentcut", "version": __version__},
                "capabilities": {"tools": {}},
            }
        elif method == "tools/list":
            res = {"tools": TOOLS}
        elif method == "tools/call":
            p = req.get("params") or {}
            out = dispatch_tool(p.get("name", ""), p.get("arguments") or {})
            res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
        else:
            res = {}
        if req_id is not None:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": res},
                                        ensure_ascii=False) + "\n")
            sys.stdout.flush()


def main() -> None:
    """Entry point for the `agentcut-mcp` console script."""
    run_stdio_server()


if __name__ == "__main__":
    main()
