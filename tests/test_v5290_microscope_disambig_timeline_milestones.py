"""Round 41 (v5.29.0) tests: scientific-only microscope disambiguation ("تجربة علمية"),
Round 40 Open Letter Scene 4 handshake regression, expanded telecom/messaging icons,
and Round 41 chronological multi-year timeline (1876-2007) sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


OPEN_LETTER_SCRIPT = (
    "عزيزي المبرمج في سنتك الأولى، لا تقلق إذا شعرت أحياناً أن الكود أمامك يتكلم لغة غريبة لا تفهمها بعد.\n"
    "كل مهندس خبير مرّ تماماً بساعات الحيرة نفسها أمام شاشة الطرفية، وواجه أخطاء بسيطة أوقفت مشروعه لساعات طويلة.\n"
    "لا تقارن بدايتك الهادئة بنهاية طريق الآخرين، بل اجعل كل رسالة خطأ دليلاً عملياً يعلّمك تفصيلة جديدة في الصنعة.\n"
    "استمر في البناء اليومي الصبور، وستكتشف بعد عام واحد أن الثقة الحقيقية تولد من التجربة والتعاون لا من الحفظ وحده."
)

TIMELINE_SCRIPT = (
    "عام 1876 شهد أول مكالمة هاتفية سلكية قصيرة، حين نُقل الصوت البشري عبر خيط نحاسي لأول مرة في التاريخ.\n"
    "وفي عام 1973 خرج أول هاتف محمول مستقل إلى الشارع بوزن يتجاوز كيلوغراماً كاملاً وبطارية لا تدوم سوى نصف ساعة.\n"
    "ثم حمل عام 1992 أول رسالة نصية قصيرة، ففتح باباً جديداً للتواصل الصامت السريع بين ملايين المستخدمين.\n"
    "ومع عام 2007 دخل الهاتف الذكي بشاشة اللمس ليجمع الكاميرا والإنترنت والمكتبة في جيب واحد."
)


class TestV5290MicroscopeDisambigTimelineMilestones(unittest.TestCase):
    def test_open_letter_s4_picks_handshake_while_scientific_experiment_keeps_microscope(self):
        spec = director_browser.script_to_spec(OPEN_LETTER_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[3]["icon"], "handshake")
        self.assertNotEqual(scenes[3]["icon"], "microscope")

        # Scientific/lab experiment context still picks microscope
        self.assertEqual(director_browser._pick_icon("أجرى الباحث تجربة علمية محكمة داخل المختبر.", 0, set()), "microscope")

    def test_telecom_and_messaging_keywords_map_cleanly(self):
        self.assertEqual(director_browser._pick_icon("أول مكالمة نقلت الصوت البشري.", 0, set()), "headphones")
        self.assertEqual(director_browser._pick_icon("أول رسالة نصية فتحت باب التواصل السريع.", 0, set()), "chat_bubble")
        self.assertEqual(director_browser._pick_icon("الهاتف الذكي بشاشة اللمس.", 0, set()), "smartphone")

    def test_timeline_sample_four_dated_scenes_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(TIMELINE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for yr, sc in zip(("1876", "1973", "1992", "2007"), scenes):
            self.assertIn(yr, sc["title"])
            self.assertGreaterEqual(len(sc["title"].split()), 14, f"Truncated timeline title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)
        self.assertIn("headphones", icons)
        self.assertIn("chat_bubble", icons)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 4, f"Expected >=4 compound tags, got {tags!r}")
        self.assertIn("الصوت_البشري", tags)
        self.assertIn("الهاتف_الذكي", tags)


if __name__ == "__main__":
    unittest.main()
