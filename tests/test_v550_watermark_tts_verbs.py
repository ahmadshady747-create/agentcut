"""Round 17 (v5.5.0) tests: vertical watermark clearance, smart English title clipping,
auto TTS fallback chain (edge -> espeak -> tone), and deeper English verb/positional tag filtering."""

import os
import tempfile
import unittest
from unittest import mock

import agentcut
from agentcut.autopilot import _extract_clean_english_tags
from agentcut.director_browser import _short_title, script_to_spec
from agentcut.flat_reels import build_flat_reels_html
from agentcut import tts


class TestV550WatermarkTitlesTtsVerbs(unittest.TestCase):
    def test_version_at_least_550(self):
        parts = tuple(int(x) for x in agentcut.__version__.split(".")[:2])
        self.assertGreaterEqual(parts, (5, 5))

    def test_vertical_watermark_clearance_css(self):
        spec = script_to_spec(
            "How do curved airplane winglets slash jet fuel burn mid-flight? "
            "Upturned tips tame swirling wingtip vortices, cutting aerodynamic drag from 90% on flat wings to 65% on modern jets.",
            format_name="vertical",
            language="auto",
        )
        timings = [{"id": s["id"], "start": i * 4.0, "end": (i + 1) * 4.0, "duration": 4.0} for i, s in enumerate(spec["scenes"])]
        html = build_flat_reels_html(spec, timings)
        self.assertIn(".scene{position:absolute;inset:0;padding:44px 42px 58px;", html)
        self.assertIn("padding-bottom:18px;position:relative;z-index:6}", html)
        self.assertIn(".brand-watermark{position:absolute;bottom:10px;left:22px;font-size:17px;", html)

    def test_smart_english_title_clipping(self):
        # Timeline scene: breaks cleanly before ", and in 2014"
        s3 = "In 1976 NASA tested early vertical winglets, and in 2014 commercial airlines adopted split-scimitar designs worldwide."
        t3 = _short_title(s3)
        self.assertEqual(t3, "In 1976 NASA tested early vertical winglets")
        self.assertNotIn("2014", t3)

        # Explanatory conclusion: keeps full single-clause sentence intact (no cut before "into")
        s4 = "That is how aerospace engineering turns tiny wing curves into billions of saved gallons every year."
        t4 = _short_title(s4)
        self.assertIn("into billions of saved gallons every year", t4)

        # Bars scene: trims cleanly before "from 90%"
        s2 = "Upturned tips tame swirling wingtip vortices, cutting aerodynamic drag from 90% on flat wings to 65% on modern jets."
        t2 = _short_title(s2)
        self.assertEqual(t2, "Upturned tips tame swirling wingtip vortices, cutting aerodynamic drag")

    def test_winglets_tags_no_slash_or_tame_and_keep_aerospace_engineering(self):
        script = (
            "How do curved airplane winglets slash jet fuel burn mid-flight? "
            "Upturned tips tame swirling wingtip vortices, cutting aerodynamic drag from 90% on flat wings to 65% on modern jets. "
            "In 1976 NASA tested early vertical winglets, and in 2014 commercial airlines adopted split-scimitar designs worldwide. "
            "That is how aerospace engineering turns tiny wing curves into billions of saved gallons every year."
        )
        spec = script_to_spec(script, language="auto")
        tags = _extract_clean_english_tags(spec)
        low_tags = [t.lower() for t in tags]
        self.assertNotIn("slash_jet", low_tags)
        self.assertNotIn("tips_tame", low_tags)
        self.assertTrue(all("slash" not in t and "tame" not in t for t in low_tags), f"Unexpected verb tag in {tags}")
        self.assertIn("aerospace_engineering", low_tags)
        self.assertIn("wingtip_vortices", low_tags)
        self.assertIn("aerodynamic_drag", low_tags)

    def test_positional_verb_guard_blocks_unlisted_verb_in_how_do_question(self):
        # 'shed' is intentionally NOT in _EN_EXPLAINER_VERBS; positional guard must still block it
        script = (
            "How do super-white roof paints shed summer heat into deep space? "
            "That is how radiative cooling turns ordinary roofs into zero-energy air conditioners for hot cities."
        )
        spec = script_to_spec(script, language="auto")
        tags = _extract_clean_english_tags(spec)
        low_tags = [t.lower() for t in tags]
        self.assertTrue(all("shed" not in t for t in low_tags), f"Positional guard missed 'shed': {tags}")
        self.assertIn("radiative_cooling", low_tags)

    def test_auto_tts_fallback_uses_espeak_before_tone(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_wav = os.path.join(tmpdir, "s1.wav")
            out_srt = os.path.join(tmpdir, "s1.srt")

            def _fake_espeak(text, output_audio, voice=None, **kwargs):
                with open(output_audio, "wb") as fh:
                    fh.write(b"RIFF....WAVE")
                return {
                    "audio": output_audio,
                    "audio_path": output_audio,
                    "duration": 2.4,
                    "voice": "en",
                    "tts_mode": "espeak",
                    "provider": "espeak",
                    "fallback": False,
                    "fallback_reason": None,
                    "word_timings": [],
                }

            with (
                mock.patch.object(tts, "_HAS_EDGE_TTS", False),
                mock.patch.object(tts, "edge_tts", None),
                mock.patch("agentcut.tts.shutil.which", return_value="/usr/bin/espeak-ng"),
                mock.patch.object(tts, "_synthesize_espeak", side_effect=_fake_espeak),
            ):
                res = tts.synthesize_speech(
                    "Radiative cooling chills roofs passively.",
                    out_wav,
                    output_srt=out_srt,
                    provider="auto",
                    strict=False,
                )
            self.assertEqual(res.get("tts_mode"), "espeak_fallback")
            self.assertTrue(res.get("fallback"))
            self.assertEqual(res.get("provider"), "espeak")
            self.assertEqual(res.get("fallback_reason"), "edge_tts_not_installed")
            self.assertTrue(os.path.isfile(out_srt))

    def test_auto_tts_fallback_to_tone_when_espeak_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_wav = os.path.join(tmpdir, "s1.wav")
            with (
                mock.patch.object(tts, "_HAS_EDGE_TTS", False),
                mock.patch.object(tts, "edge_tts", None),
                mock.patch("agentcut.tts.shutil.which", return_value=None),
            ):
                res = tts.synthesize_speech(
                    "Radiative cooling chills roofs passively.",
                    out_wav,
                    provider="auto",
                    strict=False,
                )
            self.assertEqual(res.get("tts_mode"), "offline_fallback")
            self.assertTrue(res.get("fallback"))

    def test_strict_tts_forbids_espeak_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_wav = os.path.join(tmpdir, "s1.wav")
            with (
                mock.patch.object(tts, "_HAS_EDGE_TTS", False),
                mock.patch.object(tts, "edge_tts", None),
                mock.patch("agentcut.tts.shutil.which", return_value="/usr/bin/espeak-ng"),
            ):
                res = tts.synthesize_speech(
                    "Radiative cooling chills roofs passively.",
                    out_wav,
                    provider="auto",
                    strict=True,
                )
            self.assertEqual(res.get("code"), "STRICT_TTS_FAILED")
            self.assertEqual(res.get("tts_mode"), "failed")


if __name__ == "__main__":
    unittest.main()
