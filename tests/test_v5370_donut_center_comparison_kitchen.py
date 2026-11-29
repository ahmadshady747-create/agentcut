"""Round 49 (v5.37.0) tests: clean chart_donut center hole (no duplicate center_label collision),
live comparison template verification with word-safe non-repeating panels and contrast separator,
and Round 49 Culinary Chemistry comparison sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, charts, director_browser, flat_reels


BUDGET_ALLOCATION_SCRIPT = (
    "إدارة الراتب الشهري لا تحتاج جداول محاسبية معقدة، بل معادلة واضحة تمنحك أماناً مالياً مستقراً.\n"
    "تتوزع الميزانية المتوازنة بين 50% للضروريات الأساسية، و30% للرغبات والترفيه، و20% للادخار وبناء الاحتياطي.\n"
    "الالتزام بنسبة الادخار فور استلام الدخل يحميك من الأزمات المفاجئة ويمنع تسرّب المال في مصاريف عابرة.\n"
    "ومع تراكم الأشهر تتحوّل هذه النسبة البسيطة إلى شبكة أمان حقيقية تمنحك حرية اختيار أكبر في المستقبل."
)

CULINARY_CHEMISTRY_SCRIPT = (
    "خلف رائحة الخبز الطازج في المخبز تختبئ تفاعلات كيميائية دقيقة تصنع القشرة المقرمشة واللبّ الطري.\n"
    "تعمل الخميرة الفورية بسرعة لإنتاج الغاز خلال ساعة، بينما تعتمد الخميرة الطبيعية على بكتيريا نافعة تخمّر العجين ببطء.\n"
    "هذا التخمير البطيء يفكّك السكريات المعقّدة ويولّد أحماضاً عضوية تمنح الرغيف نكهة عميقة وهضماً أسهل.\n"
    "وفي النهاية تتحوّل الحرارة داخل الفرن إلى تفاعل ذهبي يجمع بين الطعم الغني والبقاء طازجاً لأيام أطول."
)


class TestV5370DonutCenterComparisonKitchen(unittest.TestCase):
    def test_chart_donut_hole_keeps_only_center_value_and_omits_duplicate_label(self):
        spec = director_browser.script_to_spec(BUDGET_ALLOCATION_SCRIPT)
        scenes = spec["scenes"]
        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn("donut-center-val", html)
        self.assertNotIn('<div class="donut-center-lbl">', html)
        # Legend pills still carry all three full labels and percentages
        for lbl in ("للضروريات الأساسية", "للرغبات والترفيه", "للادخار وبناء الاحتياطي"):
            self.assertIn(lbl, html)

        # Distinct custom center_label still renders, but outside .donut-ring-wrap (never inside hole)
        custom_svg = charts.build_donut_chart_svg({
            "segments": [
                {"label": "العضلات", "value": 75, "color": "accent"},
                {"label": "الأعضاء", "value": 25, "color": "blue"},
            ],
            "center_value": "75%",
            "center_label": "إنتاج الحرارة",
        })
        self.assertIn('<div class="donut-center-lbl">إنتاج الحرارة</div>', custom_svg)
        center_block = custom_svg.split('<div class="donut-center">', 1)[1].split("</div></div>", 1)[0]
        self.assertNotIn("donut-center-lbl", center_block)

    def test_culinary_chemistry_s2_activates_comparison_with_word_safe_panels(self):
        spec = director_browser.script_to_spec(CULINARY_CHEMISTRY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "comparison")
        self.assertEqual(s2.get("separator"), "≠")

        panels = s2.get("panels") or []
        self.assertEqual(len(panels), 2)
        self.assertEqual(panels[0]["title"], "تعمل الخميرة الفورية")
        self.assertEqual(panels[0]["body"], "بسرعة لإنتاج الغاز خلال ساعة")
        self.assertEqual(panels[1]["title"], "تعتمد الخميرة الطبيعية")
        self.assertEqual(panels[1]["body"], "على بكتيريا نافعة تخمّر العجين ببطء")
        self.assertNotEqual(panels[0]["icon"], panels[1]["icon"])

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="panels">', html)
        self.assertIn("بسرعة لإنتاج الغاز خلال ساعة", html)
        self.assertIn("على بكتيريا نافعة تخمّر العجين ببطء", html)
        self.assertIn('<div class="eq anim" data-delay="0.4">≠</div>', html)

    def test_culinary_chemistry_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(CULINARY_CHEMISTRY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 13, f"Truncated title: {sc['title']!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4, f"Expected 4 distinct icons, got {icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("رائحة_الخبز", tags)
        self.assertIn("الخميرة_الفورية", tags)
        self.assertIn("الخميرة_الطبيعية", tags)


if __name__ == "__main__":
    unittest.main()
