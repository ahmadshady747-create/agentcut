"""Round 37 (v5.25.0) tests: tightened muscle vs. wave icon keywords,
balanced single-stat card styling (.art-card-stat-only) in flat_reels.py,
and Mars Climate Orbiter 1999 engineering post-mortem sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


WHATIF_MOON_SCRIPT = (
    "ماذا لو اختفى القمر فجأة هذه الليلة من سماء الأرض؟\n"
    "ستنخفض حركة المد والجزر في المحيطات بنسبة 70% تقريباً، فتتغيّر التيارات البحرية الساحلية بشكل حاد.\n"
    "ومع مرور الزمن سيميل محور الأرض بلا توازن، فتتحوّل الفصول الأربعة إلى طقس قاسٍ ومتقلب.\n"
    "القمر ليس مجرد منظر ليلي هادئ، بل هو المرساة الصامتة التي تحفظ استقرار مناخ كوكبنا."
)

POSTMORTEM_SCRIPT = (
    "في عام 1999 تحطّم مسبار المريخ قبل دخوله المدار، وخسرت المهمة الفضائية 125 مليون دولار في لحظة واحدة.\n"
    "السبب لم يكن عطلاً في المحرك، بل تعارض وحدات القياس بين فريق يستخدم النظام المتري وآخر يستخدم النظام الإمبراطوري.\n"
    "أدّى هذا الخطأ البسيط في تحويل الأرقام إلى انحراف مسار المركبة واحتراقها داخل الغلاف الجوي للكوكب.\n"
    "الدرس الهندسي الحاسم: توحيد المعايير التقنية ومراجعة الواجهات البرمجية أهم من أي حساب منفرد."
)


class TestV5250WaveMuscleStatCardPostMortem(unittest.TestCase):
    def test_tidal_motion_picks_wave_instead_of_muscle(self):
        spec = director_browser.script_to_spec(WHATIF_MOON_SCRIPT)
        self.assertEqual(spec["scenes"][0]["icon"], "moon")
        self.assertEqual(spec["scenes"][1]["icon"], "wave")
        self.assertNotEqual(spec["scenes"][1]["icon"], "muscle")
        # Explicit muscular text still picks muscle
        self.assertEqual(director_browser._pick_icon("تمارين تقوية العضلات تزيد التحمل البدني.", 0, set()), "muscle")

    def test_single_stat_card_uses_art_card_stat_only_class_and_css(self):
        spec = director_browser.script_to_spec(WHATIF_MOON_SCRIPT)
        timings = [
            {
                "id": sc["id"],
                "start": i * 3.0,
                "end": (i + 1) * 3.0,
                "audio_start": i * 3.0,
                "duration": 3.0,
                "words": [{"word": w, "start": i * 3.0 + j * 0.2, "end": i * 3.0 + (j + 1) * 0.2}
                          for j, w in enumerate(sc["text"].split())],
            }
            for i, sc in enumerate(spec["scenes"])
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn(".art-card.art-card-stat-only", html)
        self.assertIn('class="art-card art-card-stat-only anim"', html)
        # Ensure statistic scenes WITH bars or label keep full-width .art-card
        bars_spec = {
            "id": "bars-test",
            "title": "تغيّر النسبة",
            "language": "ar",
            "scenes": [
                {
                    "id": "s1",
                    "type": "statistic",
                    "title": "تغيّر النسبة من 20% إلى 80%",
                    "text": "تغيّر النسبة من 20% إلى 80%.",
                    "stat": {"value": "80%", "label": "النتيجة النهائية"},
                    "bars": [
                        {"label": "البداية", "value": 20, "display": "20%", "color": "blue"},
                        {"label": "النهاية", "value": 80, "display": "80%", "color": "accent"},
                    ],
                }
            ],
        }
        bars_html = flat_reels.build_video_html(bars_spec, timings[:1], embed_font=False)
        self.assertNotIn('class="art-card art-card-stat-only anim"', bars_html)

    def test_postmortem_sample_scenes_full_titles_distinct_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(POSTMORTEM_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for idx, sc in enumerate(scenes):
            min_w = 6 if idx == 1 else 12
            self.assertGreaterEqual(len(sc["title"].split()), min_w, f"Truncated postmortem title: {sc['title']!r}")
            if idx != 1:
                self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 4, f"Expected >=4 compound tags, got {tags!r}")
        self.assertNotIn("حدات_القياس", tags)
        self.assertIn("النظام_المتري", tags)
        self.assertIn("الخطأ_البسيط", tags)


if __name__ == "__main__":
    unittest.main()
