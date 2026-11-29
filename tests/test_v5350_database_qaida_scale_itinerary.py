"""Round 47 (v5.35.0) tests: narrowed "قاعدة" in database + expanded scale for judgment/decision
(Round 46 Sunk Cost S4 -> scale), expanded city/sunset icons, single-country map_spotlight (TUR)
without route arcs, and Round 47 Istanbul one-day travel itinerary sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, geo_maps


SUNK_COST_SCRIPT = (
    "لماذا نواصل مشاهدة فيلم ممل حتى نهايته فقط لأننا دفعنا ثمن التذكرة قبل ساعة؟\n"
    "يسمّي علماء الاقتصاد السلوكي هذا الفخ «مغالطة التكلفة الغارقة»، حين نتمسك بقرار خاسر بدافع ما أنفقناه سابقاً.\n"
    "المشكلة أن الوقت والمال اللذين ذهبَا لن يعودا أبداً سواء أكملت الطريق الخاطئ أم توقفت عنه الآن.\n"
    "القاعدة العقلانية بسيطة: احكم على أي مشروع أو خيار بقيمته المستقبلية وحدها، لا بثمنه المدفوع في الماضي."
)

ISTANBUL_ITINERARY_SCRIPT = (
    "ابدأ صباحك المبكر في ساحة السلطان أحمد مع فنجان قهوة تركية هادئة قبل ازدحام الزوار.\n"
    "وعند الظهيرة انطلق في رحلة بحرية قصيرة عبر مضيق البوسفور بين شطري إسطنبول الأوروبي والآسيوي في تركيا.\n"
    "وفي العصر تجوّل داخل السوق المسقوف العريق لتكتشف التوابل والسجاد اليدوي والأزقة التاريخية النابضة بالحياة.\n"
    "واختم مساءك على تلّة عالية تراقب فيها غروب الشمس فوق المآذن والبحر الهادئ."
)


class TestV5350DatabaseQaidaScaleItinerary(unittest.TestCase):
    def test_sunk_cost_s4_picks_scale_while_explicit_database_still_picks_database(self):
        spec = director_browser.script_to_spec(SUNK_COST_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[3]["icon"], "scale")
        self.assertNotEqual(scenes[3]["icon"], "database")

        # Explicit database phrasing still picks database
        self.assertEqual(director_browser._pick_icon("تعتمد المنصة على قاعدة بيانات سريعة.", 0, set()), "database")

    def test_istanbul_itinerary_single_country_map_spotlight_has_no_route_arcs(self):
        spec = director_browser.script_to_spec(ISTANBUL_ITINERARY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "map_spotlight")
        self.assertEqual(s2["countries"], ["TUR"])
        self.assertEqual(s2["focus_country"], "TUR")
        self.assertEqual(s2["body"], "تركيا")

        svg = geo_maps.build_geojson_map_svg(s2)
        self.assertIn('data-code="TUR"', svg)
        self.assertNotIn("map-route-arc", svg)
        self.assertNotIn("map-route-stop", svg)

    def test_istanbul_itinerary_full_titles_topical_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(ISTANBUL_ITINERARY_SCRIPT)
        scenes = spec["scenes"]
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 13, f"Truncated itinerary title: {sc['title']!r}")
        self.assertEqual(scenes[0]["icon"], "coffee")
        self.assertEqual(scenes[2]["icon"], "map_pin")
        self.assertEqual(scenes[3]["icon"], "sun")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("مضيق_البوسفور", tags)
        self.assertIn("السوق_المسقوف", tags)


if __name__ == "__main__":
    unittest.main()
