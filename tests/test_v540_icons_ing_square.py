"""Round 16 (AgentCut v5.4.0) verification tests:
- 4 new custom flat-editorial SVG icons: train, bridge, plane, headphones (108 total)
- _EN_ING_NOUN_WHITELIST restoring Biomimetic_Engineering / Quantum_Computing while keeping participles blocked
- --include-square inside --publish-kit producing square_1x1.mp4 (1080x1080) with unified target_duration in bundle & metadata.json
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from unittest import mock

import agentcut
from agentcut.autopilot import _extract_clean_english_tags, autopilot_produce
from agentcut.director_browser import _pick_icon, script_to_spec
from agentcut.icons import ICONS, icon_svg
from agentcut.server import TOOLS


def _make_wav(path: str, freq: int, dur: float) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"sine=f={freq}:r=44100:d={dur:.2f}",
            "-ac", "2", path,
        ],
        check=True,
        capture_output=True,
    )


class TestV540CustomIconsAndIngNouns(unittest.TestCase):
    def test_custom_icons_exist_and_match_bilingually(self) -> None:
        self.assertGreaterEqual(len(ICONS), 108)
        for name in ("train", "bridge", "plane", "headphones"):
            self.assertIn(name, ICONS)
            svg = icon_svg(name)
            self.assertIn("<svg", svg)
            self.assertNotIn("؟</text>", svg)

        self.assertEqual(_pick_icon("High-speed trains glide through tunnels.", 0, set()), "train")
        self.assertEqual(_pick_icon("تتحرك القطارات السريعة بدقة.", 0, set()), "train")
        self.assertEqual(_pick_icon("Suspension bridges span wide rivers.", 0, set()), "bridge")
        self.assertEqual(_pick_icon("Commercial planes cruise at high altitude.", 0, set()), "plane")
        self.assertEqual(_pick_icon("Wireless headphones cancel cabin noise.", 0, set()), "headphones")

    def test_ing_science_nouns_recalled_while_participles_stay_blocked(self) -> None:
        trains = (
            "How do high-speed trains glide through mountain tunnels quietly?\n\n"
            "Kingfisher-inspired nose cones cut sonic boom pressure from 90% on flat fronts to 30% on tapered tips.\n\n"
            "Wind tunnel trials began in 1994 and by 2024 modern rail networks adopted sleek aerodynamics.\n\n"
            "Biomimetic engineering moves passengers smoothly."
        )
        spec = script_to_spec(trains)
        self.assertEqual(spec["scenes"][0]["icon"], "train")
        tags = _extract_clean_english_tags(spec)
        self.assertIn("Biomimetic_Engineering", tags)
        self.assertNotIn("Passengers_Smoothly", tags)

        qc = script_to_spec(
            "How does quantum computing use liquid cooling?\n\n"
            "Dropping temperatures from 90% heat load to 10% stabilizes qubits."
        )
        q_tags = _extract_clean_english_tags(qc)
        self.assertIn("Quantum_Computing", q_tags)
        self.assertIn("Liquid_Cooling", q_tags)
        self.assertNotIn("Dropping_Temperatures", q_tags)


class TestV540PublishKitSquareFormat(unittest.TestCase):
    def test_include_square_renders_1x1_and_packages_in_bundle_and_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "wavs")
            os.makedirs(adir, exist_ok=True)
            _make_wav(os.path.join(adir, "s1.wav"), 220, 2.0)
            _make_wav(os.path.join(adir, "s2.wav"), 330, 2.2)
            _make_wav(os.path.join(adir, "s3.wav"), 440, 2.1)

            seen_formats: list[tuple[str, float | None]] = []

            def _fake_render(spec, out_path, **kwargs):
                seen_formats.append((str(spec.get("format", "vertical")), spec.get("target_duration")))
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with open(out_path, "wb") as fh:
                    fh.write(b"FAKE_MP4_" + str(spec.get("format", "")).encode("ascii"))
                return True, {"output": out_path, "frames": 30}

            script = (
                "How do suspension bridges survive heavy wind?\n\n"
                "Aerodynamic bridge decks cut sway from 85% in open gales to 15% with steel dampers.\n\n"
                "Modern civil engineering keeps commuters crossing safely."
            )
            out_mp4 = os.path.join(tmp, "bridge.mp4")
            with mock.patch("agentcut.autopilot.render_video", side_effect=_fake_render):
                ok, info = autopilot_produce(
                    script,
                    out_mp4,
                    tts_provider="audio-dir",
                    audio_dir=adir,
                    publish_kit=True,
                    include_square=True,
                )
            self.assertTrue(ok, info)
            fmts = [f for f, _td in seen_formats]
            self.assertIn("vertical", fmts)
            self.assertIn("landscape", fmts)
            self.assertIn("square", fmts)

            sq_td = next(td for f, td in seen_formats if f == "square")
            self.assertAlmostEqual(sq_td, info["duration"], delta=0.01)

            kit_files = info["publish_kit"]["files"]
            self.assertTrue(os.path.isfile(kit_files["square_mp4"]))

            with open(info["publish_kit"]["metadata_path"], "r", encoding="utf-8") as mfh:
                meta = json.load(mfh)
            self.assertEqual(meta["files"]["square_mp4"], kit_files["square_mp4"])

            with zipfile.ZipFile(kit_files["bundle_zip"], "r") as zf:
                names = set(zf.namelist())
            self.assertIn("exports/square_1x1.mp4", names)

    def test_mcp_autopilot_exposes_include_square(self) -> None:
        ap_tool = next(t for t in TOOLS if t["name"] == "autopilot_produce")
        self.assertIn("include_square", ap_tool["inputSchema"]["properties"])

    def test_version_is_540(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (5, 4))


if __name__ == "__main__":
    unittest.main()
