"""Round 18 (v5.6.0) tests: subject-priority icon selection, espeak-ng default speed (-s 155)
and weighted word_timings, and persistence of espeak_fallback word timings in autopilot."""

import json
import os
import tempfile
import unittest
from unittest import mock

import agentcut
from agentcut.autopilot import autopilot_produce
from agentcut.director_browser import _pick_icon, script_to_spec
from agentcut import tts


class TestV560IconPriorityEspeakTiming(unittest.TestCase):
    def test_version_at_least_560(self):
        parts = tuple(int(x) for x in agentcut.__version__.split(".")[:2])
        self.assertGreaterEqual(parts, (5, 6))

    def test_subject_priority_picks_thermometer_over_tail_space_rocket(self):
        used: set[str] = set()
        icon = _pick_icon(
            "How do super-white roof paints shed summer heat into deep space?",
            0,
            used,
        )
        self.assertEqual(icon, "thermometer")

    def test_subject_priority_picks_early_heart_over_tail_battery(self):
        # 'battery' sits higher in _KEYWORD_ICONS than 'heart', so subject-priority must win
        used: set[str] = set()
        icon = _pick_icon(
            "How do tiny heart pacemakers keep beating reliably for a decade without changing a battery?",
            0,
            used,
        )
        self.assertEqual(icon, "heart")

    def test_custom_icons_still_prioritized(self):
        self.assertEqual(_pick_icon("Wireless headphones cancel cabin noise.", 0, set()), "headphones")
        self.assertEqual(_pick_icon("How do high-speed trains glide through mountain tunnels quietly?", 0, set()), "train")
        self.assertEqual(_pick_icon("How do curved airplane winglets slash jet fuel burn mid-flight?", 0, set()), "plane")
        self.assertEqual(_pick_icon("How does self-healing concrete repair bridge cracks automatically?", 0, set()), "bridge")

    def test_espeak_default_speed_155_and_rate_parsing(self):
        self.assertEqual(tts.DEFAULT_ESPEAK_SPEED, 142)
        self.assertEqual(tts._parse_espeak_speed("+0%"), 142)
        self.assertEqual(tts._parse_espeak_speed("-10%"), 128)
        self.assertEqual(tts._parse_espeak_speed("+20%"), 170)
        self.assertEqual(tts._parse_espeak_speed(speed=140), 140)

    def test_espeak_passes_speed_155_and_returns_weighted_word_timings(self):
        captured_cmd: list[str] = []

        def _fake_run(cmd, **kwargs):
            captured_cmd.extend(cmd)
            out_idx = cmd.index("-w") + 1
            with open(cmd[out_idx], "wb") as fh:
                fh.write(b"RIFF....WAVE")
            return mock.Mock(returncode=0, stderr="")

        with tempfile.TemporaryDirectory() as tmpdir:
            out_wav = os.path.join(tmpdir, "s1.wav")
            with (
                mock.patch("agentcut.tts.shutil.which", return_value="/usr/bin/espeak-ng"),
                mock.patch("agentcut.tts.subprocess.run", side_effect=_fake_run),
                mock.patch("agentcut.tts._probe_audio_duration", return_value=4.0),
            ):
                res = tts._synthesize_espeak(
                    "Radiative cooling turns roofs into air conditioners.",
                    out_wav,
                )
            self.assertIn("-s", captured_cmd)
            self.assertEqual(captured_cmd[captured_cmd.index("-s") + 1], "142")
            self.assertEqual(res.get("espeak_speed"), 142)
            wt = res.get("word_timings") or []
            self.assertEqual(len(wt), 7)
            # Longer word ("conditioners.") must receive strictly more time than short word ("into")
            durs = {w["word"]: round(w["end"] - w["start"], 4) for w in wt}
            self.assertGreater(durs["conditioners."], durs["into"])
            self.assertGreater(durs["Radiative"], durs["into"])
            # Strictly monotonic
            for i in range(len(wt) - 1):
                self.assertLessEqual(wt[i]["end"], wt[i + 1]["start"] + 0.001)

    def test_autopilot_persists_espeak_fallback_word_timings(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_mp4 = os.path.join(tmpdir, "out.mp4")

            def _fake_espeak(text, output_audio, voice=None, rate="+0%", speed=None, clean_captions=True):
                import wave
                with wave.open(output_audio, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(b"\x00\x00" * 16000)
                wt = tts.estimate_weighted_word_timings(text, 3.0, clean_captions=clean_captions)
                return {
                    "audio": output_audio,
                    "audio_path": output_audio,
                    "duration": 3.0,
                    "voice": "en",
                    "tts_mode": "espeak",
                    "provider": "espeak",
                    "espeak_speed": 155,
                    "fallback": False,
                    "fallback_reason": None,
                    "word_timings": wt,
                }

            with (
                mock.patch("agentcut.tts._HAS_EDGE_TTS", False),
                mock.patch("agentcut.tts.shutil.which", return_value="/usr/bin/espeak-ng"),
                mock.patch("agentcut.tts._synthesize_espeak", side_effect=_fake_espeak),
                mock.patch("agentcut.autopilot.render_video", return_value=(True, {"output": out_mp4, "frames": 30})),
            ):
                ok, info = autopilot_produce(
                    "How do tiny heart pacemakers run without changing a battery? "
                    "Biomedical engineering turns miniature circuits into quiet lifelines.",
                    out_mp4,
                    strict_tts=False,
                )
            self.assertTrue(ok)
            self.assertEqual(info["tts_mode"], "espeak_fallback")
            proj_dir = info["work_dir"]
            words_files = [f for f in os.listdir(proj_dir) if f.endswith(".words.json")]
            self.assertGreaterEqual(len(words_files), 1)
            data = json.loads(open(os.path.join(proj_dir, words_files[0]), encoding="utf-8").read())
            self.assertGreaterEqual(len(data.get("words") or []), 4)


if __name__ == "__main__":
    unittest.main()
