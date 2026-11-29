"""Round 48 (v5.36.0) tests: refined BUILTIN_GEOJSON coastlines (TUR, EGY, ITA, CHN),
live chart_donut template verification on a 3-percentage budget allocation scene
(clean slice labels, center_value, non-truncated center_label, valid SVG donut),
and Round 48 Personal Budget Allocation sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels, geo_maps


SUPPLY_CHAIN_SCRIPT = (
    "تبدأ رحلة الحاوية المعدنية من مصنع صغير لتجميع الأجهزة الذكية قبل إغلاقها وشحنها نحو الميناء البحري.\n"
    "تبحر السفينة العملاقة من الصين عبر المحيط الهندي ثم تعبر قناة السويس في مصر في طريقها نحو إيطاليا.\n"
    "في كل محطة تُفحص الأوراق الجمركية وتُفرغ مئات الحاويات برافعات ضخمة تعمل ليل نهار دون توقف.\n"
    "وهكذا يصل هاتف واحد إلى يدك بعد أن قطع آلاف الكيلومترات بجهد شبكة عالمية مترابطة."
)

BUDGET_ALLOCATION_SCRIPT = (
    "إدارة الراتب الشهري لا تحتاج جداول محاسبية معقدة، بل معادلة واضحة تمنحك أماناً مالياً مستقراً.\n"
    "تتوزع الميزانية المتوازنة بين 50% للضروريات الأساسية، و30% للرغبات والترفيه، و20% للادخار وبناء الاحتياطي.\n"
    "الالتزام بنسبة الادخار فور استلام الدخل يحميك من الأزمات المفاجئة ويمنع تسرّب المال في مصاريف عابرة.\n"
    "ومع تراكم الأشهر تتحوّل هذه النسبة البسيطة إلى شبكة أمان حقيقية تمنحك حرية اختيار أكبر في المستقبل."
)


class TestV5360RefinedGeojsonDonutBudget(unittest.TestCase):
    def test_refined_geojson_polygons_and_supply_chain_route(self):
        def _vertex_count(code: str) -> int:
            entry = geo_maps.BUILTIN_GEOJSON[code]
            return sum(len(ring) for ring in entry["polygons"])

        self.assertGreaterEqual(_vertex_count("TUR"), 25)
        self.assertGreaterEqual(_vertex_count("EGY"), 30)
        self.assertGreaterEqual(_vertex_count("CHN"), 30)
        self.assertGreaterEqual(_vertex_count("ITA"), 40)

        # Regression: multi-country supply-chain map still renders all 3 polygons + route arcs & arrow
        spec = director_browser.script_to_spec(SUPPLY_CHAIN_SCRIPT)
        s2 = spec["scenes"][1]
        self.assertEqual(s2["type"], "map_spotlight")
        self.assertEqual(s2["countries"], ["CHN", "EGY", "ITA"])
        svg = geo_maps.build_geojson_map_svg(s2)
        for code in ("CHN", "EGY", "ITA"):
            self.assertIn(f'data-code="{code}"', svg)
        self.assertIn("map-route-arc", svg)
        self.assertIn("map-route-stop", svg)
        self.assertIn("edRouteArrow", svg)

    def test_budget_allocation_triggers_chart_donut_with_clean_labels_and_svg(self):
        spec = director_browser.script_to_spec(BUDGET_ALLOCATION_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "chart_donut")
        self.assertEqual(s2["title"], "تتوزع الميزانية المتوازنة بين 50% للضروريات الأساسية")

        chart = s2["chart"]
        segments = chart["segments"]
        self.assertEqual([seg["value"] for seg in segments], [50.0, 30.0, 20.0])
        self.assertEqual(
            [seg["label"] for seg in segments],
            ["للضروريات الأساسية", "للرغبات والترفيه", "للادخار وبناء الاحتياطي"],
        )
        self.assertEqual(chart["center_value"], "50%")
        self.assertEqual(chart["center_label"], "للضروريات الأساسية")

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn("donut-layout", html)
        self.assertIn("donut-center-val", html)
        self.assertIn("للضروريات الأساسية", html)
        self.assertIn("للرغبات والترفيه", html)
        self.assertIn("للادخار وبناء الاحتياطي", html)

    def test_budget_allocation_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(BUDGET_ALLOCATION_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 13)

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(icons, ["shield", "coin", "percent", "network"])
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("الراتب_الشهري", tags)
        self.assertIn("الضروريات_الأساسية", tags)
        self.assertIn("الأزمات_المفاجئة", tags)


if __name__ == "__main__":
    unittest.main()
