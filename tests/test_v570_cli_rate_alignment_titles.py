"""Round 19 (v5.7.0) tests: CLI & MCP --tts-rate wiring, espeak_weighted alignment_mode
reporting, and adaptive .title-long sizing with text-wrap: balance."""

import io
import os
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stdout
from unittest import mock

import agentcut
from agentcut.__main__ import main as cli_main
from agentcut.autopilot import autopilot_produce
from agentcut.director_browser import script_to_spec
from agentcut.flat_reels import build_flat_reels_html
from agentcut.server import TOOLS
from agentcut import tts


class TestV570CliRateAlignmentTitles(unittest.TestCase):
    def test_version_at_least_570(self):
        parts = tuple(int(x) for x in agentcut.__version__.split(".")[:2])
        self.assertGreaterEqual(parts, (5, 7))

    def test_cli_parses_and_forwards_tts_rate(self):
        captured: dict = {}

        def _fake_autopilot(script_txt, out_mp4, **kwargs):
            captured.update(kwargs)
            return True, {"output": out_mp4, "tts_rate": kwargs.get("tts_rate")}

        with tempfile.TemporaryDirectory() as tmpdir:
            out_mp4 = os.path.join(tmpdir, "out.mp4")
            buf = io.StringIO()
            argv = [
                "agentcut", "autopilot", "Test script.", out_mp4,
                "--tts-rate", "-12%", "--tts-provider", "espeak",
            ]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch("agentcut.autopilot.autopilot_produce", side_effect=_fake_autopilot),
                redirect_stdout(buf),
            ):
                rc = cli_main()
            self.assertEqual(rc, 0)
            self.assertEqual(captured.get("tts_rate"), "-12%")
            self.assertEqual(captured.get("tts_provider"), "espeak")

    def test_mcp_schema_includes_tts_rate(self):
        ap_tool = next(t for t in TOOLS if t["name"] == "autopilot_produce")
        props = ap_tool["inputSchema"]["properties"]
        self.assertIn("tts_rate", props)
        self.assertEqual(props["tts_rate"]["default"], "+0%")

    def test_espeak_fallback_reports_espeak_weighted_alignment_mode(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_mp4 = os.path.join(tmpdir, "out.mp4")

            def _fake_espeak(text, output_audio, voice=None, rate="+0%", speed=None, clean_captions=True):
                with wave.open(output_audio, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(b"\x00\x00" * 16000)
                return {
                    "audio": output_audio,
                    "audio_path": output_audio,
                    "duration": 2.5,
                    "voice": "en",
                    "tts_mode": "espeak",
                    "provider": "espeak",
                    "espeak_speed": 155,
                    "fallback": False,
                    "fallback_reason": None,
                    "word_timings": tts.estimate_weighted_word_timings(text, 2.5, clean_captions=clean_captions),
                }

            with (
                mock.patch("agentcut.tts._HAS_EDGE_TTS", False),
                mock.patch("agentcut.tts.shutil.which", return_value="/usr/bin/espeak-ng"),
                mock.patch("agentcut.tts._synthesize_espeak", side_effect=_fake_espeak),
                mock.patch("agentcut.autopilot.render_video", return_value=(True, {"output": out_mp4, "frames": 30})),
            ):
                ok, info = autopilot_produce(
                    "How do ultra-thin spiral desalination membranes turn salty ocean water into safe fresh drinking water? "
                    "Membrane engineering transforms seawater into fresh water.",
                    out_mp4,
                    strict_tts=False,
                )
            self.assertTrue(ok)
            self.assertEqual(info["tts_mode"], "espeak_fallback")
            self.assertEqual(info["alignment_mode"], "espeak_weighted")
            self.assertGreaterEqual(info["espeak_aligned_scenes"], 1)
            self.assertEqual(info["edge_tts_aligned_scenes"], 0)

    def test_adaptive_title_long_class_and_text_wrap_balance(self):
        spec = script_to_spec(
            "How do tiny heart pacemakers keep beating reliably for a decade without changing a battery?\n\n"
            "Modern cells last longer.\n\n"
            "Short title here.",
            format_name="vertical",
            language="auto",
        )
        timings = [{"id": s["id"], "start": i * 4.0, "end": (i + 1) * 4.0, "duration": 4.0} for i, s in enumerate(spec["scenes"])]
        html = build_flat_reels_html(spec, timings)
        self.assertIn("text-wrap:balance", html)
        self.assertIn("h1.title.title-long{font-size:44px;line-height:1.26}", html)
        # Long 90-char title receives title-long; short title does not
        self.assertIn('title title-long anim', html)
        self.assertEqual(html.count('title title-long anim'), 1)


if __name__ == "__main__":
    unittest.main()
