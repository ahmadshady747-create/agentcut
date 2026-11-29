"""Tests for AgentCut v3.6.0 Universal Hybrid Compositing Core (Batch 1)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agentcut import editorial_media, flat_reels  # noqa: E402


def _timings(scenes: list[dict], dur: float = 6.0) -> list[dict]:
    out = []
    t = 0.0
    for sc in scenes:
        words = sc["text"].split()
        out.append({
            "id": sc["id"],
            "start": round(t, 3),
            "duration": dur,
            "audio_start": round(t, 3),
            "words": flat_reels.even_word_timings(words, t, t + dur),
        })
        t += dur
    return out


class TestUniversalHybridCompositingV360(unittest.TestCase):
    def test_editorial_looks_catalog(self):
        looks = editorial_media.list_editorial_looks()
        self.assertEqual(set(looks), {"clean_broadcast", "vox_paper", "investigative_noir", "archive_vhs"})

    def test_universal_backdrop_and_broll_cuts_on_any_scene(self):
        scenes = [
            {
                "id": "s1",
                "type": "statistic",
                "title": "الإيرادات النفطية",
                "stat": {"value": "94.2B", "label": "مليار دينار ليبي"},
                "body": "مليار دينار ليبي",
                "backdrop": {
                    "image": "tripoli.jpg",
                    "ken_burns": "zoom_in",
                    "blur": 6,
                    "scrim": 0.62,
                    "focus_rack": True,
                },
                "narration": "s1.wav",
                "text": "بلغت مبيعات النفط أربعة وتسعين مليار دينار.",
            },
            {
                "id": "s2",
                "type": "news_clipping",
                "title": "تقطيع متعدد للوسائط",
                "publication": "تقرير ميداني",
                "date": "2026",
                "headline": "لقطات متتابعة تحت قصاصة الخبر",
                "excerpt": "تتبدل الخلفية [[كل ثانيتين]] مع استمرار القراءة.",
                "broll_cuts": [
                    {"image": "cut1.jpg", "duration": 2.0, "ken_burns": "zoom_in"},
                    {"image": "cut2.jpg", "duration": 2.0, "ken_burns": "pan_left"},
                    {"video": "cut3.mp4", "duration": 2.0, "ken_burns": "zoom_out"},
                ],
                "narration": "s2.wav",
                "text": "تتبدل الخلفية كل ثانيتين مع استمرار القراءة.",
            },
        ]
        spec = {
            "id": "hybrid_backdrop_test",
            "palette": "editorial",
            "format": "vertical",
            "look": "vox_paper",
            "tilt_3d": True,
            "scenes": scenes,
        }
        ok, errs = flat_reels.validate_reel_spec(spec)
        self.assertTrue(ok, f"Validation failed: {errs}")

        html = flat_reels.build_flat_reels_html(spec, _timings(scenes), embed_font=False)
        self.assertNotIn("@keyframes", html)
        self.assertNotIn("transition:", html)
        self.assertNotIn("animation:", html)

        self.assertIn('data-look="vox_paper"', html)
        self.assertIn("ed-backdrop-layer", html)
        self.assertIn("ed-bcut", html)
        self.assertIn('data-focus-rack="1"', html)
        self.assertIn("ed-grain-overlay", html)
        self.assertIn("has-backdrop", html)

        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        proc = subprocess.run(["node", "--check"], input=scripts[-1], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
