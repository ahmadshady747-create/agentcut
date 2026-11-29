"""Round 22 (v5.10.0) tests: inverted/adjective tag rejection, head -ing scientific
compound priority, calibrated espeak-ng default speed (142 WPM) with relative
--tts-rate scaling, and peak-headroom-aware loudnorm linear/dynamic switching.
"""
from __future__ import annotations

import os
import tempfile
import unittest
import wave
import math
import struct

from agentcut import autopilot, browser_render, director_browser, tts


class TestV5100TagsEspeakLoudnorm(unittest.TestCase):
    def test_tidal_tags_block_slow_underwater_and_rance_tidal_and_rank_marine_engineering_first(self):
        script = (
            "How do submerged tidal turbines harvest predictable ocean currents without blocking shipping lanes? "
            "Dense seawater spins slow underwater blades, lifting forecasting accuracy from 35% on wind farms to 90% on tidal arrays. "
            "In 1966 France opened the Rance tidal barrage, and in 2016 Scotland connected the first grid-scale seabed array. "
            "That is how marine engineering turns daily lunar tides into steady clean electricity for coastal grids."
        )
        spec = director_browser.script_to_spec(script)
        tags = autopilot._extract_clean_english_tags(spec, max_tags=12)
        low_tags = [t.lower() for t in tags]
        self.assertNotIn("slow_underwater", low_tags)
        self.assertNotIn("rance_tidal", low_tags)
        self.assertEqual(tags[0], "Marine_Engineering")
        self.assertIn("Shipping_Lanes", tags)
        self.assertLess(tags.index("Marine_Engineering"), tags.index("Shipping_Lanes"))

    def test_head_ing_scientific_compound_outranks_modifier_ing_in_scene_1(self):
        script = (
            "How do sealed geothermal loops pull steady earth heat without drilling rigs cracking bedrock? "
            "Circulating fluids tap warm stone below cities, raising winter uptime from 32% on solar arrays to 94% on closed loops. "
            "In 1904 Italy lit the first geothermal bulbs, and in 2023 crews linked deep closed loops to town grids. "
            "That is how thermal engineering turns deep rock heat into clean power for cold towns all year."
        )
        spec = director_browser.script_to_spec(script)
        self.assertEqual(len(spec["scenes"]), 4)
        tags = autopilot._extract_clean_english_tags(spec, max_tags=12)
        self.assertEqual(tags[0], "Thermal_Engineering")
        self.assertIn("Drilling_Rigs", tags)
        self.assertLess(tags.index("Thermal_Engineering"), tags.index("Drilling_Rigs"))

    def test_espeak_default_speed_142_and_relative_rate_scaling(self):
        self.assertEqual(tts.DEFAULT_ESPEAK_SPEED, 142)
        self.assertEqual(tts._parse_espeak_speed("+0%"), 142)
        self.assertEqual(tts._parse_espeak_speed("-10%"), 128)
        self.assertEqual(tts._parse_espeak_speed("+10%"), 156)
        self.assertEqual(tts._parse_espeak_speed(speed=135), 135)

    def test_build_loudnorm_filter_keeps_linear_when_headroom_suffices(self):
        # gain_needed = -14.0 - (-18.0) = +4.0 dB <= headroom = -1.5 - (-6.0) = +4.5 dB
        filt = browser_render.build_loudnorm_filter({
            "input_i": "-18.0",
            "input_tp": "-6.0",
            "input_lra": "5.0",
            "input_thresh": "-28.0",
            "target_offset": "0.2",
        }, target=-14.0)
        self.assertIn("linear=true", filt)
        self.assertIn("measured_I=-18.0", filt)

    def test_build_loudnorm_filter_switches_to_dynamic_when_headroom_narrow(self):
        # Typical espeak-ng high-crest speech: -23.39 LUFS with -0.5 dBTP peak
        # gain_needed = +9.39 dB > headroom = -1.0 dB -> must use linear=false
        filt = browser_render.build_loudnorm_filter({
            "input_i": "-23.39",
            "input_tp": "-0.50",
            "input_lra": "6.2",
            "input_thresh": "-34.0",
            "target_offset": "0.4",
        }, target=-14.0)
        self.assertIn("linear=false", filt)
        self.assertIn("alimiter=", filt)
        self.assertIn("I=-14.0", filt)

    def test_high_crest_wav_reaches_minus_14_lufs_with_dynamic_two_pass(self):
        """Real ffmpeg check: high-crest -23 LUFS / -0.5 dBTP speech-like WAV reaches -14 ± 1.5 LUFS."""
        sr = 24000
        dur = 4.0
        n = int(sr * dur)
        with tempfile.TemporaryDirectory() as tmp:
            raw_wav = os.path.join(tmp, "high_crest.wav")
            out_wav = os.path.join(tmp, "norm.wav")
            with wave.open(raw_wav, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                frames = bytearray()
                for i in range(n):
                    t = i / sr
                    # Spiky amplitude envelope: mostly quiet (~0.08) with brief near-full-scale peaks (~0.92)
                    env = 0.92 if (i % 2400) < 30 else 0.08
                    val = int(max(-32767, min(32767, 32767 * env * math.sin(2 * math.pi * 220 * t))))
                    frames += struct.pack("<h", val)
                wf.writeframes(bytes(frames))

            measured = browser_render.measure_loudness(raw_wav, target=-14.0)
            self.assertIsNotNone(measured)
            filt = browser_render.build_loudnorm_filter(measured, target=-14.0)
            self.assertIn("linear=false", filt)

            import subprocess
            subprocess.run(
                ["ffmpeg", "-y", "-i", raw_wav, "-af", filt, "-ar", "48000", out_wav],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            audit = browser_render.audit_audio_mix(out_wav, target_lufs=-14.0)
            self.assertTrue(audit["ok"], f"Expected loudnorm audit ok, got: {audit}")


if __name__ == "__main__":
    unittest.main()
