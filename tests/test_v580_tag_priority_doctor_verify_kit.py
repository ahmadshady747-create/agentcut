"""Round 20 (v5.8.0) tests: semantic English tag priority before max_tags=12,
early Playwright preflight in autopilot_produce + tts_providers in doctor_environment,
and verify_publish_kit / CLI 'agentcut verify-kit'."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest import mock

import agentcut
from agentcut.__main__ import main as cli_main
from agentcut.autopilot import _extract_clean_english_tags, autopilot_produce
from agentcut.bundle import verify_publish_kit
from agentcut.director_browser import script_to_spec
from agentcut.preflight import doctor_environment


class TestV580TagPriorityDoctorVerifyKit(unittest.TestCase):
    def test_version_at_least_580(self):
        parts = tuple(int(x) for x in agentcut.__version__.split(".")[:2])
        self.assertGreaterEqual(parts, (5, 8))

    def test_semantic_tag_priority_keeps_last_scene_ing_science_compound(self):
        # Desalination script previously dropped Membrane_Engineering at #13
        desal = (
            "How do ultra-thin spiral desalination membranes turn salty ocean water into safe fresh drinking water? "
            "High-pressure energy recovery turbines cut seawater pumping electricity from 75% in legacy plants to 25% in modern facilities. "
            "In 1960 UCLA chemists cast the first synthetic membrane, and in 2015 coastal cities scaled mega-plants worldwide. "
            "That is how membrane engineering transforms endless seawater into reliable fresh water for arid regions."
        )
        tags = _extract_clean_english_tags(script_to_spec(desal, language="auto"), max_tags=12)
        low_tags = [t.lower() for t in tags]
        self.assertLessEqual(len(tags), 12)
        self.assertIn("membrane_engineering", low_tags)
        self.assertEqual(low_tags[0], "membrane_engineering")

        # Aeroponic farming script with -ing science noun in Scene 4
        aero = (
            "How do stacked indoor vertical farms harvest crisp leafy crops without a single acre of soil? "
            "Fine nutrient mist bathes suspended plant roots, slashing fresh water use from 95% in open fields to 5% in closed towers. "
            "In 1983 NASA botanists grew mist-fed seedlings for orbit, and in 2018 urban warehouses scaled multi-story harvest racks. "
            "That is how aeroponic farming turns empty city buildings into year-round fresh food centers."
        )
        aero_tags = _extract_clean_english_tags(script_to_spec(aero, language="auto"), max_tags=12)
        self.assertIn("aeroponic_farming", [t.lower() for t in aero_tags])

    def test_doctor_reports_tts_providers(self):
        doc = doctor_environment(probe_browser=False)
        self.assertIn("playwright_installed", doc)
        self.assertIn("tts_providers", doc)
        tp = doc["tts_providers"]
        for key in ("edge_tts_installed", "edge_tts_version", "espeak_binary", "espeak_version", "offline_speech_ready"):
            self.assertIn(key, tp)

    def test_autopilot_fails_early_when_playwright_missing_before_tts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_mp4 = os.path.join(tmpdir, "out.mp4")
            with (
                mock.patch("agentcut.autopilot.PLAYWRIGHT_AVAILABLE", False),
                mock.patch("agentcut.autopilot.synthesize_speech") as mock_tts,
            ):
                ok, info = autopilot_produce("Short test script.", out_mp4)
            self.assertFalse(ok)
            self.assertEqual(info.get("code"), "PLAYWRIGHT_MISSING")
            self.assertIn("pip install playwright", info.get("install_hint", ""))
            mock_tts.assert_not_called()

    def test_verify_publish_kit_passes_valid_kit_and_catches_overlap(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create two 1.5s test MP4 files via ffmpeg
            v_mp4 = os.path.join(tmpdir, "vertical_9x16.mp4")
            l_mp4 = os.path.join(tmpdir, "landscape_16x9.mp4")
            for p in (v_mp4, l_mp4):
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=160x90:d=1.5",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", p],
                    check=True, capture_output=True,
                )
            srt_path = os.path.join(tmpdir, "subtitles.srt")
            with open(srt_path, "w", encoding="utf-8") as fh:
                fh.write("1\n00:00:00,000 --> 00:00:00,700\nFirst line.\n\n2\n00:00:00,750 --> 00:00:01,450\nSecond line.\n")
            bundle_path = os.path.join(tmpdir, "project.bundle.zip")
            with zipfile.ZipFile(bundle_path, "w") as zf:
                zf.writestr("spec.json", json.dumps({"scenes": [{"id": "s1", "text": "Hi"}]}))
                zf.writestr("manifest.json", json.dumps({"missing_assets": []}))
            meta_path = os.path.join(tmpdir, "metadata.json")
            with open(meta_path, "w", encoding="utf-8") as fh:
                json.dump({
                    "files": {
                        "vertical_mp4": "vertical_9x16.mp4",
                        "landscape_mp4": "landscape_16x9.mp4",
                        "subtitles_srt": "subtitles.srt",
                        "bundle_zip": "project.bundle.zip",
                    }
                }, fh)

            ok, rep = verify_publish_kit(tmpdir)
            self.assertTrue(ok, rep)
            self.assertTrue(rep["durations_match"])
            self.assertEqual(rep["srt_overlaps"], 0)
            self.assertEqual(rep["bundle_missing_assets"], [])

            # CLI test
            buf = io.StringIO()
            with mock.patch.object(sys, "argv", ["agentcut", "verify-kit", tmpdir]), redirect_stdout(buf):
                rc = cli_main()
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            # Introduce SRT overlap and confirm verify_publish_kit catches it
            with open(srt_path, "w", encoding="utf-8") as fh:
                fh.write("1\n00:00:00,000 --> 00:00:01,000\nOverlap A.\n\n2\n00:00:00,500 --> 00:00:01,400\nOverlap B.\n")
            ok2, rep2 = verify_publish_kit(tmpdir)
            self.assertFalse(ok2)
            self.assertEqual(rep2["srt_overlaps"], 1)


if __name__ == "__main__":
    unittest.main()
