"""Round 46 (v5.34.0) tests: offset country labels with white halo + SVG directional route arrows
on multi-country map_spotlight, word-boundary guard for "قطار" (Scale Paradox S3 -> rocket),
and Round 46 Sunk Cost Fallacy cognitive bias sample verification.
"""
from __future__ import annotations

import re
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

SUNK_COST_SCRIPT = (
    "لماذا نواصل مشاهدة فيلم ممل حتى نهايته فقط لأننا دفعنا ثمن التذكرة قبل ساعة؟\n"
    "يسمّي علماء الاقتصاد السلوكي هذا الفخ «مغالطة التكلفة الغارقة»، حين نتمسك بقرار خاسر بدافع ما أنفقناه سابقاً.\n"
    "المشكلة أن الوقت والمال اللذين ذهبَا لن يعودا أبداً سواء أكملت الطريق الخاطئ أم توقفت عنه الآن.\n"
    "القاعدة العقلانية بسيطة: احكم على أي مشروع أو خيار بقيمته المستقبلية وحدها، لا بثمنه المدفوع في الماضي."
)


class TestV5340MapLabelOffsetArrowQitarBias(unittest.TestCase):
    def test_multi_country_map_offsets_labels_with_halo_and_adds_route_arrowheads(self):
        spec = director_browser.script_to_spec(SUPPLY_CHAIN_SCRIPT)
        svg = geo_maps.build_geojson_map_svg(spec["scenes"][1])
        self.assertIn('id="edRouteArrow"', svg)
        self.assertEqual(svg.count('marker-end="url(#edRouteArrow)"'), 2)
        self.assertEqual(svg.count("paint-order:stroke"), 3)
        # Labels must be offset from the golden route-stop circles (different y coordinates)
        stop_ys = [float(m.group(1)) for m in re.finditer(r'class="map-route-stop"[^>]*cy="([0-9.]+)"', svg)]
        lbl_ys = [float(m.group(1)) for m in re.finditer(r'class="map-country-label"[^>]*y="([0-9.]+)"', svg)]
        self.assertEqual(len(stop_ys), 3)
        self.assertEqual(len(lbl_ys), 3)
        for sy in stop_ys:
            self.assertTrue(all(abs(sy - ly) >= 12.0 for ly in lbl_ys), f"Label overlaps stop at y={sy}: {lbl_ys}")

    def test_qitar_word_boundary_prevents_aqtar_from_matching_train(self):
        spec = director_browser.script_to_spec(SCALE_PARADOX_SCRIPT)
        self.assertEqual(spec["scenes"][2]["icon"], "rocket")
        self.assertNotEqual(spec["scenes"][2]["icon"], "train")
        # Explicit train text still matches train
        self.assertEqual(director_browser._pick_icon("انطلق القطار السريع من المحطة.", 0, set()), "train")

    def test_sunk_cost_bias_sample_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(SUNK_COST_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 13, f"Truncated bias title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("المال_اللذين", tags)
        self.assertIn("الاقتصاد_السلوكي", tags)
        self.assertIn("التكلفة_الغارقة", tags)
        self.assertIn("القاعدة_العقلانية", tags)


if __name__ == "__main__":
    unittest.main()
