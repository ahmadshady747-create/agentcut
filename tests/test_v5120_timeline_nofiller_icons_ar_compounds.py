"""Round 24 (v5.12.0) tests: zero leftover timeline placeholder text, accurate Arabic
narrative/tech icon selection (no sleep_zzz on night storms), clean before/after
comparison cards, and fixed Arabic compound tags (الواي_فاي without stray singletons).
"""
from __future__ import annotations

import inspect
import json
import unittest

from agentcut import autopilot, director_browser


ARCHIVE_BEFORE_AFTER_SCRIPT = (
    "الفرق بين الأرشيف الورقي قديماً والأرشيف الرقمي اليوم يغيّر سرعة العمل بالكامل. "
    "سابقاً كان البحث عن عقد واحد يستغرق ساعات بين الرفوف، واليوم يظهر الملف نفسه بضغطة زر في ثوانٍ. "
    "قديماً كانت غرف كاملة تمتلئ بالخزائن والمجلدات، والآن يُحفظ الأرشيف كله على قرص صغير آمن. "
    "سابقاً كان التلف أو الحريق يمحو السجلات نهائياً، واليوم تحميها النسخ الاحتياطية السحابية تلقائياً."
)

LIGHTHOUSE_STORY_SCRIPT = (
    "في ليلة عاصفة انطفأ مصباح المنارة القديمة فوق الصخور المظلمة، وتاهت قوارب الصيد وسط الضباب الكثيف. "
    "صعد الحارس العجوز الدرج الحجري المبتل وهو يحمل فتيلة جافة وقارورة زيت دافئ. "
    "حاول إشعال الشعلة مراراً والريح تطفئها، فجعل معطفه الصوفي درعاً حول الزجاج حتى اشتعل الضوء أخيراً. "
    "عاد الشعاع الذهبي يدور فوق البحر الهادئ، واهتدت القوارب كلها إلى الميناء سالمة قبل الفجر."
)

WIFI_LIST_SCRIPT = (
    "خمس أخطاء شائعة تُضعف شبكة الواي فاي داخل بيتك دون أن تنتبه. "
    "أولاً، وضع جهاز التوجيه داخل خزانة مغلقة أو خلف التلفاز يحجب الإشارة فوراً. "
    "ثانياً، تركه في زاوية بعيدة من المنزل يترك الغرف المقابلة بلا تغطية. "
    "ثالثاً، وضعه بجوار الميكروويف يسبب تشويشاً مستمراً على الموجات. "
    "رابعاً، إهمال تحديث نظام الجهاز يبطئ الاتصال ويُضعف الأمان. "
    "خامساً، ترك عشرات الأجهزة القديمة متصلة يستنزف السرعة طوال اليوم."
)


class TestV5120TimelineNoFillerIconsArCompounds(unittest.TestCase):
    def test_zero_leftover_timeline_filler_in_source_and_empty_return_on_nonsplittable(self):
        src = inspect.getsource(director_browser)
        self.assertNotIn("التحول الرئيسي", src)
        self.assertNotIn("النتيجة الحالية", src)
        self.assertNotIn("الطبقة الخارجية", src)
        self.assertEqual(
            director_browser._extract_timeline_items("حدث تاريخي واحد بلا فواصل زمنية", ["2020"]),
            [],
        )

    def test_lighthouse_storm_does_not_pick_sleep_zzz_and_explicit_sleep_still_works(self):
        spec = director_browser.script_to_spec(LIGHTHOUSE_STORY_SCRIPT)
        self.assertNotEqual(spec["scenes"][0]["icon"], "sleep_zzz")
        self.assertIn(spec["scenes"][0]["icon"], ("wind", "bulb"))
        # Explicit sleep text still picks sleep_zzz
        self.assertEqual(director_browser._pick_icon("قلة النوم العميق تسبب الأرق والتعب", 0, set()), "sleep_zzz")

    def test_archive_before_after_cards_use_only_script_text_and_relevant_icons(self):
        spec = director_browser.script_to_spec(ARCHIVE_BEFORE_AFTER_SCRIPT)
        scenes = spec["scenes"]
        self.assertGreaterEqual(len(scenes), 4)
        types = [sc["type"] for sc in scenes]
        self.assertIn("before_after", types)
        for sc in scenes:
            self.assertNotEqual(sc["icon"], "pill")
            if sc["type"] == "before_after":
                self.assertIn("before", sc)
                self.assertIn("after", sc)
                self.assertNotEqual(sc["after"]["items"][0], "الوضع الحالي")

    def test_wifi_tags_capture_alwifi_compound_and_suppress_stray_singletons(self):
        spec = director_browser.script_to_spec(WIFI_LIST_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("الواي_فاي", tags)
        self.assertNotIn("الواي", tags)
        self.assertNotIn("التلفاز", tags)
        # At least 4 genuine Arabic compound tags before base tags
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 4, f"Expected >=4 compounds, got: {tags}")


if __name__ == "__main__":
    unittest.main()
