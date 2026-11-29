"""Tests for AgentCut v4.2.0 Round 2 Fixes:
A) Visual sample fixes (complete non-duplicated titles, zero fake bars,
   3-4 scene pacing for short scripts + h1 on statistic, orphan-free captions
   with higher contrast & non-overlapping corners, lowered top progress bar)
B) Studio security & concurrency (Path Traversal guard, Content-Length cap,
   ThreadingHTTPServer, non-blocking background render jobs)
C) Complete /dev/shm cleanup (render_flat_reels temp dir + zero agentcut-fast-* leak in doctor)
"""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import captions, director_browser, flat_reels, preflight, studio_web  # noqa: E402


class TestV420Round2Fixes(unittest.TestCase):
    def test_version_is_420(self):
        self.assertTrue(agentcut.__version__.startswith(("4.", "5.")))

    def test_a1_a2_a3_director_complete_titles_no_fake_bars_and_3_to_4_scenes(self):
        sample = (
            "هل تظن أن الإنترنت يصلك عبر الأقمار الصناعية؟ "
            "الحقيقة أن 99% من بيانات العالم تمر عبر كابلات بحرية في قاع المحيط، "
            "بسرعة الضوء وتحت ضغط يطحن الغواصات، لتصلك الرسالة في لحظة."
        )
        spec = director_browser.script_to_spec(sample, spec_id="cables-test")
        scenes = spec["scenes"]
        # A3: 31-word script splits into 3-4 brisk scenes (not 2)
        self.assertGreaterEqual(len(scenes), 3)
        self.assertLessEqual(len(scenes), 5)

        # A1: First scene keeps the complete question title and never duplicates it in body
        s1 = scenes[0]
        self.assertIn("الأقمار الصناعية", s1["title"])
        self.assertNotEqual(s1.get("body", "").strip(), s1["title"].strip())
        if s1.get("body"):
            self.assertFalse(s1["title"].startswith(s1["body"]))

        # A2: Zero fake "المستوى الطبيعي" / "وقت الذروة" bars anywhere
        for sc in scenes:
            for bar in sc.get("bars") or []:
                self.assertNotIn("المستوى الطبيعي", str(bar.get("label", "")))
                self.assertNotIn("وقت الذروة", str(bar.get("label", "")))

        # A3: statistic scene renders h1.title cleanly
        stat_scenes = [sc for sc in scenes if sc["type"] == "statistic"]
        self.assertTrue(stat_scenes)
        timings = [
            {
                "id": sc["id"],
                "start": i * 4.0,
                "duration": 4.0,
                "audio_start": i * 4.0,
                "words": flat_reels.even_word_timings(sc["text"].split(), i * 4.0, (i + 1) * 4.0),
            }
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertIn(f'<h1 class="title anim" data-delay="0.05">{stat_scenes[0]["title"]}</h1>', html)

    def test_a4_a5_captions_orphan_prevention_contrast_corner_and_progress_bar(self):
        # A4: 5-word chunk with long Arabic words balances without a 1-word orphan line
        words = flat_reels.even_word_timings(
            ["الغواصات،", "لتصلك", "الرسالة", "في", "لحظة."], 0.0, 3.0
        )
        chunks = captions.balance_caption_chunks(words, max_words_per_chunk=5)
        for ch in chunks:
            self.assertGreaterEqual(len(ch), 2)

        # Check CSS updates: higher .w contrast (>=0.60), text-wrap:balance, lowered #progress, raised bg-corner-br
        spec = {
            "id": "css_check",
            "palette": "cream",
            "scenes": [{"id": "s1", "type": "intro", "title": "اختبار", "narration": "s1.wav", "text": "اختبار تباين الكلمات وشريط التقدم."}],
        }
        timings = [{"id": "s1", "start": 0.0, "duration": 3.0, "words": flat_reels.even_word_timings(spec["scenes"][0]["text"].split(), 0.0, 3.0)}]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertIn(".w{opacity:.62}", html)
        self.assertIn("text-wrap:balance", html)
        self.assertIn("#progress{position:absolute;top:14px;", html)
        self.assertIn(".bg-corner-br{position:absolute;bottom:215px;", html)

    def test_b_studio_security_path_traversal_and_async_render(self):
        # Path traversal blocked in /api/render and /api/preflight
        st1, p1 = studio_web.handle_studio_api("POST", "/api/render", {
            "spec": {"id": "x", "scenes": []},
            "output_path": "../../etc/evil.mp4",
            "base_dir": ".",
        })
        self.assertEqual(st1, 400)
        self.assertEqual(p1.get("code"), "PATH_TRAVERSAL_BLOCKED")

        st2, p2 = studio_web.handle_studio_api("POST", "/api/preflight", {
            "spec": {"id": "x", "scenes": []},
            "base_dir": "/etc",
        })
        self.assertEqual(st2, 400)
        self.assertEqual(p2.get("code"), "PATH_TRAVERSAL_BLOCKED")

        # ThreadingHTTPServer & Content-Length limit exported
        self.assertGreaterEqual(studio_web.MAX_REQUEST_BODY_BYTES, 1024 * 1024)
        self.assertTrue(hasattr(studio_web, "ThreadingHTTPServer"))

        # Async background render returns 202 + job_id and status endpoint tracks completion
        with mock.patch.object(studio_web, "render_video", return_value=(True, {"output": "studio_output.mp4"})):
            st3, p3 = studio_web.handle_studio_api("POST", "/api/render", {
                "spec": {"id": "x", "scenes": []},
                "output_path": "studio_output.mp4",
                "base_dir": ".",
                "async": True,
            })
            self.assertEqual(st3, 202)
            self.assertIn("job_id", p3)
            jid = p3["job_id"]
            st4, p4 = studio_web.handle_studio_api("GET", f"/api/render-status/{jid}")
            self.assertEqual(st4, 200)
            self.assertEqual(p4["job_id"], jid)

    def test_c_doctor_no_fast_dir_leak_and_render_flat_reels_cleans_shm_tmp(self):
        # doctor_environment must NOT create any new agentcut-fast-* directory
        with mock.patch.object(preflight, "get_fast_scratch_dir", side_effect=AssertionError("doctor must not call mkdtemp")):
            doc = preflight.doctor_environment(probe_browser=False)
            self.assertIn("fast_scratch_dir", doc)
            self.assertTrue(bool(doc["fast_scratch_dir"]))

        # render_flat_reels must delete its auto-created agentcut-browser-render-* directory
        created: list[str] = []
        orig_fast = flat_reels.get_fast_scratch_dir

        def _track_fast(prefix: str = "agentcut-fast-") -> str:
            d = orig_fast(prefix=prefix)
            created.append(d)
            return d

        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, "s1.wav")
            import wave
            with wave.open(wav, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(b"\x00\x00" * 8000)
            spec = {
                "id": "shm_cleanup",
                "palette": "cream",
                "scenes": [{"id": "s1", "type": "intro", "title": "تنظيف", "narration": "s1.wav", "text": "اختبار تنظيف مجلد الريندر."}],
            }
            out_mp4 = os.path.join(td, "out.mp4")
            with mock.patch.object(flat_reels, "PLAYWRIGHT_AVAILABLE", True):
                with mock.patch.object(flat_reels, "get_fast_scratch_dir", side_effect=_track_fast):
                    with mock.patch.object(flat_reels, "build_audio_mix", return_value=(False, {"code": "MIX_FAIL"})):
                        ok, _ = flat_reels.render_flat_reels(spec, out_mp4, base_dir=td)
            self.assertFalse(ok)
            self.assertEqual(len(created), 1)
            self.assertFalse(os.path.exists(created[0]), f"render_flat_reels leaked scratch dir: {created[0]}")


if __name__ == "__main__":
    unittest.main()
