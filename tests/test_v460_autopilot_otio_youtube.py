"""Tests for AgentCut v4.6.0 Round 6:
A) One-command autopilot_produce pipeline (polish -> spec -> TTS -> Deepgram fallback -> unified .srt -> fast cached render)
B) Standards-compliant OpenTimelineIO (.otio) exporter (Timeline.1, Video/Audio tracks, RationalTime, Marker.2)
C) 23 MCP tools in server.py (autopilot_produce, export_otio, export_srt, publish_youtube) & CLI commands
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import __main__ as cli_main  # noqa: E402
from agentcut import autopilot, director_browser, flat_reels, otio, server  # noqa: E402


def _write_wav(path: str, duration_s: float = 0.8) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * int(16000 * duration_s))


class TestV460AutopilotOtioYoutube(unittest.TestCase):
    def test_version_and_exports(self):
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (4, 6))
        for fn in (
            agentcut.autopilot_produce,
            agentcut.export_spec_srt,
            agentcut.export_otio_timeline,
            agentcut.publish_video_to_youtube,
        ):
            self.assertTrue(callable(fn))

    def test_a_autopilot_pipeline_generates_spec_srt_otio_and_uses_fast_cache_defaults(self):
        script = (
            "  لماذا يلمع البحر ليلاً في بعض الشواطئ؟ "
            "لأن كائنات مجهرية تطلق ضوءاً أزرق عند تحرك الأمواج، "
            "وخلال ثوانٍ تتحول العتمة من 0% إلى 100% توهجاً طبيعياً. "
        )
        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "biolum.mp4")
            render_kwargs = {}

            def _fake_tts(text, output_audio, **_kw):
                wav_p = os.path.splitext(output_audio)[0] + ".wav"
                _write_wav(wav_p, 1.0)
                return {"ok": True, "audio_path": wav_p}

            def _fake_render(spec, out_path, **kw):
                render_kwargs.update(kw)
                with open(out_path, "wb") as fh:
                    fh.write(b"MP4DATA" * 200)
                return True, {"output": out_path, "scenes": len(spec["scenes"])}

            with mock.patch.object(autopilot, "synthesize_speech", side_effect=_fake_tts):
                with mock.patch.object(autopilot, "render_video", side_effect=_fake_render):
                    ok, info = autopilot.autopilot_produce(
                        script, out_mp4, work_dir=os.path.join(td, "work"),
                        export_srt=True, export_otio=True,
                    )
            self.assertTrue(ok, f"autopilot_produce failed: {info}")
            self.assertEqual(info["alignment_mode"], "balanced_fallback")
            self.assertEqual(render_kwargs["capture_format"], "jpeg")
            self.assertTrue(render_kwargs["use_scene_cache"])
            self.assertTrue(os.path.isfile(info["spec_path"]))
            self.assertTrue(os.path.isfile(info["srt_path"]))
            self.assertTrue(os.path.isfile(info["otio_path"]))

            srt_txt = open(info["srt_path"], encoding="utf-8").read()
            self.assertIn("-->", srt_txt)
            self.assertIn("البحر", srt_txt)

    def test_b_otio_timeline_structure_is_standards_compliant(self):
        spec = director_browser.script_to_spec(
            "مقدمة سريعة. النسبة تصل إلى 80% في الصيف. خلاصة مفيدة.",
            spec_id="otio-check",
        )
        timings = [
            {"id": sc["id"], "start": i * 3.0, "duration": 3.0,
             "words": flat_reels.even_word_timings(sc["text"].split(), i * 3.0, (i + 1) * 3.0)}
            for i, sc in enumerate(spec["scenes"])
        ]
        with tempfile.TemporaryDirectory() as td:
            out_otio = os.path.join(td, "timeline.otio")
            ok, info = otio.export_otio_timeline(spec, timings, out_otio, fps=30)
            self.assertTrue(ok, f"OTIO export failed: {info}")
            self.assertEqual(info["tracks"], 2)
            self.assertEqual(info["scenes"], len(spec["scenes"]))

            data = json.loads(open(out_otio, encoding="utf-8").read())
            self.assertEqual(data["OTIO_SCHEMA"], "Timeline.1")
            tracks = data["tracks"]["children"]
            self.assertEqual(len(tracks), 2)
            self.assertEqual(tracks[0]["kind"], "Video")
            self.assertEqual(tracks[1]["kind"], "Audio")
            self.assertEqual(len(tracks[0]["children"]), len(spec["scenes"]))
            self.assertEqual(tracks[0]["children"][0]["OTIO_SCHEMA"], "Clip.2")
            self.assertEqual(tracks[0]["children"][0]["source_range"]["duration"]["OTIO_SCHEMA"], "RationalTime.1")
            self.assertEqual(len(data["tracks"]["markers"]), len(spec["scenes"]))
            self.assertEqual(data["tracks"]["markers"][0]["OTIO_SCHEMA"], "Marker.2")

    def test_c_mcp_23_tools_and_cli_new_commands(self):
        # MCP must expose 23 tools including the 4 new ones
        tool_names = [t["name"] for t in server.TOOLS]
        self.assertGreaterEqual(len(tool_names), 23)
        for name in ("autopilot_produce", "export_otio", "export_srt", "publish_youtube"):
            self.assertIn(name, tool_names)

        # Dispatch export_otio and export_srt through MCP
        spec = director_browser.script_to_spec("مقدمة قصيرة. خلاصة سريعة.", spec_id="mcp-r6")
        with tempfile.TemporaryDirectory() as td:
            for sc in spec["scenes"]:
                _write_wav(os.path.join(td, sc["narration"]), 0.7)
            spec_p = os.path.join(td, "spec.json")
            with open(spec_p, "w", encoding="utf-8") as fh:
                json.dump(spec, fh, ensure_ascii=False)

            out_otio = os.path.join(td, "mcp.otio")
            out_srt = os.path.join(td, "mcp.srt")
            r_otio = server.dispatch_tool("export_otio", {"spec": spec, "output_path": out_otio, "base_dir": td})
            self.assertTrue(r_otio["ok"])
            self.assertTrue(os.path.isfile(out_otio))

            r_srt = server.dispatch_tool("export_srt", {"spec": spec, "output_path": out_srt, "base_dir": td})
            self.assertTrue(r_srt["ok"])
            self.assertTrue(os.path.isfile(out_srt))

            # publish_youtube safety dry-run (confirm_publish=False returns dry-run preview without uploading)
            fake_vid = os.path.join(td, "v.mp4")
            with open(fake_vid, "wb") as fh:
                fh.write(b"MP4" * 100)
            r_yt = server.dispatch_tool("publish_youtube", {"video_path": fake_vid, "title": "اختبار", "confirm_publish": False})
            self.assertIn("ok", r_yt)

            # CLI commands: export-otio, export-srt, autopilot, publish-youtube
            rc1 = cli_main.main(["export-otio", spec_p, os.path.join(td, "cli.otio"), "--base-dir", td])
            self.assertEqual(rc1, 0)
            rc2 = cli_main.main(["export-srt", spec_p, os.path.join(td, "cli.srt"), "--base-dir", td])
            self.assertEqual(rc2, 0)
            with mock.patch.object(autopilot, "autopilot_produce", return_value=(True, {"output": "a.mp4"})) as m_ap:
                rc3 = cli_main.main(["autopilot", "نص تجريبي سريع.", os.path.join(td, "a.mp4"), "--otio"])
                self.assertEqual(rc3, 0)
                self.assertTrue(m_ap.called)


if __name__ == "__main__":
    unittest.main()
