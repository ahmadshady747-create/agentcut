"""Round 40 (v5.28.0) tests: explicit AI-only robot icon disambiguation,
expanded clock plurals & handshake teamwork keywords (Round 39 debate regression),
and Round 40 second-person open letter sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


DEBATE_SCRIPT = (
    "هل العمل عن بُعد هو مستقبل الوظائف فعلاً، أم أن المكتب الحضوري لا يزال ضرورة مهنية لا غنى عنها؟\n"
    "أنصار العمل عن بُعد يرون أنه يوفّر ساعات المواصلات المرهقة، ويرفع التركيز الفردي ويمنح الموظف مرونة حقيقية مع أسرته.\n"
    "في المقابل يحذّر مؤيدو العمل المكتبي من ضعف الانتماء المؤسسي وتباطؤ التعلّم السريع الذي يولد من الاحتكاك اليومي المباشر.\n"
    "وبين الرأيين تتجه الشركات الناجحة اليوم إلى النموذج الهجين الذي يجمع هدوء البيت مع حيوية اللقاء الأسبوعي في المكتب."
)

OPEN_LETTER_SCRIPT = (
    "عزيزي المبرمج في سنتك الأولى، لا تقلق إذا شعرت أحياناً أن الكود أمامك يتكلم لغة غريبة لا تفهمها بعد.\n"
    "كل مهندس خبير مرّ تماماً بساعات الحيرة نفسها أمام شاشة الطرفية، وواجه أخطاء بسيطة أوقفت مشروعه لساعات طويلة.\n"
    "لا تقارن بدايتك الهادئة بنهاية طريق الآخرين، بل اجعل كل رسالة خطأ دليلاً عملياً يعلّمك تفصيلة جديدة في الصنعة.\n"
    "استمر في البناء اليومي الصبور، وستكتشف بعد عام واحد أن الثقة الحقيقية تولد من التجربة والتعاون لا من الحفظ وحده."
)


class TestV5280RobotDisambigDebateOpenLetter(unittest.TestCase):
    def test_robot_triggers_only_on_explicit_ai_or_robotics_terms(self):
        self.assertEqual(director_browser._pick_icon("يعتمد التطبيق على نموذج لغوي حديث للذكاء الاصطناعي.", 0, set()), "robot")
        self.assertEqual(director_browser._pick_icon("الروبوت الصناعي ينفّذ المهام المتكررة بدقة.", 0, set()), "robot")
        self.assertNotEqual(director_browser._pick_icon("النموذج الهجين يجمع بين البيت والمكتب.", 0, set()), "robot")

    def test_debate_regression_s2_clock_and_s4_handshake_no_robot(self):
        spec = director_browser.script_to_spec(DEBATE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[1]["icon"], "clock")
        self.assertEqual(scenes[3]["icon"], "handshake")
        self.assertNotIn("robot", [sc["icon"] for sc in scenes])

    def test_open_letter_sample_full_titles_topical_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(OPEN_LETTER_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 16, f"Truncated open-letter title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)
        self.assertIn("code", icons)
        self.assertIn("warning", icons)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 4, f"Expected >=4 compound tags, got {tags!r}")
        self.assertIn("الثقة_الحقيقية", tags)


if __name__ == "__main__":
    unittest.main()
