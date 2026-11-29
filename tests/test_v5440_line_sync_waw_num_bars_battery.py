"""Round 56 (v5.44.0) tests: narration-synced chart_line progressive draw,
Arabic conjunction و+digit caption spacing (و40 -> و 40), exact الفعائل broken-plural guard
(الطائر_السريع allowed, الحرائق_المستمر blocked), automatic colon-aware chart_bars template,
and Round 56 Battery Performance grouped-bars sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, captions, director_browser, flat_reels


SOLAR_CURVE_SCRIPT = (
    "قبل خمسة عشر عاماً كانت الطاقة الشمسية خياراً باهظاً لا يقدر عليه سوى المختبرات والمشاريع الحكومية الكبرى.\n"
    "هبط منحنى تكلفة الألواح الشمسية بشكل متسارع: 100 دولار في 2010، و40 دولاراً في 2015، و18 دولاراً في 2020، و10 دولارات في 2025.\n"
    "هذا الانهيار السعري لم يأتِ من صدفة، بل من تراكم الإنتاج الضخم وتحسّن كفاءة الخلايا السيليكونية عاماً بعد عام.\n"
    "وهكذا تحوّلت أشعة الشمس اليوم إلى أرخص مصدر للكهرباء في تاريخ الطاقة الحديث."
)

BATTERY_BARS_SCRIPT = (
    "ينخفض عمر البطاريات بشكل ملحوظ في الأجواء الباردة لأن التفاعلات الكيميائية داخلها تتباطأ مع هبوط الحرارة.\n"
    "تكشف اختبارات الأداء بالأعمدة الفارق بين الصيف والشتاء: الهاتف 100% مقابل 75%، والسيارة 95% مقابل 68%، والدرون 90% مقابل 60%.\n"
    "والسبب أن الأيونات تتحرك بصعوبة أكبر داخل المحلول البارد فتزداد المقاومة الداخلية وتفقد الخلية جزءاً من طاقتها.\n"
    "لذلك يكفي حفظ جهازك في مكان دافئ قبل التشغيل لاستعادة معظم كفاءته دون الحاجة لشاحن إضافي."
)


class TestV5440LineSyncWawNumBarsBattery(unittest.TestCase):
    def test_chart_line_sync_waw_digit_caption_and_exact_faail_guard(self):
        # 1. chart_line progressive sync tied to _lineLead in HTML
        sspec = director_browser.script_to_spec(SOLAR_CURVE_SCRIPT)
        stimings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(sspec["scenes"])]
        shtml = flat_reels.build_video_html(sspec, stimings, embed_font=False)
        self.assertIn("_lineLead", shtml)
        self.assertIn("_lineProg", shtml)

        # 2. و40 rendered as و 40 in captions to prevent visual 40g glyph collision
        cap_html = captions.render_caption_html(
            {"words": [{"word": "2010،", "start": 0.0, "end": 0.4}, {"word": "و40", "start": 0.4, "end": 0.8}, {"word": "دولاراً", "start": 0.8, "end": 1.2}]}
        )
        self.assertIn(">و 40<", cap_html)
        self.assertNotIn(">و40<", cap_html)

        # 3. Exact الفعائل guard allows الطائر_السريع while blocking الحرائق_المستمر
        self.assertTrue(autopilot._is_arabic_adj_agreement("الطائر", "السريع"))
        self.assertFalse(autopilot._is_arabic_adj_agreement("الحرائق", "المستمر"))

    def test_battery_s2_activates_chart_bars_with_two_series_and_three_groups(self):
        spec = director_browser.script_to_spec(BATTERY_BARS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "chart_bars")
        self.assertEqual(s2["title"], "تكشف اختبارات الأداء بالأعمدة الفارق بين الصيف والشتاء")

        chart = s2["chart"]
        self.assertEqual(chart["series"], ["الصيف", "الشتاء"])
        self.assertEqual(chart["unit"], "%")
        self.assertEqual(
            chart["groups"],
            [
                {"label": "الهاتف", "values": [100.0, 75.0]},
                {"label": "السيارة", "values": [95.0, 68.0]},
                {"label": "الدرون", "values": [90.0, 60.0]},
            ],
        )

        timings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(scenes)]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn("gbar-rect", html)
        for lbl in ("الصيف", "الشتاء", "الهاتف", "السيارة", "الدرون"):
            self.assertIn(lbl, html)

    def test_battery_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(BATTERY_BARS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 13)

        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(len(set(visible_icons)), 3, f"Expected 3 distinct visible icons, got {visible_icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 3, f"Expected >=3 compound tags, got {tags!r}")
        self.assertIn("التفاعلات_الكيميائية", tags)
        self.assertIn("هبوط_الحرارة", tags)
        self.assertIn("المقاومة_الداخلية", tags)


if __name__ == "__main__":
    unittest.main()
