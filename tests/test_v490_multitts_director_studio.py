"""Round 9 (AgentCut v4.9.0) verification tests:
- Multi-provider TTS: audio-dir with real WAV files, loud failure on missing audio-dir or unavailable espeak
- Autopilot --with-soundscape (ambient bed + ducking + auto SFX + -14 LUFS audit) and --auto-heal
- Richer Smart Director routing: map_spotlight (GeoJSON), timeline (years), before_after, chart_donut
- Studio Web /api/export/bundle (with Path Traversal guard) and srt_preview in /api/export/srt
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import agentcut
from agentcut.__main__ import main as cli_main
from agentcut.autopilot import autopilot_produce
from agentcut.bundle import inspect_project_bundle
from agentcut.director_browser import script_to_spec
from agentcut.flat_reels import build_video_html
from agentcut.studio_web import build_studio_ui_html, handle_studio_api
from agentcut.tts import TTS_PROVIDERS, synthesize_speech


def _make_real_wav(path: str, freq: int, duration: float) -> None:
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"sine=f={freq}:r=44100:d={duration:.2f}",
        "-ac", "2", path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0 and os.path.isfile(path), proc.stderr


class TestV490MultiProviderTTSAndSoundscape(unittest.TestCase):
    def test_audio_dir_imports_real_wavs_with_soundscape_and_auto_heal(self) -> None:
        self.assertEqual(TTS_PROVIDERS, ("auto", "edge", "espeak", "audio-dir"))
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "voiceovers")
            os.makedirs(adir, exist_ok=True)
            _make_real_wav(os.path.join(adir, "s1.wav"), 220, 2.2)
            _make_real_wav(os.path.join(adir, "s2.wav"), 330, 3.1)
            _make_real_wav(os.path.join(adir, "s3.wav"), 440, 2.6)

            out_mp4 = os.path.join(tmp, "out.mp4")

            def _fake_render(spec, out_path, **kwargs):
                # Create a real tiny valid MP4 with audio so audit_audio_mix can run live on it
                cmd = [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=black:s=160x160:d=1.0",
                    "-f", "lavfi", "-i", "sine=f=240:r=44100:d=1.0",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
                    "-shortest", out_path,
                ]
                subprocess.run(cmd, check=True, capture_output=True)
                return True, {"output": out_path, "frames": 30}

            script = (
                "كيف غيّر قطار الشينكانسن السفر في اليابان؟\n\n"
                "في عام 1964 انطلق أول خط بين طوكيو وأوساكا، وفي عام 2024 تجاوزت سرعته 320 كيلومتراً.\n\n"
                "هكذا صنعت الدقة الهندسية نموذجاً عالمياً للنقل."
            )
            with mock.patch("agentcut.autopilot.render_video", side_effect=_fake_render):
                ok, info = autopilot_produce(
                    script,
                    out_mp4,
                    tts_provider="audio-dir",
                    audio_dir=adir,
                    with_soundscape=True,
                    auto_heal=True,
                )
            self.assertTrue(ok, info)
            self.assertEqual(info["tts_provider"], "audio-dir")
            self.assertEqual(info["tts_mode"], "audio_dir")
            self.assertEqual(info["tts_fallback_scenes"], [])
            self.assertIsNotNone(info["soundscape"])
            self.assertTrue(os.path.isfile(info["soundscape"]["music_bed"]))
            self.assertIsNotNone(info["auto_heal"])
            self.assertIsNotNone(info["audio_loudness_audit"])
            self.assertIn("input_i", info["audio_loudness_audit"])
            self.assertTrue(info["audio_loudness_audit"]["ok"])
            # Real probed WAV durations should sum to ~7.9s
            self.assertAlmostEqual(info["duration"], 7.9, delta=0.25)

    def test_espeak_unavailable_fails_loudly_without_silent_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            err_buf = io.StringIO()
            with mock.patch("shutil.which", return_value=None), redirect_stderr(err_buf):
                res = synthesize_speech("اختبار", os.path.join(tmp, "s1.mp3"), provider="espeak")
            self.assertIn("error", res)
            self.assertEqual(res["code"], "TTS_PROVIDER_UNAVAILABLE")
            self.assertEqual(res["tts_mode"], "failed")
            self.assertIn("[AgentCut WARNING]", err_buf.getvalue())

    def test_missing_audio_dir_file_fails_loudly_via_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "empty_audio")
            os.makedirs(adir, exist_ok=True)
            sc_file = os.path.join(tmp, "s.txt")
            with open(sc_file, "w", encoding="utf-8") as fh:
                fh.write("اختبار ملف صوتي مفقود.")
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with mock.patch("agentcut.autopilot.PLAYWRIGHT_AVAILABLE", True), redirect_stdout(out_buf), redirect_stderr(err_buf):
                rc = cli_main([
                    "autopilot", sc_file, os.path.join(tmp, "x.mp4"),
                    "--tts-provider", "audio-dir", "--audio-dir", adir,
                ])
            self.assertEqual(rc, 1)
            self.assertIn("MISSING_AUDIO_DIR_FILE", out_buf.getvalue())
            self.assertIn("[AgentCut WARNING]", err_buf.getvalue())


class TestV490SmartDirectorRichRouting(unittest.TestCase):
    def test_director_routes_map_timeline_before_after_and_donut(self) -> None:
        script = (
            "كيف تطورت الطاقة والمواصلات حول العالم؟\n\n"
            "في اليابان تربط القطارات الفائقة طوكيو بالمدن الكبرى بدقة مذهلة.\n\n"
            "بدأ المشروع عام 1964 وتوسع عام 2024 ليغطي معظم الجزيرة.\n\n"
            "سابقاً كانت الرحلة تستغرق سبع ساعات، واليوم لا تتجاوز ساعتين.\n\n"
            "تتوزع مصادر الطاقة بين 50% شمسية و30% رياح و20% مائية.\n\n"
            "التخطيط طويل المدى يصنع الفارق دائماً."
        )
        spec = script_to_spec(script)
        types = [sc["type"] for sc in spec["scenes"]]
        self.assertIn("map_spotlight", types)
        self.assertIn("timeline", types)
        self.assertIn("before_after", types)
        self.assertIn("chart_donut", types)

        map_sc = next(sc for sc in spec["scenes"] if sc["type"] == "map_spotlight")
        self.assertIn("JPN", map_sc["countries"])

        tl_sc = next(sc for sc in spec["scenes"] if sc["type"] == "timeline")
        tags = [it["tag"] for it in tl_sc["items"]]
        self.assertTrue("1964" in tags or "2024" in tags)

        ba_sc = next(sc for sc in spec["scenes"] if sc["type"] == "before_after")
        self.assertIn("before", ba_sc)
        self.assertIn("after", ba_sc)

        dn_sc = next(sc for sc in spec["scenes"] if sc["type"] == "chart_donut")
        self.assertGreaterEqual(len(dn_sc["chart"]["segments"]), 3)

        # Ensure full HTML compiles cleanly with all 4 rich templates
        timings = [{"id": sc["id"], "start": i * 3.0, "duration": 3.0, "words": []} for i, sc in enumerate(spec["scenes"])]
        html = build_video_html(spec, timings, embed_font=False)
        self.assertIn("window.setTime", html)
        self.assertIn("ba-grid", html)
        self.assertIn("ed-map-card", html)


class TestV490StudioBundleAndSRTPreview(unittest.TestCase):
    def test_studio_export_bundle_and_srt_preview_with_path_guard(self) -> None:
        html = build_studio_ui_html()
        self.assertIn("exportBundle", html)
        self.assertIn("/api/export/bundle", html)

        spec = script_to_spec("مقدمة سريعة.\n\nاليابان نموذج هندسي فريد.\n\nخاتمة قصيرة.")
        with tempfile.TemporaryDirectory() as tmp:
            old_root = os.environ.get("AGENTCUT_STUDIO_ROOT")
            os.environ["AGENTCUT_STUDIO_ROOT"] = tmp
            try:
                c_srt, r_srt = handle_studio_api("POST", "/api/export/srt", {"spec": spec, "output_path": "p.srt"})
                self.assertEqual(c_srt, 200)
                self.assertTrue(r_srt["ok"])
                self.assertIn("srt_preview", r_srt)
                self.assertIn("-->", r_srt["srt_preview"])

                c_b, r_b = handle_studio_api("POST", "/api/export/bundle", {"spec": spec, "output_path": "proj.bundle.zip"})
                self.assertEqual(c_b, 200)
                self.assertTrue(r_b["ok"])
                ok_i, insp = inspect_project_bundle(os.path.join(tmp, "proj.bundle.zip"))
                self.assertTrue(ok_i and insp["valid"])

                c_blk, r_blk = handle_studio_api("POST", "/api/export/bundle", {"spec": spec, "output_path": "../../evil.zip"})
                self.assertEqual(c_blk, 400)
                self.assertEqual(r_blk["code"], "PATH_TRAVERSAL_BLOCKED")
            finally:
                if old_root is None:
                    os.environ.pop("AGENTCUT_STUDIO_ROOT", None)
                else:
                    os.environ["AGENTCUT_STUDIO_ROOT"] = old_root

    def test_version_is_490(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (4, 9))


if __name__ == "__main__":
    unittest.main()
