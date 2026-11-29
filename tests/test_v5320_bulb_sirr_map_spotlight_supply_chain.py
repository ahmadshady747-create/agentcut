"""Round 44 (v5.32.0) tests: removed generic narrative "سر" from bulb (Lake Hillier S2 -> leaf),
live map_spotlight activation on middle multi-country scene (Global Supply-Chain sample),
and clean compound Arabic tags verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


HILLIER_SCRIPT = (
    "على جزيرة نائية جنوب أستراليا تختبئ بحيرة هيلير بلونها الوردي اللامع الذي يبدو كلوحة مرسومة بالفرشاة.\n"
    "سرّ هذا اللون الفريد يعود إلى نوع خاص من الطحالب الدقيقة تعيش في المياه المالحة وتنتج صبغة طبيعية زاهية.\n"
    "والغريب أن لون البحيرة لا يتغيّر حتى لو أخذت منها كوباً صغيراً، إذ يبقى وردياً صافياً تحت أشعة الشمس.\n"
    "ورغم ملوحتها العالية فإن السباحة فيها آمنة تماماً، وتُعد اليوم واحدة من أكثر المعالم الطبيعية جذباً للتصوير الجوي."
)

SUPPLY_CHAIN_SCRIPT = (
    "تبدأ رحلة الحاوية المعدنية من مصنع صغير لتجميع الأجهزة الذكية قبل إغلاقها وشحنها نحو الميناء البحري.\n"
    "تبحر السفينة العملاقة من الصين عبر المحيط الهندي ثم تعبر قناة السويس في مصر في طريقها نحو إيطاليا.\n"
    "وخلال أسابيع الإبحار تراقب أنظمة التتبع الرقمية درجة الحرارة وموقع كل حاوية بدقة لحظة بلحظة.\n"
    "وحين تصل السلعة إلى المتجر القريب، تكون قد قطعت آلاف الكيلومترات عبر شبكة تجارية مترابطة."
)


class TestV5320BulbSirrMapSpotlightSupplyChain(unittest.TestCase):
    def test_hillier_regression_s2_picks_leaf_instead_of_bulb(self):
        spec = director_browser.script_to_spec(HILLIER_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "globe")
        self.assertEqual(scenes[1]["icon"], "leaf")
        self.assertNotEqual(scenes[1]["icon"], "bulb")
        self.assertEqual(scenes[2]["icon"], "sun")
        self.assertEqual(scenes[3]["icon"], "camera")

    def test_supply_chain_s2_activates_map_spotlight_with_countries_and_renders_svg_map(self):
        spec = director_browser.script_to_spec(SUPPLY_CHAIN_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "map_spotlight")
        for code in ("CHN", "EGY", "ITA"):
            self.assertIn(code, s2.get("countries") or [])
        self.assertTrue(s2.get("focus_country") in ("CHN", "EGY", "ITA"))
        self.assertGreaterEqual(len(s2["title"].split()), 14)

        timings = [
            {
                "id": sc["id"],
                "start": i * 3.0,
                "end": (i + 1) * 3.0,
                "audio_start": i * 3.0,
                "duration": 3.0,
                "words": [{"word": w, "start": i * 3.0 + j * 0.2, "end": i * 3.0 + (j + 1) * 0.2}
                          for j, w in enumerate(sc["text"].split())],
            }
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn("map-svg", html)

    def test_supply_chain_sample_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(SUPPLY_CHAIN_SCRIPT)
        scenes = spec["scenes"]
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 13, f"Truncated supply-chain title: {sc['title']!r}")
        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 6, f"Expected >=6 compound tags, got {tags!r}")
        self.assertIn("قناة_السويس", tags)
        self.assertIn("الميناء_البحري", tags)


if __name__ == "__main__":
    unittest.main()
