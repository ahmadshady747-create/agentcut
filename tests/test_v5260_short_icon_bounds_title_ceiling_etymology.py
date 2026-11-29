"""Round 38 (v5.26.0) tests: Arabic word-boundary guard for short icon keywords,
expanded rocket/scale triggers, 22-word / 140-char Arabic comma title ceiling,
expanded Form I feminine past-tense verb filter, and Etymology Spotlight ("صفر / Zero") sample.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


POSTMORTEM_SCRIPT = (
    "في عام 1999 تحطّم مسبار المريخ قبل دخوله المدار، وخسرت المهمة الفضائية 125 مليون دولار في لحظة واحدة.\n"
    "السبب لم يكن عطلاً في المحرك، بل تعارض وحدات القياس بين فريق يستخدم النظام المتري وآخر يستخدم النظام الإمبراطوري.\n"
    "أدّى هذا الخطأ البسيط في تحويل الأرقام إلى انحراف مسار المركبة واحتراقها داخل الغلاف الجوي للكوكب.\n"
    "الدرس الهندسي الحاسم: توحيد المعايير التقنية ومراجعة الواجهات البرمجية أهم من أي حساب منفرد."
)

ETYMOLOGY_SCRIPT = (
    "أصل كلمة «صفر» في الإنجليزية والفرنسية يعود مباشرة إلى الكلمة العربية «صِفر» التي تعني الفراغ التام في الحساب.\n"
    "حين انتقلت الأرقام العربية إلى أوروبا في العصور الوسطى، تُرجم اللفظ إلى اللاتينية «زيفيروم» ثم اختُصر لاحقاً إلى «زيرو».\n"
    "ورغم أن الصفر يمثّل اللاشيء ظاهرياً، فإنه يستخدم اليوم لبناء النظام الثنائي الذي يشغّل كل الحواسيب والشبكات الحديثة.\n"
    "وهكذا تحوّلت كلمة عربية قصيرة من أربعة أحرف إلى حجر الأساس الصامت في لغة البرمجة والاقتصاد الرقمي العالمي."
)


class TestV5260ShortIconBoundsTitleCeilingEtymology(unittest.TestCase):
    def test_short_arabic_keywords_do_not_match_inside_longer_words(self):
        # "دم" (vessel) must NOT match inside "يستخدم", and "أرق" (sleep_zzz) must NOT match inside "الأرقام"
        self.assertNotEqual(director_browser._pick_icon("فريق يستخدم النظام المتري للقياس.", 0, set()), "vessel")
        self.assertNotEqual(director_browser._pick_icon("تحويل الأرقام بدقة يمنع الأخطاء.", 0, set()), "sleep_zzz")
        # Real standalone/prefixed words still match
        self.assertEqual(director_browser._pick_icon("يتدفق الدم في الشرايين.", 0, set()), "vessel")
        self.assertEqual(director_browser._pick_icon("الأرق المزمن يرهق الجسم.", 0, set()), "sleep_zzz")

    def test_postmortem_regression_icons_full_s2_title_and_no_khasirat_tag(self):
        spec = director_browser.script_to_spec(POSTMORTEM_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "rocket")
        self.assertEqual(scenes[1]["icon"], "scale")
        self.assertNotIn(scenes[2]["icon"], ("sleep_zzz", "vessel"))
        # Scene 2 (19 words) must now stay complete across the Arabic comma with no truncated body
        self.assertIn("بل تعارض وحدات القياس بين فريق يستخدم النظام المتري وآخر يستخدم النظام الإمبراطوري", scenes[1]["title"])
        self.assertFalse(scenes[1].get("body"))

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("خسرت_المهمة", tags)

    def test_etymology_sample_full_titles_no_false_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(ETYMOLOGY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 16, f"Truncated etymology title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")
            self.assertNotIn(sc["icon"], ("sleep_zzz", "vessel"))

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("انتقلت_الأرقام", tags)
        self.assertNotIn("تحولت_كلمة", tags)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 4, f"Expected >=4 compound tags, got {tags!r}")


if __name__ == "__main__":
    unittest.main()
