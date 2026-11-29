"""Round 43 (v5.31.0) tests: expanded camera/brain keywords (Round 42 Analogy S2->brain, S4->camera),
temporal/spatial adverb exclusion in Arabic compound tags (أثناء_النوم -> النوم_العميق),
and Round 43 Lake Hillier (Australia) geographic natural wonder sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


ANALOGY_SCRIPT = (
    "تخيّل أن ذاكرة الإنسان ليست قرصاً صلباً يحفظ الملفات جامدة، بل مكتبة حيّة يتغيّر ترتيب رفوفها باستمرار.\n"
    "في كل مرة تستدعي ذكرى قديمة، يسحب أمين المكتبة الكتاب من الرف ثم يعيد كتابة بعض هوامشه بلون اللحظة الحاضرة.\n"
    "وأثناء النوم العميق تُغلق القاعة أبوابها، ليبدأ الفرز الهادئ بين التفاصيل العابرة والخبرات التي تستحق البقاء طويلاً.\n"
    "لذلك لا نحتفظ بالماضي كصورة فوتوغرافية ثابتة، بل نعيد صياغته مع كل تجربة جديدة نعيشها."
)

GEO_WONDER_SCRIPT = (
    "على جزيرة نائية جنوب أستراليا تختبئ بحيرة هيلير بلونها الوردي اللامع الذي يبدو كلوحة مرسومة بالفرشاة.\n"
    "سرّ هذا اللون الفريد يعود إلى نوع خاص من الطحالب الدقيقة تعيش في المياه المالحة وتنتج صبغة طبيعية زاهية.\n"
    "والغريب أن لون البحيرة لا يتغيّر حتى لو أخذت منها كوباً صغيراً، إذ يبقى وردياً صافياً تحت أشعة الشمس.\n"
    "ورغم ملوحتها العالية فإن السباحة فيها آمنة تماماً، وتُعد اليوم واحدة من أكثر المعالم الطبيعية جذباً للتصوير الجوي."
)


class TestV5310CameraBrainAdverbTagsGeoWonder(unittest.TestCase):
    def test_analogy_regression_s2_brain_s4_camera_and_nawm_ameeq_tag(self):
        spec = director_browser.script_to_spec(ANALOGY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "book")
        self.assertEqual(scenes[1]["icon"], "brain")
        self.assertEqual(scenes[2]["icon"], "sleep_zzz")
        self.assertEqual(scenes[3]["icon"], "camera")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("النوم_العميق", tags)
        self.assertNotIn("أثناء_النوم", tags)
        self.assertIn("ذاكرة_الإنسان", tags)
        self.assertIn("اللحظة_الحاضرة", tags)

    def test_temporal_spatial_adverbs_blocked_as_compound_tag_heads(self):
        for adv in ("أثناء", "خلال", "طوال", "لدى", "نحو"):
            self.assertIn(adv, autopilot._AR_TAG_STOPWORDS)
        spec = director_browser.script_to_spec("خلال الليل الطويل وطوال النهار الهادئ تتبدل ألوان السماء.")
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("خلال_الليل", tags)
        self.assertNotIn("طوال_النهار", tags)

    def test_geo_wonder_sample_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(GEO_WONDER_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 14, f"Truncated geo wonder title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)
        self.assertEqual(scenes[0]["icon"], "globe")
        self.assertNotEqual(scenes[1]["icon"], "clock")
        self.assertEqual(scenes[3]["icon"], "camera")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("الطحالب_الدقيقة", tags)
        self.assertIn("التصوير_الجوي", tags)


if __name__ == "__main__":
    unittest.main()
