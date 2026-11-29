"""Round 21 (v5.9.0) tests: ASCII '?' sentence splitting, pure adj+adj & bathe/bathes tag filtering,
real espeak_version parsing in doctor, edge-tts short-circuit in autopilot, and verify-kit --require-square."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile
from contextlib import redirect_stdout
from unittest import mock

import agentcut
from agentcut.__main__ import main as cli_main
from agentcut.autopilot import _extract_clean_english_tags, autopilot_produce
from agentcut.bundle import verify_publish_kit
from agentcut.director_browser import script_to_spec
from agentcut.preflight import doctor_environment
from agentcut import tts


class TestV590SentSplitShortCircuitSquareVerify(unittest.TestCase):
    def test_version_at_least_590(self):
        parts = tuple(int(x) for x in agentcut.__version__.split(".")[:2])
        self.assertGreaterEqual(parts, (5, 9))

    def test_ascii_question_mark_splits_single_paragraph_into_4_scenes(self):
        script = (
            "How do submerged tidal turbines harvest predictable ocean currents without blocking shipping lanes? "
            "Dense seawater spins slow underwater blades, lifting forecasting accuracy from 35% on wind farms to 90% on tidal arrays. "
            "In 1966 France opened the Rance tidal barrage, and in 2016 Scotland connected the first grid-scale seabed array. "
            "That is how marine engineering turns daily lunar tides into steady clean electricity for coastal grids."
        )
        spec = script_to_spec(script, language="auto")
        self.assertEqual(len(spec["scenes"]), 4)
        self.assertEqual(spec["scenes"][0]["type"], "intro")
        self.assertIn(spec["scenes"][1]["type"], ("bars", "statistic"))
        self.assertEqual(spec["scenes"][2]["type"], "timeline")

    def test_tags_filter_bathes_and_pure_adjective_pairs(self):
        aero = (
            "How do stacked indoor vertical farms harvest crisp leafy crops without a single acre of soil? "
            "Fine nutrient mist bathes suspended plant roots, slashing fresh water use from 95% in open fields to 5% in closed towers. "
            "In 1983 NASA botanists grew mist-fed seedlings for orbit, and in 2018 urban warehouses scaled multi-story harvest racks. "
            "That is how aeroponic farming turns empty city buildings into year-round fresh food centers."
        )
        tags = _extract_clean_english_tags(script_to_spec(aero, language="auto"), max_tags=12)
        low = [t.lower() for t in tags]
        self.assertIn("aeroponic_farming", low)
        self.assertNotIn("mist_bathes", low)
        self.assertNotIn("crisp_leafy", low)
        self.assertNotIn("safe_fresh", low)

    def test_doctor_extracts_numeric_espeak_version(self):
        fake_proc = mock.Mock(
            returncode=0,
            stdout="eSpeak NG text-to-speech: 1.51  Data at: /usr/lib/x86_64-linux-gnu/espeak-ng-data\n",
            stderr="",
        )
        with (
            mock.patch("agentcut.preflight.shutil.which", side_effect=lambda name: "/usr/bin/espeak-ng" if name == "espeak-ng" else f"/usr/bin/{name}"),
            mock.patch("agentcut.preflight.subprocess.run", return_value=fake_proc),
        ):
            doc = doctor_environment(probe_browser=False)
        self.assertEqual(doc["tts_providers"]["espeak_version"], "1.51")

    def test_edge_tts_failure_short_circuits_remaining_scenes_to_espeak(self):
        called_providers: list[str] = []

        def _fake_synth(text, out_audio, voice=None, strict=False, provider="auto", rate="+0%", **kwargs):
            called_providers.append(provider)
            with wave.open(out_audio, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(b"\x00\x00" * 16000)
            wt = tts.estimate_weighted_word_timings(text, 2.0)
            if provider == "auto":
                return {
                    "audio": out_audio,
                    "audio_path": out_audio,
                    "duration": 2.0,
                    "voice": "en",
                    "tts_mode": "espeak_fallback",
                    "provider": "espeak",
                    "fallback": True,
                    "fallback_reason": "SSL_PROXY_ERROR",
                    "word_timings": wt,
                }
            return {
                "audio": out_audio,
                "audio_path": out_audio,
                "duration": 2.0,
                "voice": "en",
                "tts_mode": "espeak",
                "provider": "espeak",
                "fallback": False,
                "fallback_reason": None,
                "word_timings": wt,
            }

        with tempfile.TemporaryDirectory() as tmpdir:
            out_mp4 = os.path.join(tmpdir, "out.mp4")
            with (
                mock.patch("agentcut.autopilot.synthesize_speech", side_effect=_fake_synth),
                mock.patch("agentcut.autopilot.render_video", return_value=(True, {"output": out_mp4, "frames": 30})),
            ):
                ok, info = autopilot_produce(
                    "First question here? Second sentence with 80% to 20% drop. Third sentence in 1990 and 2020.",
                    out_mp4,
                    strict_tts=False,
                )
            self.assertTrue(ok)
            # Scene 1 tried 'auto', Scenes 2 & 3 short-circuited directly to 'espeak'
            self.assertEqual(called_providers[0], "auto")
            self.assertTrue(all(p == "espeak" for p in called_providers[1:]), called_providers)
            # Only ONE consolidated fallback warning (not 3 duplicates)
            self.assertEqual(len(info["warnings"]), 1)
            self.assertEqual(info["tts_mode"], "espeak_fallback")
            self.assertEqual(info["alignment_mode"], "espeak_weighted")

    def test_verify_kit_require_square_fails_without_square_and_passes_with_square(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            for fname in ("vertical_9x16.mp4", "landscape_16x9.mp4"):
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=160x90:d=1.5",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", os.path.join(tmpdir, fname)],
                    check=True, capture_output=True,
                )
            with open(os.path.join(tmpdir, "subtitles.srt"), "w", encoding="utf-8") as fh:
                fh.write("1\n00:00:00,000 --> 00:00:01,000\nLine one.\n")
            with zipfile.ZipFile(os.path.join(tmpdir, "project.bundle.zip"), "w") as zf:
                zf.writestr("spec.json", json.dumps({"scenes": [{"id": "s1", "text": "Hi"}]}))
                zf.writestr("manifest.json", json.dumps({"missing_assets": []}))
            meta = {
                "include_square": False,
                "files": {
                    "vertical_mp4": "vertical_9x16.mp4",
                    "landscape_mp4": "landscape_16x9.mp4",
                    "square_mp4": None,
                    "srt": "subtitles.srt",
                    "bundle_zip": "project.bundle.zip",
                },
            }
            with open(os.path.join(tmpdir, "metadata.json"), "w", encoding="utf-8") as fh:
                json.dump(meta, fh)

            # Without --require-square: passes
            ok_plain, _ = verify_publish_kit(tmpdir)
            self.assertTrue(ok_plain)

            # With --require-square via CLI: fails loudly
            buf = io.StringIO()
            with mock.patch.object(sys, "argv", ["agentcut", "verify-kit", tmpdir, "--require-square"]), redirect_stdout(buf):
                rc = cli_main()
            self.assertEqual(rc, 1)
            self.assertFalse(json.loads(buf.getvalue())["ok"])

            # Now add square_1x1.mp4 & update metadata.json -> passes with --require-square!
            sq_path = os.path.join(tmpdir, "square_1x1.mp4")
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=160x160:d=1.5",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", sq_path],
                check=True, capture_output=True,
            )
            meta["include_square"] = True
            meta["files"]["square_mp4"] = "square_1x1.mp4"
            with open(os.path.join(tmpdir, "metadata.json"), "w", encoding="utf-8") as fh:
                json.dump(meta, fh)

            buf2 = io.StringIO()
            with mock.patch.object(sys, "argv", ["agentcut", "verify-kit", tmpdir, "--require-square"]), redirect_stdout(buf2):
                rc2 = cli_main()
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(buf2.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
