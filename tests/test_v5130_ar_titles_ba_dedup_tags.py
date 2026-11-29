"""Round 25 (v5.13.0) tests: full single-clause Arabic titles + dangling verb guard,
deduplicated before_after card titles, book/layers icons for storage/cabinets,
conjunction-free Arabic compound tags, and Libyan Arabic dialect script handling.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


ARCHIVE_BEFORE_AFTER_SCRIPT = (
    "الفرق بين الأرشيف الورقي قديماً والأرشيف الرقمي اليوم يغيّر سرعة العمل بالكامل. "
    "سابقاً كان البحث عن عقد واحد يستغرق ساعات بين الرفوف، واليوم يظهر الملف نفسه بضغطة زر في ثوانٍ. "
    "قديماً كانت غرف كاملة تمتلئ بالخزائن والمجلدات، والآن يُحفظ الأرشيف كله على قرص صغير آمن. "
    "سابقاً كان التلف أو الحريق يمحو السجلات نهائياً، واليوم تحميها النسخ الاحتياطية السحابية تلقائياً."
)

LIBYAN_DIALECT_SCRIPT = (
    "في الصبح البدري وسط المدينة القديمة في طرابلس، تفتح الدكاكين أبوابها وتفوح ريحة القهوة العربية والشاهي الأخضر في الزقاق. "
    "يجتمع الجيران قدام المحلات يتبادلوا الأخبار والضحكة الصافية قبل ما تبدأ زحمة اليوم. "
    "طاسة الشاهي بالرغوة واللوز المحمص تجمع الناس على طاولة واحدة وتخلي الصباح يبدأ بهدوء وود. "
    "هذي بساطة القعدة الليبية اللي تحافظ على روح الحوش والشارع مهما تغير الوقت."
)


class TestV5130ArTitlesBaDedupTags(unittest.TestCase):
    def test_archive_opening_title_preserved_intact_with_title_long_and_dangling_verb_guard(self):
        spec = director_browser.script_to_spec(ARCHIVE_BEFORE_AFTER_SCRIPT)
        t1 = spec["scenes"][0]["title"]
        self.assertIn("سرعة العمل بالكامل", t1)
        # Verify flat_reels applies title-long (>72 chars)
        timings = [
            {"id": sc["id"], "start": i * 3.0, "end": (i + 1) * 3.0, "duration": 3.0, "words": []}
            for i, sc in enumerate(spec["scenes"])
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertIn("title-long", html)
        # Overlong Arabic sentence (>105 chars) must not end on a bare dangling verb
        overlong = (
            "الفرق الكبير بين الأنظمة الإدارية الورقية التقليدية في المؤسسات الحكومية الكبرى قديماً "
            "والأرشيف الرقمي الحديث يغيّر سرعة الإنجاز اليومي ويختصر ساعات المراجعة الطويلة"
        )
        cut_title = director_browser._short_title(overlong, max_words=9)
        self.assertFalse(cut_title.endswith("يغيّر"))
        self.assertFalse(cut_title.endswith("يغير"))

    def test_before_after_cards_do_not_duplicate_body_in_title_and_scene3_not_bulb(self):
        spec = director_browser.script_to_spec(ARCHIVE_BEFORE_AFTER_SCRIPT)
        ba_scenes = [sc for sc in spec["scenes"] if sc["type"] == "before_after"]
        self.assertGreaterEqual(len(ba_scenes), 1)
        for sc in ba_scenes:
            self.assertEqual(sc["before"]["title"], "")
            self.assertEqual(sc["after"]["title"], "")
        # HTML renderer also strips duplicate ba-title even if passed manually
        manual_spec = {
            "id": "ba-test",
            "language": "ar",
            "scenes": [
                {
                    "id": "s1",
                    "type": "before_after",
                    "title": "مقارنة",
                    "text": "سابقاً كان البحث يستغرق ساعات، واليوم يظهر في ثوانٍ.",
                    "before": {"badge": "قبل", "title": "سابقاً كان البحث", "items": ["سابقاً كان البحث يستغرق ساعات"]},
                    "after": {"badge": "بعد", "title": "يظهر الملف", "items": ["يظهر الملف نفسه في ثوانٍ"]},
                }
            ],
        }
        html = flat_reels.build_flat_reels_html(
            manual_spec,
            [{"id": "s1", "start": 0.0, "end": 3.0, "duration": 3.0, "words": []}],
            embed_font=False,
        )
        self.assertNotIn('<div class="ba-title">', html)
        # Scene 3 (cabinets & folders) gets book/layers icon, never bulb
        self.assertNotEqual(spec["scenes"][2]["icon"], "bulb")
        self.assertIn(spec["scenes"][2]["icon"], ("book", "layers"))

    def test_archive_tags_strip_leading_waw_and_exclude_generic_singletons(self):
        spec = director_browser.script_to_spec(ARCHIVE_BEFORE_AFTER_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("الأرشيف_الرقمي", tags)
        self.assertNotIn("والأرشيف_الرقمي", tags)
        self.assertNotIn("الفرق", tags)
        self.assertNotIn("العمل", tags)

    def test_libyan_dialect_script_builds_clean_scenes_and_tags_without_numbers(self):
        spec = director_browser.script_to_spec(LIBYAN_DIALECT_SCRIPT)
        self.assertGreaterEqual(len(spec["scenes"]), 4)
        for sc in spec["scenes"]:
            self.assertNotEqual(sc["type"], "statistic")
            self.assertNotEqual(sc["type"], "timeline")
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        for t in tags:
            self.assertFalse(t.startswith("وال"), f"Conjunction leaked in tag {t!r}: {tags}")


if __name__ == "__main__":
    unittest.main()
