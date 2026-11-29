"""Round 13 (AgentCut v5.1.0) verification tests:
- Semantic Arabic tag grammar (no verb+subject+object pairs like النحل_الشكل, zero duplicate singletons)
- Full English LTR parity (auto language detection, dir="ltr" lang="en", from X% ... to Y% bars, English timeline, English tags)
- Cached A/B Hooks (--ab-hooks inside --publish-kit) generating hook_a & hook_b while reusing Scenes 2..N via use_scene_cache=True
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import agentcut
from agentcut.autopilot import (
    _extract_clean_arabic_tags,
    _extract_clean_english_tags,
    autopilot_produce,
)
from agentcut.director_browser import detect_language, script_to_spec
from agentcut.flat_reels import build_video_html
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


class TestV510SemanticArabicTags(unittest.TestCase):
    def test_honeycomb_tags_reject_subject_object_and_duplicate_singletons(self) -> None:
        honeycomb = (
            "لماذا يبني النحل خلاياه الشمعية بشكل سداسي منتظم بكل دقة؟\n\n"
            "يختار النحل الشكل السداسي لتخزين أكبر كمية رحيق بدل المربعات الواسعة.\n\n"
            "وهكذا توفر الخلية الهندسية المدهشة كمية الشمع الثمينة دون فراغات ضائعة."
        )
        spec = script_to_spec(honeycomb)
        tags = _extract_clean_arabic_tags(spec)
        self.assertIn("الشكل_السداسي", tags)
        self.assertIn("الخلية_الهندسية", tags)
        self.assertNotIn("النحل_الشكل", tags)
        # Words already covered inside compound tags must not appear as redundant singletons
        for dup in ("الشكل", "السداسي", "الخلية", "الشمع"):
            self.assertNotIn(dup, tags)


class TestV510EnglishLTRParity(unittest.TestCase):
    def test_english_auto_detection_ltr_html_bars_timeline_and_tags(self) -> None:
        en_script = (
            "How do wind turbines stay efficient in stormy weather?\n\n"
            "Blade pitch drops power load from 95% in calm wind to 25% during severe gusts.\n\n"
            "Early offshore turbines started in 1991 and by 2024 single blades exceeded one hundred meters.\n\n"
            "Smart engineering keeps clean electricity flowing safely."
        )
        self.assertEqual(detect_language(en_script), "en")
        spec = script_to_spec(en_script)
        self.assertEqual(spec["language"], "en")
        self.assertEqual(spec["series_tag"], "How It Works?")

        stat_sc = next(sc for sc in spec["scenes"] if sc["type"] == "statistic")
        self.assertEqual(stat_sc["stat"]["value"], "25%")
        bars = stat_sc.get("bars") or []
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0]["display"], "95%")
        self.assertEqual(bars[1]["display"], "25%")
        self.assertIn("calm", bars[0]["label"].lower())
        self.assertIn("gusts", bars[1]["label"].lower())

        tl_sc = next(sc for sc in spec["scenes"] if sc["type"] == "timeline")
        self.assertEqual(tl_sc["icon"], "clock")
        items = tl_sc.get("items") or []
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["tag"], "1991")
        self.assertEqual(items[1]["tag"], "2024")
        self.assertFalse(items[1]["text"].startswith("2024"))

        timings = [{"id": sc["id"], "start": i * 3.0, "duration": 3.0, "words": []} for i, sc in enumerate(spec["scenes"])]
        html = build_video_html(spec, timings, embed_font=False)
        self.assertIn('<html dir="ltr" lang="en">', html)
        self.assertIn("lang-en", html)

        tags = _extract_clean_english_tags(spec)
        self.assertIn("Wind_Turbines", tags)
        self.assertNotIn("1991", tags)
        self.assertNotIn("2024", tags)


class TestV510PublishKitABHooks(unittest.TestCase):
    def test_ab_hooks_generates_two_variants_reusing_scenes_2_to_n(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "wavs")
            os.makedirs(adir, exist_ok=True)
            _make_wav(os.path.join(adir, "s1.wav"), 220, 2.0)
            _make_wav(os.path.join(adir, "s2.wav"), 300, 2.2)
            _make_wav(os.path.join(adir, "s3.wav"), 380, 2.1)
            _make_wav(os.path.join(adir, "s4.wav"), 440, 2.0)

            render_calls: list[dict] = []

            def _fake_render(spec, out_path, **kwargs):
                render_calls.append({
                    "out": os.path.basename(out_path),
                    "format": spec.get("format"),
                    "s1_title": spec["scenes"][0].get("title"),
                    "use_scene_cache": kwargs.get("use_scene_cache"),
                })
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with open(out_path, "wb") as fh:
                    fh.write(b"FAKE_MP4")
                return True, {"output": out_path, "frames": 30, "cache_hits": 3 if "hook_b" in out_path else 0}

            en_script = (
                "How do wind turbines stay efficient in stormy weather?\n\n"
                "Blade pitch drops power load from 95% in calm wind to 25% during severe gusts.\n\n"
                "Early offshore turbines started in 1991 and by 2024 single blades exceeded one hundred meters.\n\n"
                "Smart engineering keeps clean electricity flowing safely."
            )
            out_mp4 = os.path.join(tmp, "wind.mp4")
            with mock.patch("agentcut.autopilot.render_video", side_effect=_fake_render):
                ok, info = autopilot_produce(
                    en_script,
                    out_mp4,
                    tts_provider="audio-dir",
                    audio_dir=adir,
                    publish_kit=True,
                    ab_hooks=True,
                )
            self.assertTrue(ok, info)
            ab = info["publish_kit"]["files"]["ab_hooks"]
            self.assertIsNotNone(ab)
            self.assertTrue(os.path.isfile(ab["hook_a_mp4"]))
            self.assertTrue(os.path.isfile(ab["hook_b_mp4"]))
            self.assertEqual(ab["reused_scenes"], ["s2", "s3", "s4"])
            self.assertEqual(ab["hook_b_cache_hits"], 3)

            hb_call = next(c for c in render_calls if c["out"] == "hook_b_vertical.mp4")
            self.assertTrue(hb_call["use_scene_cache"])
            self.assertTrue(hb_call["s1_title"].startswith("Wait —"))

            with open(info["publish_kit"]["metadata_path"], "r", encoding="utf-8") as mfh:
                meta = json.load(mfh)
            self.assertEqual(meta["language"], "en")
            self.assertIn("Chapters:", meta["description"])

    def test_mcp_autopilot_exposes_ab_hooks_and_language(self) -> None:
        ap_tool = next(t for t in TOOLS if t["name"] == "autopilot_produce")
        props = ap_tool["inputSchema"]["properties"]
        self.assertIn("ab_hooks", props)
        self.assertIn("language", props)

    def test_version_is_510(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (5, 1))


if __name__ == "__main__":
    unittest.main()
