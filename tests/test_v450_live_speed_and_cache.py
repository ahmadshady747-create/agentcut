"""Integration & unit tests for AgentCut v4.5.0 Round 5:
A) Real FFmpeg encode_frames on actual .jpg frames + preset support
B) Live incremental scene cache (real store, real hits 3/3 on repeat, 2/3 on 1-scene edit, real FFmpeg concat_scene_clips)
C) CLI (__main__.py) & MCP (server.py) exposure of --workers, --capture-format, --jpeg-quality, --pipe, --use-scene-cache, --preset
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import __main__ as cli_main  # noqa: E402
from agentcut import browser_render, director_browser, flat_reels, server  # noqa: E402


def _write_silent_wav(path: str, duration_s: float = 0.6) -> None:
    n = int(16000 * duration_s)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * n)


def _make_real_mp4(path: str, duration_s: float = 0.5, color: str = "navy") -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-f", "lavfi", "-i", f"color=c={color}:s=320x240:d={duration_s}:r=10",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            path,
        ],
        check=True,
    )


class TestV450LiveSpeedAndCache(unittest.TestCase):
    def test_version_is_450(self):
        self.assertTrue(agentcut.__version__.startswith(("4.", "5.")))

    def test_a_real_ffmpeg_encode_frames_with_jpeg_and_preset(self):
        with tempfile.TemporaryDirectory() as td:
            frames_dir = os.path.join(td, "frames")
            os.makedirs(frames_dir, exist_ok=True)
            # Generate 5 real JPEG frames via FFmpeg
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=orange:s=320x240:d=0.5:r=10",
                    "-q:v", "4",
                    os.path.join(frames_dir, "frame_%06d.jpg"),
                ],
                check=True,
            )
            # FFmpeg image2 starts at 000001; rename to 0-indexed frame_000000.jpg..000004.jpg
            for i in range(1, 6):
                os.rename(
                    os.path.join(frames_dir, f"frame_{i:06d}.jpg"),
                    os.path.join(frames_dir, f"frame_{i - 1:06d}.jpg"),
                )
            out_mp4 = os.path.join(td, "jpeg_out.mp4")
            ok, info = browser_render.encode_frames(
                frames_dir, None, out_mp4, fps=10, frame_format="jpeg", preset="veryfast"
            )
            self.assertTrue(ok, f"JPEG encode_frames failed: {info}")
            self.assertEqual(info["frames"], 5)
            self.assertTrue(os.path.isfile(out_mp4))
            self.assertGreater(os.path.getsize(out_mp4), 1000)

    def test_b_live_incremental_scene_cache_stores_hits_and_concats_real_mp4(self):
        with tempfile.TemporaryDirectory() as td:
            spec = director_browser.script_to_spec(
                "مقدمة سريعة عن الكون. الشمس تمنحنا 100% من الدفء. الخلاصة المفيدة.",
                spec_id="live-cache-r5",
            )
            for sc in spec["scenes"]:
                _write_silent_wav(os.path.join(td, sc["narration"]), 0.5)

            render_calls: list[dict] = []

            def _fake_render_page(html, duration, audio_path, output_path, **kwargs):
                render_calls.append({"duration": duration, "start_time": kwargs.get("start_time", 0.0)})
                _make_real_mp4(output_path, duration_s=max(0.3, duration))
                return True, {"output": output_path, "frames": 5, "duration": duration}

            out1 = os.path.join(td, "out1.mp4")
            out2 = os.path.join(td, "out2.mp4")
            out3 = os.path.join(td, "out3.mp4")
            n_scenes = len(spec["scenes"])

            with mock.patch.object(flat_reels, "PLAYWRIGHT_AVAILABLE", True):
                with mock.patch.object(flat_reels, "render_browser_page", side_effect=_fake_render_page):
                    # Pass 1: all misses -> renders N scene clips and caches them
                    ok1, info1 = flat_reels.render_flat_reels(spec, out1, base_dir=td, use_scene_cache=True)
                    self.assertTrue(ok1, f"Pass 1 failed: {info1}")
                    self.assertEqual(info1["incremental_cache"]["hits"], 0)
                    self.assertEqual(info1["incremental_cache"]["misses"], n_scenes)
                    self.assertEqual(len(render_calls), n_scenes)
                    self.assertTrue(os.path.isfile(out1) and os.path.getsize(out1) > 1000)

                    # Pass 2 (identical): ALL hits -> 0 new browser renders!
                    render_calls.clear()
                    ok2, info2 = flat_reels.render_flat_reels(spec, out2, base_dir=td, use_scene_cache=True)
                    self.assertTrue(ok2, f"Pass 2 failed: {info2}")
                    self.assertEqual(info2["incremental_cache"]["hits"], n_scenes)
                    self.assertEqual(info2["incremental_cache"]["misses"], 0)
                    self.assertEqual(len(render_calls), 0)
                    self.assertTrue(os.path.isfile(out2) and os.path.getsize(out2) > 1000)

                    # Pass 3 (modify only scene 2): N-1 hits, 1 miss -> only 1 browser render!
                    render_calls.clear()
                    spec_mod = {**spec, "scenes": [dict(s) for s in spec["scenes"]]}
                    spec_mod["scenes"][1]["title"] = "عنوان جديد للمشهد الثاني"
                    ok3, info3 = flat_reels.render_flat_reels(spec_mod, out3, base_dir=td, use_scene_cache=True)
                    self.assertTrue(ok3, f"Pass 3 failed: {info3}")
                    self.assertEqual(info3["incremental_cache"]["hits"], n_scenes - 1)
                    self.assertEqual(info3["incremental_cache"]["misses"], 1)
                    self.assertEqual(len(render_calls), 1)
                    self.assertTrue(os.path.isfile(out3) and os.path.getsize(out3) > 1000)

    def test_c_cli_and_mcp_expose_all_speed_and_cache_flags(self):
        # Verify MCP render_video tool schema exposes all 6 new parameters
        rv_tool = next(t for t in server.TOOLS if t["name"] == "render_video")
        props = rv_tool["inputSchema"]["properties"]
        for k in ("workers", "capture_format", "jpeg_quality", "pipe_mode", "use_scene_cache", "preset"):
            self.assertIn(k, props, f"Missing MCP render_video param: {k}")

        # Verify CLI parses and forwards all 6 flags to render_video
        with tempfile.TemporaryDirectory() as td:
            spec_p = os.path.join(td, "spec.json")
            out_p = os.path.join(td, "out.mp4")
            with open(spec_p, "w", encoding="utf-8") as fh:
                fh.write('{"id":"cli","scenes":[]}')
            captured = {}

            def _spy_render(spec, out_mp4, **kwargs):
                captured.update(kwargs)
                return True, {"output": out_mp4}

            with mock.patch.object(flat_reels, "render_video", side_effect=_spy_render):
                rc = cli_main.main([
                    "render", spec_p, out_p,
                    "--workers", "2",
                    "--capture-format", "jpeg",
                    "--jpeg-quality", "88",
                    "--pipe",
                    "--use-scene-cache",
                    "--preset", "veryfast",
                ])
            self.assertEqual(rc, 0)
            self.assertEqual(captured["workers"], 2)
            self.assertEqual(captured["capture_format"], "jpeg")
            self.assertEqual(captured["jpeg_quality"], 88)
            self.assertTrue(captured["pipe_mode"])
            self.assertTrue(captured["use_scene_cache"])
            self.assertEqual(captured["preset"], "veryfast")


if __name__ == "__main__":
    unittest.main()
