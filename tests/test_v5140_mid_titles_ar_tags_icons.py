"""Round 26 (v5.14.0) tests: full Arabic middle-scene titles on non-percentage scenes,
singleton-fallback suppression at >=3 compounds, clean scroll matching without 'قديم',
and expanded Arabic icon mappings (sun/map_pin/handshake/coffee/eye/camera/book).
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


LIBYAN_DIALECT_SCRIPT = (
    "في الصبح البدري وسط المدينة القديمة في طرابلس، تفتح الدكاكين أبوابها وتفوح ريحة القهوة العربية والشاهي الأخضر في الزقاق. "
    "يجتمع الجيران قدام المحلات يتبادلوا الأخبار والضحكة الصافية قبل ما تبدأ زحمة اليوم. "
    "طاسة الشاهي بالرغوة واللوز المحمص تجمع الناس على طاولة واحدة وتخلي الصباح يبدأ بهدوء وود. "
    "هذي بساطة القعدة الليبية اللي تحافظ على روح الحوش والشارع مهما تغير الوقت."
)

ARCHIVE_BEFORE_AFTER_SCRIPT = (
    "الفرق بين الأرشيف الورقي قديماً والأرشيف الرقمي اليوم يغيّر سرعة العمل بالكامل. "
    "سابقاً كان البحث عن عقد واحد يستغرق ساعات بين الرفوف، واليوم يظهر الملف نفسه بضغطة زر في ثوانٍ. "
    "قديماً كانت غرف كاملة تمتلئ بالخزائن والمجلدات، والآن يُحفظ الأرشيف كله على قرص صغير آمن. "
    "سابقاً كان التلف أو الحريق يمحو السجلات نهائياً، واليوم تحميها النسخ الاحتياطية السحابية تلقائياً."
)

IBN_AL_HAYTHAM_SCRIPT = (
    "الحسن بن الهيثم عالم بصريات ومهندس عربي غيّر مسار الفيزياء والتجربة العلمية في العالم. "
    "رفض الاكتفاء بالنظريات القديمة، وأثبت داخل غرفته المظلمة أن العين تبصر لأن الضوء ينعكس من الأجسام إليها. "
    "صمّم القمرة المظلمة التي مهّدت لاختراع الكاميرا، وألّف كتاب المناظر مرجعاً لأوروبا قروناً طويلة. "
    "بفضله ترسّخ المنهج التجريبي القائم على الملاحظة والاختبار الدقيق."
)


class TestV5140MidTitlesArTagsIcons(unittest.TestCase):
    def test_libyan_middle_scene_titles_preserved_and_icons_upgraded(self):
        spec = director_browser.script_to_spec(LIBYAN_DIALECT_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 5)
        self.assertIn("في الزقاق", scenes[1]["title"])
        self.assertIn("قبل ما تبدأ زحمة اليوم", scenes[2]["title"])
        self.assertIn("بهدوء وود", scenes[3]["title"])
        # Scene 1 (morning in Tripoli Old City) must NOT be scroll; must be sun or map_pin
        self.assertNotEqual(scenes[0]["icon"], "scroll")
        self.assertIn(scenes[0]["icon"], ("sun", "map_pin"))
        # Scene 3 (neighbors gathering) gets handshake
        self.assertEqual(scenes[2]["icon"], "handshake")

    def test_archive_tags_emit_zero_stray_singletons_with_three_compounds(self):
        spec = director_browser.script_to_spec(ARCHIVE_BEFORE_AFTER_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("الأرشيف_الورقي", tags)
        self.assertIn("الأرشيف_الرقمي", tags)
        self.assertIn("النسخ_الاحتياطية", tags)
        self.assertNotIn("البحث", tags)
        self.assertNotIn("الرفوف", tags)

    def test_ibn_al_haytham_spotlight_full_titles_and_optics_icons(self):
        spec = director_browser.script_to_spec(IBN_AL_HAYTHAM_SCRIPT)
        scenes = spec["scenes"]
        self.assertGreaterEqual(len(scenes), 4)
        icons = [sc["icon"] for sc in scenes]
        self.assertIn("eye", icons)
        self.assertIn("camera", icons)
        # Middle scenes preserve complete clauses without abrupt 9-word cuts
        joined_titles = " | ".join(sc["title"] for sc in scenes)
        self.assertIn("من الأجسام إليها", joined_titles)
        self.assertIn("قروناً طويلة", joined_titles)


if __name__ == "__main__":
    unittest.main()
