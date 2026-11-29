"""Round 55 (v5.43.0) tests: dynamic per-scene data-lead-ratio computed from colon position
in narration (Matrix ~0.304, Water ~0.286, 0.000 without colon), expanded target/chart icons
& فعائل broken-plural tag guard (Matrix S3 -> target, S4 -> chart, "إطفاء_الحرائق" instead of
"الحرائق_المستمر"), automatic chart_line trend-curve template, and Round 55 Solar Cost Curve sample.
"""
from __future__ import annotations

import re
import unittest

from agentcut import autopilot, director_browser, flat_reels


EISENHOWER_MATRIX_SCRIPT = (
    "حين تتراكم المهام اليومية فوق مكتبك لا تكفي قائمة طويلة لتحديد ما يستحق وقتك أولاً.\n"
    "تصنّف مصفوفة الأولويات أعمالك في أربع خانات: عاجل ومهم نفّذه فوراً، مهم وغير عاجل خطّط له، عاجل وغير مهم فوّضه، وغير مهم اتركه.\n"
    "بهذه القسمة الرباعية ينتقل تركيزك من إطفاء الحرائق المستمر إلى بناء المشاريع العميقة التي تصنع فارقاً حقيقياً.\n"
    "وفي نهاية الأسبوع ستكتشف أن إنجازك تضاعف ليس لأنك عملت ساعات أطول، بل لأنك اخترت المعركة الصحيحة."
)

WATER_PURIFICATION_SCRIPT = (
    "قبل أن تصل قطرة الماء الصافية إلى صنبور بيتك تمرّ برحلة تنقية دقيقة داخل محطات المعالجة الحديثة.\n"
    "تتصفّى المياه الخام عبر أربع مراحل: حجز الشوائب الكبيرة بالشبكات، ثم ترسيب الرمال الثقيلة، ثم الترشيح بالرمل والفحم، ثم التعقيم النهائي.\n"
    "وتتكفّل طبقة الفحم النشط بامتصاص الروائح والمواد العضوية الدقيقة التي تعبر المرشحات التقليدية بسهولة.\n"
    "وبفضل هذا القمع التدريجي تخرج المياه مطابقةً لمعايير السلامة وجاهزةً للشرب اليومي بثقة."
)

SOLAR_CURVE_SCRIPT = (
    "قبل خمسة عشر عاماً كانت الطاقة الشمسية خياراً باهظاً لا يقدر عليه سوى المختبرات والمشاريع الحكومية الكبرى.\n"
    "هبط منحنى تكلفة الألواح الشمسية بشكل متسارع: 100 دولار في 2010، و40 دولاراً في 2015، و18 دولاراً في 2020، و10 دولارات في 2025.\n"
    "هذا الانهيار السعري لم يأتِ من صدفة، بل من تراكم الإنتاج الضخم وتحسّن كفاءة الخلايا السيليكونية عاماً بعد عام.\n"
    "وهكذا تحوّلت أشعة الشمس اليوم إلى أرخص مصدر للكهرباء في تاريخ الطاقة الحديث."
)


class TestV5430DynamicLeadFaailLineSolar(unittest.TestCase):
    def test_dynamic_lead_ratio_on_matrix_and_water_plus_matrix_icons_and_tags(self):
        espec = director_browser.script_to_spec(EISENHOWER_MATRIX_SCRIPT)
        escenes = espec["scenes"]
        self.assertEqual(escenes[0]["icon"], "clock")
        self.assertEqual(escenes[2]["icon"], "target")
        self.assertEqual(escenes[3]["icon"], "chart")

        etags = autopilot._extract_clean_arabic_tags(espec, max_tags=12)
        self.assertNotIn("الحرائق_المستمر", etags)
        self.assertIn("إطفاء_الحرائق", etags)

        etimings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(escenes)]
        ehtml = flat_reels.build_video_html(espec, etimings, embed_font=False)
        eratios = [float(x) for x in re.findall(r'data-lead-ratio="([0-9.]+)"', ehtml)]
        self.assertEqual(eratios[0], 0.0)
        self.assertGreaterEqual(eratios[1], 0.29)
        self.assertLessEqual(eratios[1], 0.33)
        self.assertEqual(eratios[2], 0.0)

        wspec = director_browser.script_to_spec(WATER_PURIFICATION_SCRIPT)
        wtimings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(wspec["scenes"])]
        whtml = flat_reels.build_video_html(wspec, wtimings, embed_font=False)
        wratios = [float(x) for x in re.findall(r'data-lead-ratio="([0-9.]+)"', whtml)]
        self.assertGreaterEqual(wratios[1], 0.22)
        self.assertLessEqual(wratios[1], 0.30)
        self.assertNotEqual(eratios[1], wratios[1])

    def test_solar_curve_s2_activates_chart_line_with_four_year_value_points(self):
        spec = director_browser.script_to_spec(SOLAR_CURVE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "chart_line")
        self.assertEqual(s2["title"], "هبط منحنى تكلفة الألواح الشمسية بشكل متسارع")

        chart = s2["chart"]
        self.assertEqual(chart["unit"], "$")
        self.assertEqual(
            chart["points"],
            [
                {"label": "2010", "value": 100.0},
                {"label": "2015", "value": 40.0},
                {"label": "2020", "value": 18.0},
                {"label": "2025", "value": 10.0},
            ],
        )

        timings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(scenes)]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn("stroke-dashoffset", html)
        for yr in ("2010", "2015", "2020", "2025"):
            self.assertIn(yr, html)

    def test_solar_curve_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(SOLAR_CURVE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 14)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 11)

        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(visible_icons, ["sun", "cell", "battery"])
        self.assertEqual(len(set(visible_icons)), 3)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 6, f"Expected >=6 compound tags, got {tags!r}")
        self.assertIn("الطاقة_الشمسية", tags)
        self.assertIn("الألواح_الشمسية", tags)
        self.assertIn("الخلايا_السيليكونية", tags)


if __name__ == "__main__":
    unittest.main()
