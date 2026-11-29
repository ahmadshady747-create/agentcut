"""OpenTimelineIO (.otio) Exporter for AgentCut v4.6.0.

Generates standards-compliant OpenTimelineIO (`Timeline.1`) JSON timelines
without requiring native C++ `opentimelineio` bindings — ready to import
into DaVinci Resolve, Adobe Premiere Pro, or Final Cut Pro.

Includes:
- Video track (`Track.1`, kind="Video") with one `Clip.2` per scene, exact
  `RationalTime` source ranges at the spec's FPS, and scene transition markers
  (`Marker.2`).
- Audio track (`Track.1`, kind="Audio") referencing each scene's narration file
  (or unified audio mix) with exact `RationalTime` durations.
"""
from __future__ import annotations

import json
import os
from typing import Any


def _rt(value: float, rate: float) -> dict[str, Any]:
    return {"OTIO_SCHEMA": "RationalTime.1", "rate": float(rate), "value": round(float(value), 4)}


def _tr(start_frames: float, duration_frames: float, rate: float) -> dict[str, Any]:
    return {
        "OTIO_SCHEMA": "TimeRange.1",
        "start_time": _rt(start_frames, rate),
        "duration": _rt(duration_frames, rate),
    }


def export_otio_timeline(
    spec: dict[str, Any],
    timings: list[dict[str, Any]],
    output_otio: str,
    video_path: str | None = None,
    audio_path: str | None = None,
    base_dir: str = ".",
    fps: int | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Export an AgentCut spec & timings to a standards-compliant `.otio` file."""
    if not timings:
        return False, {"code": "EMPTY_TIMINGS", "message": "timings list is empty"}

    rate = float(fps or spec.get("fps") or 30)
    scenes_by_id = {sc["id"]: sc for sc in (spec.get("scenes") or [])}
    video_clips: list[dict[str, Any]] = []
    audio_clips: list[dict[str, Any]] = []
    markers: list[dict[str, Any]] = []

    for idx, tm in enumerate(timings):
        sid = str(tm["id"])
        sc = scenes_by_id.get(sid, {})
        start_s = float(tm.get("start", 0.0))
        dur_s = max(0.1, float(tm.get("duration", 1.0)))
        start_f = round(start_s * rate, 3)
        dur_f = round(dur_s * rate, 3)
        title = str(sc.get("title") or sid)
        sc_type = str(sc.get("type") or "concept")

        v_ref = (
            {
                "OTIO_SCHEMA": "ExternalReference.1",
                "target_url": os.path.abspath(video_path),
                "available_range": _tr(0.0, start_f + dur_f, rate),
            }
            if video_path else {"OTIO_SCHEMA": "MissingReference.1"}
        )
        video_clips.append({
            "OTIO_SCHEMA": "Clip.2",
            "name": f"{idx + 1:02d}_{sid}_{sc_type}",
            "media_reference": v_ref,
            "source_range": _tr(start_f if video_path else 0.0, dur_f, rate),
            "metadata": {
                "agentcut": {
                    "scene_id": sid,
                    "scene_type": sc_type,
                    "title": title,
                    "text": str(sc.get("text", "")),
                    "icon": sc.get("icon"),
                }
            },
            "markers": [
                {
                    "OTIO_SCHEMA": "Marker.2",
                    "name": title,
                    "color": "ORANGE" if idx == 0 else "BLUE",
                    "marked_range": _tr(0.0, 1.0, rate),
                    "metadata": {"scene_id": sid, "type": sc_type},
                }
            ],
        })

        markers.append({
            "OTIO_SCHEMA": "Marker.2",
            "name": f"[{sid}] {title}",
            "color": "RED" if sc_type == "statistic" else "GREEN",
            "marked_range": _tr(start_f, 1.0, rate),
            "metadata": {"scene_id": sid, "scene_type": sc_type},
        })

        nar_rel = str(sc.get("narration") or "")
        nar_abs = os.path.abspath(os.path.join(base_dir, nar_rel)) if nar_rel else (os.path.abspath(audio_path) if audio_path else "")
        a_ref = (
            {
                "OTIO_SCHEMA": "ExternalReference.1",
                "target_url": nar_abs,
                "available_range": _tr(0.0, dur_f, rate),
            }
            if nar_abs else {"OTIO_SCHEMA": "MissingReference.1"}
        )
        audio_clips.append({
            "OTIO_SCHEMA": "Clip.2",
            "name": f"narration_{sid}",
            "media_reference": a_ref,
            "source_range": _tr(0.0, dur_f, rate),
            "metadata": {"agentcut": {"scene_id": sid, "role": "narration"}},
        })

    timeline = {
        "OTIO_SCHEMA": "Timeline.1",
        "name": str(spec.get("title") or spec.get("id") or "AgentCut Timeline"),
        "global_start_time": _rt(0.0, rate),
        "metadata": {
            "agentcut": {
                "spec_id": spec.get("id"),
                "format": spec.get("format", "vertical"),
                "palette": spec.get("palette", "cream"),
                "fps": int(rate),
            }
        },
        "tracks": {
            "OTIO_SCHEMA": "Stack.1",
            "name": "tracks",
            "markers": markers,
            "children": [
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "Video 1",
                    "kind": "Video",
                    "children": video_clips,
                },
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "Audio 1 (Narration)",
                    "kind": "Audio",
                    "children": audio_clips,
                },
            ],
        },
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_otio)), exist_ok=True)
    with open(output_otio, "w", encoding="utf-8") as fh:
        json.dump(timeline, fh, ensure_ascii=False, indent=2)

    total_s = round(sum(float(tm.get("duration", 0.0)) for tm in timings), 3)
    return True, {
        "output": output_otio,
        "scenes": len(video_clips),
        "tracks": 2,
        "markers": len(markers),
        "fps": int(rate),
        "duration": total_s,
    }
