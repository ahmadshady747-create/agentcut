"""Round 50 (v5.38.0) tests: narrowed " دقيقة" in clock + expanded microscope for chemistry
(Round 49 Culinary Chemistry S1 -> microscope, explicit temporal phrases stay clock),
automatic colon-aware layers template activation on Round 50 Roman Road S2,
and Round 50 Roman Road architectural cross-section sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


CULINARY_CHEMISTRY_SCRIPT = (
    "خلف رائحة الخبز الطازج في المخبز تختبئ تفاعلات كيميائية دقيقة تصنع القشرة المقرمشة واللبّ الطري.\n"
    "تعمل الخميرة الفورية بسرعة لإنتاج الغاز خلال ساعة، بينما تعتمد الخميرة الطبيعية على بكتيريا نافعة تخمّر العجين ببطء.\n"
    "هذا التخمير البطيء يفكّك السكريات المعقّدة ويولّد أحماضاً عضوية تمنح الرغيف نكهة عميقة وهضماً أسهل.\n"
    "وفي النهاية تتحوّل الحرارة داخل الفرن إلى تفاعل ذهبي يجمع بين الطعم الغني والبقاء طازجاً لأيام أطول."
)

ROMAN_ROAD_SCRIPT = (
    "ما زالت طرق حجرية شُيّدت قبل ألفي عام تحتمل الأقدام والعربات بينما تتشقق شوارع حديثة بعد سنوات قليلة.\n"
    "يرتكز الطريق الروماني على ثلاث طبقات: أساس من الحجارة الكبيرة للتصريف، وحصى مضغوط للتوازن، وبلاط مسطّح محكم في الأعلى.\n"
    "كما يميل سطح الطريق قليلاً نحو الحافتين لتصريف مياه الأمطار فوراً ومنع تجمّع الرطوبة تحت الحجارة.\n"
    "بهذه الهندسة الطبقية البسيطة تحوّل الممر الترابي إلى شبكة طرق متينة ربطت المدن والموانئ لقرون طويلة."
)


class TestV5380ClockDaqiqaLayersRomanRoad(unittest.TestCase):
    def test_culinary_chemistry_s1_picks_microscope_while_explicit_time_keeps_clock(self):
        spec = director_browser.script_to_spec(CULINARY_CHEMISTRY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "microscope")
        self.assertNotEqual(scenes[0]["icon"], "clock")

        # Explicit temporal phrases still select clock
        self.assertEqual(director_browser._pick_icon("يتكرر النبض كل دقيقة بانتظام تام.", 0, set()), "clock")
        self.assertEqual(director_browser._pick_icon("انتظر خلال دقيقة واحدة قبل التحريك.", 0, set()), "clock")

    def test_roman_road_s2_activates_layers_with_three_physical_layers(self):
        spec = director_browser.script_to_spec(ROMAN_ROAD_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "layers")
        self.assertEqual(s2["layout"], "layers")

        layers = s2.get("layers") or []
        self.assertEqual(len(layers), 3)
        self.assertEqual([ly["label"] for ly in layers], ["طبقة 1", "طبقة 2", "طبقة 3"])
        self.assertEqual(layers[0]["text"], "أساس من الحجارة الكبيرة للتصريف")
        self.assertEqual(layers[1]["text"], "حصى مضغوط للتوازن")
        self.assertEqual(layers[2]["text"], "بلاط مسطّح محكم في الأعلى")
        self.assertNotIn("يرتكز الطريق الروماني", layers[0]["text"])

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="layers-stack">', html)
        self.assertIn("أساس من الحجارة الكبيرة للتصريف", html)
        self.assertIn("حصى مضغوط للتوازن", html)
        self.assertIn("بلاط مسطّح محكم في الأعلى", html)

    def test_roman_road_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(ROMAN_ROAD_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 14, f"Truncated title: {sc['title']!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4, f"Expected 4 distinct icons, got {icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("الطريق_الروماني", tags)
        self.assertIn("الحجارة_الكبيرة", tags)
        self.assertIn("الهندسة_الطبقية", tags)


if __name__ == "__main__":
    unittest.main()
