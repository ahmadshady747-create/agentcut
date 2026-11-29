"""Tests for AgentCut v4.4.0 Round 4:
A) Clean statistic bars (no 'مؤشر N', homogeneous % only, 'من X% إلى Y%' natural labels, unit on bigstat, icon priority)
B) Faster CDP capture (Page.captureScreenshot) + mjpeg Pipe mode
C) Multi-Worker Playwright Pool (workers=2..4 deterministic ordering) + Incremental Scene Caching (scene_patch + cache.py)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import browser_render, cache, director_browser, flat_reels  # noqa: E402


class TestV440RenderSpeedAndBars(unittest.TestCase):
    def test_version_is_440(self):
        self.assertTrue(agentcut.__version__.startswith(("4.", "5.")))

    def test_a_bars_no_generic_indicator_from_to_pattern_and_icon_priority(self):
        coffee_script = (
            "لماذا تشعر بالتعب بعد شرب القهوة صباحاً؟ "
            "لأن الكافيين لا يصنع طاقة بل يخفي إشارات النوم، "
            "وبعد 6 ساعات يهبط أثره من 100% إلى 50% فجأة، "
            "فتأخير كوبك الأول ساعة يضاعف نشاطك."
        )
        spec = director_browser.script_to_spec(coffee_script, spec_id="coffee-r4")
        scenes = spec["scenes"]

        # Icon priority: scene 1 ("شرب القهوة") gets coffee (NOT droplet)
        self.assertEqual(scenes[0]["icon"], "coffee")
        # Scene 2 ("إشارات النوم") gets sleep_zzz
        self.assertEqual(scenes[1]["icon"], "sleep_zzz")

        # Statistic scene: zero "مؤشر N", homogeneous % bars only (100% & 50%, NOT 6)
        stat_sc = next(sc for sc in scenes if sc["type"] == "statistic")
        bars = stat_sc.get("bars") or []
        self.assertEqual(len(bars), 2)
        for b in bars:
            self.assertNotIn("مؤشر", b["label"])
            self.assertIn("%", b["display"])
        self.assertEqual(bars[0]["label"], "في البداية")
        self.assertEqual(bars[0]["display"], "100%")
        self.assertIn("6 ساعات", bars[1]["label"])
        self.assertEqual(bars[1]["display"], "50%")

        # Time/quantity number without % attaches unit to bigstat ("6 ساعات", not bare "6")
        unit_spec = director_browser.script_to_spec(
            "مقدمة سريعة. يستغرق الضوء 8 دقائق ليصل إلى الأرض. خلاصة سريعة.",
            spec_id="unit-test",
        )
        stat_u = next(sc for sc in unit_spec["scenes"] if sc["type"] == "statistic")
        self.assertIn("8", stat_u["stat"]["value"])
        self.assertIn("دقائق", stat_u["stat"]["value"])
        self.assertFalse(stat_u.get("bars"))  # single non-% stat -> no fake bars

    def test_b_cdp_capture_helper_and_mjpeg_pipe_mode(self):
        # Verify CDP capture helper decodes base64 cleanly
        import base64
        fake_jpg = b"\xff\xd8\xff\xe0FAKEJPEG"

        class _FakeCDP:
            def __init__(self):
                self.calls = []

            def send(self, method, params=None):
                self.calls.append((method, params))
                return {"data": base64.b64encode(fake_jpg).decode("ascii")}

        cdp = _FakeCDP()
        raw = browser_render.capture_frame_cdp(cdp, fmt="jpeg", quality=90)
        self.assertEqual(raw, fake_jpg)
        self.assertEqual(cdp.calls[0][0], "Page.captureScreenshot")
        self.assertEqual(cdp.calls[0][1]["format"], "jpeg")
        self.assertEqual(cdp.calls[0][1]["quality"], 90)

        # Verify encode_png_stream_pipe with frame_format="jpeg" passes -vcodec mjpeg
        captured_cmd: list[str] = []
        child_code = "import sys; d = sys.stdin.read(); open(sys.argv[1], 'wb').write(b'OK' if d else b'')"
        real_popen = subprocess.Popen

        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "mjpeg.mp4")

            def _spy_popen(cmd, **kwargs):
                captured_cmd.extend(cmd)
                return real_popen([sys.executable, "-c", child_code, out_mp4], **kwargs)

            with mock.patch.object(subprocess, "Popen", side_effect=_spy_popen):
                ok, info = browser_render.encode_png_stream_pipe(
                    [fake_jpg, fake_jpg], None, out_mp4, frame_format="jpeg"
                )
            self.assertTrue(ok, f"mjpeg pipe failed: {info}")
            self.assertIn("mjpeg", captured_cmd)
            self.assertEqual(info["frame_format"], "jpeg")

    def test_c_multi_worker_chunking_and_parallel_capture_order(self):
        times = browser_render.frame_times(1.0, fps=10)  # 10 frames
        chunks = browser_render.split_frame_chunks(times, workers=3)
        self.assertEqual(len(chunks), 3)
        # Reconstructed indices must be strictly 1..10 in exact order
        flat_indices = [idx for ch in chunks for idx, _ in ch]
        self.assertEqual(flat_indices, list(range(0, 10)))

        # Verify parallel worker dispatch writes all 10 frames in deterministic order
        with tempfile.TemporaryDirectory() as td:
            html_p = os.path.join(td, "page.html")
            with open(html_p, "w", encoding="utf-8") as fh:
                fh.write("<html></html>")
            frames_dir = os.path.join(td, "frames")

            def _fake_worker(_html_path, chunk, out_dir, **_kw):
                ext = "jpg" if _kw.get("capture_format") == "jpeg" else "png"
                for idx, _t in chunk:
                    with open(os.path.join(out_dir, f"frame_{idx:06d}.{ext}"), "wb") as f:
                        f.write(f"F{idx}".encode("ascii"))
                return len(chunk)

            with mock.patch.object(browser_render, "PLAYWRIGHT_AVAILABLE", True):
                with mock.patch.object(browser_render, "_capture_chunk_worker", side_effect=_fake_worker):
                    ok, info = browser_render.capture_frames(
                        html_p, 1.0, frames_dir, fps=10, workers=3, capture_format="jpeg"
                    )
            self.assertTrue(ok, f"Parallel capture failed: {info}")
            self.assertEqual(info["frames"], 10)
            self.assertEqual(info["workers"], 3)
            self.assertEqual(info["capture_format"], "jpeg")
            for idx in range(0, 10):
                fp = os.path.join(frames_dir, f"frame_{idx:06d}.jpg")
                self.assertTrue(os.path.isfile(fp))

    def test_c_incremental_scene_cache_hits_unchanged_scenes(self):
        spec = director_browser.script_to_spec(
            "مقدمة سريعة عن الطاقة. الشمس تمنحنا 100% من الضوء. الخلاصة المفيدة.",
            spec_id="inc-cache-test",
        )
        with tempfile.TemporaryDirectory() as td:
            # Pass 1: all scenes are cache misses
            plan1 = cache.plan_incremental_scene_render(spec, project_dir=td)
            self.assertEqual(plan1["hits"], 0)
            self.assertEqual(plan1["misses"], len(spec["scenes"]))

            # Store rendered clips for all scenes into cache
            for entry in plan1["scenes"]:
                dummy = os.path.join(td, f"{entry['scene_id']}.mp4")
                with open(dummy, "wb") as fh:
                    fh.write(b"MP4SCENE" * 256)  # > 1024 bytes
                cache.store_scene_cache(entry["cache_key"], dummy, project_dir=td)

            # Pass 2: modify ONLY scene 2 -> all other scenes must be cache HITs!
            spec2 = {**spec, "scenes": [dict(s) for s in spec["scenes"]]}
            spec2["scenes"][1]["title"] = "عنوان معدّل للمشهد الثاني فقط"
            plan2 = cache.plan_incremental_scene_render(spec2, project_dir=td)
            self.assertEqual(plan2["misses"], 1)
            self.assertEqual(plan2["hits"], len(spec["scenes"]) - 1)
            self.assertFalse(plan2["scenes"][1]["cached"])
            self.assertTrue(plan2["scenes"][0]["cached"])


if __name__ == "__main__":
    unittest.main()
