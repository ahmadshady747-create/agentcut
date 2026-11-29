"""Round 51 (v5.39.0) tests: narrowed "حديث" in chat_bubble & "سطح" in thermometer,
expanded map_pin/rain/droplet (Roman Road S1 -> map_pin, S3 -> droplet/rain),
automatic colon-aware cycle template with symmetric 3-node triangle layout,
and Round 51 Rock Cycle geological loop sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


ROMAN_ROAD_SCRIPT = (
    "ما زالت طرق حجرية شُيّدت قبل ألفي عام تحتمل الأقدام والعربات بينما تتشقق شوارع حديثة بعد سنوات قليلة.\n"
    "يرتكز الطريق الروماني على ثلاث طبقات: أساس من الحجارة الكبيرة للتصريف، وحصى مضغوط للتوازن، وبلاط مسطّح محكم في الأعلى.\n"
    "كما يميل سطح الطريق قليلاً نحو الحافتين لتصريف مياه الأمطار فوراً ومنع تجمّع الرطوبة تحت الحجارة.\n"
    "بهذه الهندسة الطبقية البسيطة تحوّل الممر الترابي إلى شبكة طرق متينة ربطت المدن والموانئ لقرون طويلة."
)

ROCK_CYCLE_SCRIPT = (
    "تبدو الصخور الصلبة تحت أقدامنا ثابتة إلى الأبد، لكنها في الواقع تعيش رحلة تحوّل مستمرة عبر ملايين السنين.\n"
    "تدور القشرة الأرضية في دورة متجددة: تبرُد الحمم إلى صخور نارية، ثم تتفتت بالتعرية إلى صخور رسوبية، ثم تنضغط بالحرارة إلى صخور متحوّلة.\n"
    "وتحت أعماق القارات تنصهر الصخور المتحوّلة من جديد لتعود صهارةً ساخنة تغذّي البراكين وتبدأ الرحلة مرة أخرى.\n"
    "وهكذا تعيد الأرض تدوير مادتها الصلبة بلا توقف في نظام جيولوجي مغلق لا يضيع منه شيء."
)


class TestV5390IconsRainCycleRockLoop(unittest.TestCase):
    def test_roman_road_s1_map_pin_and_s3_droplet_or_rain(self):
        spec = director_browser.script_to_spec(ROMAN_ROAD_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "map_pin")
        self.assertNotEqual(scenes[0]["icon"], "chat_bubble")
        self.assertIn(scenes[2]["icon"], ("droplet", "rain"))
        self.assertNotEqual(scenes[2]["icon"], "thermometer")

        # Explicit chat & thermal phrases still pick chat_bubble and thermometer
        self.assertEqual(director_browser._pick_icon("دارت محادثة عميقة حول مستقبل التعليم.", 0, set()), "chat_bubble")
        self.assertEqual(director_browser._pick_icon("ترتفع درجة الحرارة فوق أسطح المباني صيفاً.", 0, set()), "thermometer")

    def test_rock_cycle_s2_activates_cycle_with_three_stages_and_triangle_layout(self):
        spec = director_browser.script_to_spec(ROCK_CYCLE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "cycle")
        self.assertEqual(s2["layout"], "cycle")
        self.assertEqual(s2["body"], "دورة متجددة")
        self.assertEqual(
            s2["nodes"],
            [
                "تبرُد الحمم إلى صخور نارية",
                "تتفتت بالتعرية إلى صخور رسوبية",
                "تنضغط بالحرارة إلى صخور متحوّلة",
            ],
        )

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="cycle-wrap">', html)
        self.assertIn("bottom:12px;right:8px", html)
        self.assertIn("bottom:12px;left:8px", html)
        for stage in s2["nodes"]:
            self.assertIn(stage, html)

    def test_rock_cycle_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(ROCK_CYCLE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 14)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 14)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 14)

        visible_icons = [sc["icon"] for sc in scenes if sc["type"] != "cycle"]
        self.assertEqual(len(set(visible_icons)), 3, f"Expected 3 distinct visible icons, got {visible_icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 3, f"Expected >=3 compound tags, got {tags!r}")
        self.assertIn("القشرة_الأرضية", tags)
        self.assertIn("أعماق_القارات", tags)


if __name__ == "__main__":
    unittest.main()
