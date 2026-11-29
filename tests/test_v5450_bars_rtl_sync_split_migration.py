"""Round 57 (v5.45.0) tests: RTL ordering and narration-synced group reveal for chart_bars
(Battery Performance: الهاتف on far right, الدرون on far left, الصيف right of الشتاء),
automatic colon-aware split template with lead-in sync, and Round 57 Bird Migration Compass sample.
"""
from __future__ import annotations

import re
import unittest

from agentcut import autopilot, director_browser, flat_reels


BATTERY_BARS_SCRIPT = (
    "ينخفض عمر البطاريات بشكل ملحوظ في الأجواء الباردة لأن التفاعلات الكيميائية داخلها تتباطأ مع هبوط الحرارة.\n"
    "تكشف اختبارات الأداء بالأعمدة الفارق بين الصيف والشتاء: الهاتف 100% مقابل 75%، والسيارة 95% مقابل 68%، والدرون 90% مقابل 60%.\n"
    "والسبب أن الأيونات تتحرك بصعوبة أكبر داخل المحلول البارد فتزداد المقاومة الداخلية وتفقد الخلية جزءاً من طاقتها.\n"
    "لذلك يكفي حفظ جهازك في مكان دافئ قبل التشغيل لاستعادة معظم كفاءته دون الحاجة لشاحن إضافي."
)

BIRD_COMPASS_SCRIPT = (
    "تقطع الطيور المهاجرة آلاف الكيلومترات فوق البحار المفتوحة ليلاً دون خرائط أو أقمار صناعية ومع ذلك لا تضلّ طريقها.\n"
    "ترتكز هذه البوصلة الحيوية على ثلاث ركائز: بروتينات حساسة للضوء في شبكية العين، واستشعار ميل المجال المغناطيسي، وذاكرة بصرية للمعالم الساحلية.\n"
    "بفضل هذا التكامل الدقيق ترى الطيور خطوط المجال المغناطيسي كأنها خريطة مضيئة مرسومة فوق الأفق مباشرة.\n"
    "وهكذا تكشف الطبيعة أن أدقّ أجهزة الملاحة على الكوكب ليست في قمرة الطائرة، بل داخل عين طائر صغير."
)


class TestV5450BarsRtlSyncSplitMigration(unittest.TestCase):
    def test_chart_bars_rtl_ordering_and_narration_synced_group_reveal(self):
        spec = director_browser.script_to_spec(BATTERY_BARS_SCRIPT)
        timings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(spec["scenes"])]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)

        m_phone = re.search(r'<text x="([0-9.]+)"[^>]*>الهاتف</text>', html)
        m_car = re.search(r'<text x="([0-9.]+)"[^>]*>السيارة</text>', html)
        m_drone = re.search(r'<text x="([0-9.]+)"[^>]*>الدرون</text>', html)
        self.assertIsNotNone(m_phone)
        self.assertIsNotNone(m_car)
        self.assertIsNotNone(m_drone)
        # RTL order: الهاتف (right) > السيارة (center) > الدرون (left)
        self.assertGreater(float(m_phone.group(1)), float(m_car.group(1)))
        self.assertGreater(float(m_car.group(1)), float(m_drone.group(1)))

        # Within group 0 (الهاتف), series 0 (100% الصيف) is to the right of series 1 (75% الشتاء)
        g0_xs = [float(x) for x in re.findall(r'<rect class="gbar-rect" x="([0-9.]+)"[^>]*data-gidx="0"', html)]
        self.assertEqual(len(g0_xs), 2)
        self.assertGreater(g0_xs[0], g0_xs[1])

        # Narration-synced group growth JS present
        self.assertIn("_barProg", html)
        self.assertIn('data-gidx="0"', html)

    def test_bird_compass_s2_activates_split_with_three_clean_pillars(self):
        spec = director_browser.script_to_spec(BIRD_COMPASS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "split")
        self.assertEqual(s2["title"], "ترتكز هذه البوصلة الحيوية على ثلاث ركائز")
        self.assertEqual(
            s2["bullets"],
            [
                "بروتينات حساسة للضوء في شبكية العين",
                "استشعار ميل المجال المغناطيسي",
                "ذاكرة بصرية للمعالم الساحلية",
            ],
        )

        timings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(scenes)]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="split-grid">', html)
        self.assertIn("'.split-item'", html)
        for b in s2["bullets"]:
            self.assertIn(b, html)

    def test_bird_compass_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(BIRD_COMPASS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 14)

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4, f"Expected 4 distinct icons, got {icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 6, f"Expected >=6 compound tags, got {tags!r}")
        self.assertIn("البوصلة_الحيوية", tags)
        self.assertIn("شبكية_العين", tags)
        self.assertIn("المجال_المغناطيسي", tags)


if __name__ == "__main__":
    unittest.main()
