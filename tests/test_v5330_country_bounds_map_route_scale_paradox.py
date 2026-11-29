"""Round 45 (v5.33.0) tests: word-boundary & narrative-order country detection (no IND on المحيط الهندي),
multi-country bounding box + dashed SVG route arcs in map_spotlight (CHN -> EGY -> ITA),
and Round 45 Earth-Moon planetary scale paradox sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, geo_maps


SUPPLY_CHAIN_SCRIPT = (
    "تبدأ رحلة الحاوية المعدنية من مصنع صغير لتجميع الأجهزة الذكية قبل إغلاقها وشحنها نحو الميناء البحري.\n"
    "تبحر السفينة العملاقة من الصين عبر المحيط الهندي ثم تعبر قناة السويس في مصر في طريقها نحو إيطاليا.\n"
    "وخلال أسابيع الإبحار تراقب أنظمة التتبع الرقمية درجة الحرارة وموقع كل حاوية بدقة لحظة بلحظة.\n"
    "وحين تصل السلعة إلى المتجر القريب، تكون قد قطعت آلاف الكيلومترات عبر شبكة تجارية مترابطة."
)

SCALE_PARADOX_SCRIPT = (
    "نرى القمر في السماء قريباً جداً، لكن المسافة الحقيقية بين الأرض والقمر تبلغ 384 ألف كيلومتر كاملة.\n"
    "هذه الفجوة الشاسعة تتسع لوضع كواكب المجموعة الشمسية السبعة الأخرى جنباً إلى جنب دون أن يتلامس أي كوكب منها.\n"
    "مجموع أقطار عطارد والزهرة والمريخ والمشتري وزحل وأورانوس ونبتون يساوي نحو 380 ألف كيلومتر فقط.\n"
    "ويبقى بعد ذلك قرابة 4 آلاف كيلومتر من الفراغ الفضائي الفائض، ما يكشف كم تبدو الرسوم المدرسية مضللة للمقياس الحقيقي."
)


class TestV5330CountryBoundsMapRouteScaleParadox(unittest.TestCase):
    def test_detect_countries_enforces_word_boundaries_and_preserves_text_order(self):
        detected = director_browser._detect_countries(
            "تبحر السفينة العملاقة من الصين عبر المحيط الهندي ثم تعبر قناة السويس في مصر في طريقها نحو إيطاليا."
        )
        codes = [c for c, _ in detected]
        labels = [lbl for _, lbl in detected]
        self.assertEqual(codes, ["CHN", "EGY", "ITA"])
        self.assertNotIn("IND", codes)
        self.assertEqual(labels, ["الصين", "مصر", "إيطاليا"])

    def test_map_spotlight_multi_country_frames_all_and_draws_dashed_route_svg(self):
        spec = director_browser.script_to_spec(SUPPLY_CHAIN_SCRIPT)
        s2 = spec["scenes"][1]
        self.assertEqual(s2["type"], "map_spotlight")
        self.assertEqual(s2["countries"], ["CHN", "EGY", "ITA"])
        self.assertEqual(s2["focus_country"], "CHN")
        self.assertEqual(s2["body"], "الصين · مصر · إيطاليا")

        svg = geo_maps.build_geojson_map_svg(s2)
        self.assertIn("map-route-arc", svg)
        self.assertEqual(svg.count("map-route-stop"), 3)
        for code in ("CHN", "EGY", "ITA"):
            self.assertIn(f'data-code="{code}"', svg)

        # Single-country map spotlight must NOT draw inter-country route arcs
        single_svg = geo_maps.build_geojson_map_svg({"countries": ["EGY"], "focus_country": "EGY"})
        self.assertNotIn("map-route-arc", single_svg)

    def test_scale_paradox_sample_full_titles_numbers_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(SCALE_PARADOX_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertIn("384 ألف كيلومتر", scenes[0]["title"])
        self.assertIn("380 ألف كيلومتر", scenes[2]["title"])
        self.assertIn("4 آلاف كيلومتر", scenes[3]["title"])
        self.assertEqual(scenes[0]["icon"], "moon")
        self.assertEqual(scenes[1]["icon"], "sun")
        self.assertEqual(scenes[3]["icon"], "scale")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("المسافة_الحقيقية", tags)
        self.assertIn("المجموعة_الشمسية", tags)
        self.assertIn("المقياس_الحقيقي", tags)


if __name__ == "__main__":
    unittest.main()
