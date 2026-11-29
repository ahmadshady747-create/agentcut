"""Round 42 (v5.30.0) tests: hidden-icon budget preservation on statistic/callout scenes,
subject-priority guard on _direct_reserve_rules (Timeline S4 2007 -> smartphone),
and Round 42 extended scientific analogy (human memory as living library) sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


TIMELINE_SCRIPT = (
    "عام 1876 شهد أول مكالمة هاتفية سلكية قصيرة، حين نُقل الصوت البشري عبر خيط نحاسي لأول مرة في التاريخ.\n"
    "وفي عام 1973 خرج أول هاتف محمول مستقل إلى الشارع بوزن يتجاوز كيلوغراماً كاملاً وبطارية لا تدوم سوى نصف ساعة.\n"
    "ثم حمل عام 1992 أول رسالة نصية قصيرة، ففتح باباً جديداً للتواصل الصامت السريع بين ملايين المستخدمين.\n"
    "ومع عام 2007 دخل الهاتف الذكي بشاشة اللمس ليجمع الكاميرا والإنترنت والمكتبة في جيب واحد."
)

ANALOGY_SCRIPT = (
    "تخيّل أن ذاكرة الإنسان ليست قرصاً صلباً يحفظ الملفات جامدة، بل مكتبة حيّة يتغيّر ترتيب رفوفها باستمرار.\n"
    "في كل مرة تستدعي ذكرى قديمة، يسحب أمين المكتبة الكتاب من الرف ثم يعيد كتابة بعض هوامشه بلون اللحظة الحاضرة.\n"
    "وأثناء النوم العميق تُغلق القاعة أبوابها، ليبدأ الفرز الهادئ بين التفاصيل العابرة والخبرات التي تستحق البقاء طويلاً.\n"
    "لذلك لا نحتفظ بالماضي كصورة فوتوغرافية ثابتة، بل نعيد صياغته مع كل تجربة جديدة نعيشها."
)


class TestV5300IconBudgetReserveAnalogy(unittest.TestCase):
    def test_timeline_s4_2007_picks_smartphone_instead_of_tail_book_and_stat_s2_does_not_steal_it(self):
        spec = director_browser.script_to_spec(TIMELINE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "headphones")
        self.assertEqual(scenes[1]["type"], "statistic")
        self.assertEqual(scenes[2]["icon"], "chat_bubble")
        # Scene 4 (2007) displays its icon visibly and MUST get smartphone, not tail-mention book
        self.assertEqual(scenes[3]["icon"], "smartphone")
        self.assertNotEqual(scenes[3]["icon"], "book")

        # All icon-displaying scenes have unique icons
        visible_icons = [sc["icon"] for sc in scenes if sc["type"] not in ("statistic", "callout")]
        self.assertEqual(len(visible_icons), len(set(visible_icons)))

    def test_direct_reserve_respects_earlier_primary_subject(self):
        # Tail mention "والمكتبة" must not override leading "الهاتف الذكي",
        # while leading "كتاب المناظر" still reserves book.
        s = "ألف ابن الهيثم كتاب المناظر الذي غيّر علم البصريات."
        spec = director_browser.script_to_spec(s)
        self.assertEqual(spec["scenes"][0]["icon"], "book")

    def test_extended_analogy_sample_full_titles_topical_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(ANALOGY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 14, f"Truncated analogy title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        visible_icons = [sc["icon"] for sc in scenes if sc["type"] not in ("statistic", "callout")]
        self.assertEqual(len(visible_icons), len(set(visible_icons)))
        self.assertNotIn("microscope", [sc["icon"] for sc in scenes])

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 3, f"Expected >=3 compound tags, got {tags!r}")
        self.assertIn("ذاكرة_الإنسان", tags)
        self.assertIn("اللحظة_الحاضرة", tags)


if __name__ == "__main__":
    unittest.main()
