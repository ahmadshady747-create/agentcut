"""Round 30 (v5.18.0) tests: general morphological لـ preposition stripping in Arabic tags,
hourglass & chat_bubble icon mappings + cleaner fallback icons, and 8-scene long-form
documentary essay splitting with unique icons and complete titles.
"""
from __future__ import annotations

import inspect
import unittest

from agentcut import autopilot, director_browser


WRITING_HISTORY_LONG_ESSAY = (
    "بدأ الإنسان رحلته مع التدوين منذ آلاف السنين حين احتاج لكتابة الحسابات والعقود على ألواح الطين الرطبة. "
    "ومع اتساع المدن انتقل الكتّاب إلى لفائف البردي والرقوق الجلدية لحفظ المعرفة ونقلها عبر القوافل البعيدة. "
    "ثم أحدث اختراع الورق قفزة هائلة خفضت تكلفة النسخ وفتحت أبواب المعرفة أمام شرائح أوسع من الناس. "
    "وبعد قرون جاءت المطبعة المتحركة لتضاعف عدد الكتب وتنشر العلوم والآداب في كل قارة. "
    "لم يقتصر أثر الكتابة على تخزين المعلومات، بل غيّر طريقة التفكير والنقاش وبناء الحضارات. "
    "واليوم تحمل شاشات صغيرة مكتبات كاملة في جيب واحد لقراءة النصوص ومراجعة المصادر في لحظات. "
    "ورغم تبدل الأدوات من القصب إلى الضوء الرقمي، بقي الهدف واحداً هو صون الذاكرة الإنسانية. "
    "فالكلمة المكتوبة هي الجسر الهادئ الذي يربط الأجيال ويمنح الأيام صوتاً لا يغيب."
)

LITERARY_QUOTE_SCRIPT = (
    "ليس كل صمت فراغاً، ففي الهدوء تنضج الأفكار الكبيرة قبل أن تولد الكلمات. "
    "قد يبدو الطريق الطويل بطيئاً في أوله، لكن الخطوات الثابتة تصنع أثراً لا يمحوه الزمن. "
    "من يزرع بذرة الصبر في يومه يحصد طمأنينة القلب في غده. "
    "الحكمة الحقيقية أن تعرف متى تتكلم بوضوح، ومتى تترك للأيام أن تجيب عنك."
)


class TestV5180MorphLamLongformIcons(unittest.TestCase):
    def test_general_morphological_lam_rule_replaces_hardcoded_map_and_handles_novel_masdars(self):
        src = inspect.getsource(autopilot._extract_clean_arabic_tags)
        self.assertNotIn("_ar_lam_triliteral", src)

        spec = director_browser.script_to_spec(WRITING_HISTORY_LONG_ESSAY)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=16)
        self.assertIn("كتابة_الحسابات", tags)
        self.assertIn("قراءة_النصوص", tags)
        self.assertIn("حفظ_المعرفة", tags)
        self.assertNotIn("لكتابة_الحسابات", tags)
        self.assertNotIn("لقراءة_النصوص", tags)
        self.assertNotIn("لحفظ_المعرفة", tags)

        # Novel unseen masdars and root-lam protection
        novel_spec = director_browser.script_to_spec(
            "تعمل الفرق المحلية لحماية البيئة وعرض لوحة الفنان داخل قاعة المتحف."
        )
        novel_tags = autopilot._extract_clean_arabic_tags(novel_spec, max_tags=12)
        self.assertIn("حماية_البيئة", novel_tags)
        self.assertNotIn("لحماية_البيئة", novel_tags)
        self.assertIn("لوحة_الفنان", novel_tags)
        self.assertNotIn("وحة_الفنان", novel_tags)

    def test_quote_scene_7_uses_hourglass_or_chat_bubble_instead_of_layers(self):
        spec = director_browser.script_to_spec(LITERARY_QUOTE_SCRIPT)
        last_sc = spec["scenes"][-1]
        self.assertNotEqual(last_sc["icon"], "layers")
        self.assertIn(last_sc["icon"], ("hourglass", "chat_bubble"))

    def test_longform_8_scene_essay_has_unique_icons_hourglass_chat_and_complete_titles(self):
        spec = director_browser.script_to_spec(WRITING_HISTORY_LONG_ESSAY)
        scenes = spec["scenes"]
        self.assertGreaterEqual(len(scenes), 8)
        icons = [sc["icon"] for sc in scenes]
        # Zero duplicate icons across all scenes
        self.assertEqual(len(icons), len(set(icons)), f"Duplicate icons found: {icons}")
        self.assertTrue(
            "hourglass" in icons or "chat_bubble" in icons,
            f"Expected hourglass or chat_bubble in longform icons: {icons}",
        )
        for sc in scenes:
            # Complete single-clause titles without abrupt cuts
            self.assertGreaterEqual(len(sc["title"].split()), 4)


if __name__ == "__main__":
    unittest.main()
