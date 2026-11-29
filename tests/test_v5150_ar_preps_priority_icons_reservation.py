"""Round 27 (v5.15.0) tests: Arabic prepositional prefix stripping in tags (بالـ/كالـ/للـ/لـ/بـ),
priority subject icon protection (coffee on Libyan Scene 2), direct-keyword icon reservation
(book on Ibn al-Haytham's 'كتاب المناظر'), and step-by-step mint tutorial handling.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


IBN_AL_HAYTHAM_SCRIPT = (
    "الحسن بن الهيثم عالم بصريات ومهندس عربي غيّر مسار الفيزياء والتجربة العلمية في العالم. "
    "رفض الاكتفاء بالنظريات القديمة، وأثبت داخل غرفته المظلمة أن العين تبصر لأن الضوء ينعكس من الأجسام إليها. "
    "صمّم القمرة المظلمة التي مهّدت لاختراع الكاميرا، وألّف كتاب المناظر مرجعاً لأوروبا قروناً طويلة. "
    "بفضله ترسّخ المنهج التجريبي القائم على الملاحظة والاختبار الدقيق."
)

LIBYAN_DIALECT_SCRIPT = (
    "في الصبح البدري وسط المدينة القديمة في طرابلس، تفتح الدكاكين أبوابها وتفوح ريحة القهوة العربية والشاهي الأخضر في الزقاق. "
    "يجتمع الجيران قدام المحلات يتبادلوا الأخبار والضحكة الصافية قبل ما تبدأ زحمة اليوم. "
    "طاسة الشاهي بالرغوة واللوز المحمص تجمع الناس على طاولة واحدة وتخلي الصباح يبدأ بهدوء وود. "
    "هذي بساطة القعدة الليبية اللي تحافظ على روح الحوش والشارع مهما تغير الوقت."
)

MINT_TUTORIAL_SCRIPT = (
    "ابدأ باختيار أصيص واسع بفتحات تصريف سفلية حتى لا تتعفن الجذور. "
    "املأ الأصيص بتربة خفيفة ممزوجة بالسماد العضوي لضمان التهوية الجيدة. "
    "اغرس عقل النعناع الطازجة على عمق بسيط، ثم اروها بالماء المعتدل دون إغراق. "
    "ضع الأصيص قرب نافذة مشمسة تصلها إضاءة الصباح الهادئة. "
    "قلّم القمم النامية بانتظام ليتفرع النبات بكثافة ويمنحك أوراقاً عطرة طوال الموسم."
)


class TestV5150ArPrepsPriorityIconsReservation(unittest.TestCase):
    def test_ibn_al_haytham_tags_strip_prepositions_and_book_reserved_for_kitab_scene(self):
        spec = director_browser.script_to_spec(IBN_AL_HAYTHAM_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("النظريات_القديمة", tags)
        self.assertNotIn("بالنظريات_القديمة", tags)
        self.assertIn("اختراع_الكاميرا", tags)
        self.assertNotIn("لاختراع_الكاميرا", tags)
        kitab_scenes = [sc for sc in spec["scenes"] if "كتاب المناظر" in sc["text"]]
        self.assertEqual(len(kitab_scenes), 1)
        self.assertEqual(kitab_scenes[0]["icon"], "book")

    def test_libyan_scene_2_restores_coffee_over_map_pin(self):
        spec = director_browser.script_to_spec(LIBYAN_DIALECT_SCRIPT)
        self.assertEqual(spec["scenes"][0]["icon"], "sun")
        self.assertEqual(spec["scenes"][1]["icon"], "coffee")
        self.assertEqual(spec["scenes"][2]["icon"], "handshake")

    def test_mint_tutorial_strips_prepositions_and_selects_nature_icons(self):
        spec = director_browser.script_to_spec(MINT_TUTORIAL_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("السماد_العضوي", tags)
        self.assertNotIn("بالسماد_العضوي", tags)
        self.assertIn("الماء_المعتدل", tags)
        self.assertNotIn("بالماء_المعتدل", tags)
        self.assertIn("ضمان_التهوية", tags)
        self.assertNotIn("لضمان_التهوية", tags)
        icons = [sc["icon"] for sc in spec["scenes"]]
        self.assertIn("leaf", icons)
        self.assertIn("droplet", icons)
        self.assertIn("sun", icons)


if __name__ == "__main__":
    unittest.main()
