"""Round 31 (v5.19.0) tests: indefinite وـ/فـ conjunction stripping in Arabic tags with
root-و/ف noun protection, scroll icon for papyrus/manuscripts instead of thermometer,
and explicit cold-water thermometer matching on the myth-vs-reality sample.
"""
from __future__ import annotations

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

MYTH_VS_REALITY_SCRIPT = (
    "يعتقد كثيرون أن القراءة في الإضاءة الخافتة تُتلف البصر بشكل دائم، لكن أطباء العيون يؤكدون أنها تسبب إجهاداً مؤقتاً فقط. "
    "كما يشيع أن شرب الماء البارد يوقف الهضم فوراً، والحقيقة أن المعدة تُعدّل حرارته خلال لحظات. "
    "الأهم لوقاية العين وتنشيط التركيز هو أخذ فترات راحة منتظمة وإبعاد الشاشة قليلاً."
)


class TestV5190ArWawIndefAndScrollIcons(unittest.TestCase):
    def test_essay_strips_waw_from_indef_masdar_and_scene2_uses_scroll_not_thermometer(self):
        spec = director_browser.script_to_spec(WRITING_HISTORY_LONG_ESSAY)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=16)
        self.assertIn("مراجعة_المصادر", tags)
        self.assertNotIn("ومراجعة_المصادر", tags)
        # Scene 2 (papyrus & parchment scrolls) gets scroll, never thermometer
        self.assertEqual(spec["scenes"][1]["icon"], "scroll")

    def test_myth_vs_reality_strips_waw_protects_root_waw_and_matches_cold_water(self):
        spec = director_browser.script_to_spec(MYTH_VS_REALITY_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("تنشيط_التركيز", tags)
        self.assertNotIn("وتنشيط_التركيز", tags)
        self.assertIn("وقاية_العين", tags)
        self.assertNotIn("قاية_العين", tags)
        # Explicit 'الماء البارد' still matches thermometer/droplet cleanly
        self.assertEqual(
            director_browser._pick_icon("شرب الماء البارد جداً", 0, {"droplet"}),
            "thermometer",
        )


if __name__ == "__main__":
    unittest.main()
