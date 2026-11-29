"""Round 23 (v5.11.0) tests: zero orphan ordinal scenes/titles, zero hardcoded generic
template filler across layers/cycle/process, Arabic verb filtering in tags (including
و/ف/س-prefixed verbs), and NBSP protection for unbreakable Arabic title compounds.
"""
from __future__ import annotations

import json
import unittest

from agentcut import autopilot, director_browser, flat_reels


WIFI_LIST_SCRIPT = (
    "خمس أخطاء شائعة تُضعف شبكة الواي فاي داخل بيتك دون أن تنتبه. "
    "أولاً، وضع جهاز التوجيه داخل خزانة مغلقة أو خلف التلفاز يحجب الإشارة فوراً. "
    "ثانياً، تركه في زاوية بعيدة من المنزل يترك الغرف المقابلة بلا تغطية. "
    "ثالثاً، وضعه بجوار الميكروويف يسبب تشويشاً مستمراً على الموجات. "
    "رابعاً، إهمال تحديث نظام الجهاز يبطئ الاتصال ويُضعف الأمان. "
    "خامساً، ترك عشرات الأجهزة القديمة متصلة يستنزف السرعة طوال اليوم."
)

LIGHTHOUSE_STORY_SCRIPT = (
    "في ليلة عاصفة انطفأ مصباح المنارة القديمة فوق الصخور المظلمة، وتاهت قوارب الصيد وسط الضباب الكثيف. "
    "صعد الحارس العجوز الدرج الحجري المبتل وهو يحمل فتيلة جافة وقارورة زيت دافئ. "
    "حاول إشعال الشعلة مراراً والريح تطفئها، فجعل معطفه الصوفي درعاً حول الزجاج حتى اشتعل الضوء أخيراً. "
    "عاد الشعاع الذهبي يدور فوق البحر الهادئ، واهتدت القوارب كلها إلى الميناء سالمة قبل الفجر."
)

BANNED_GENERIC_FILLERS = (
    "الطبقة الخارجية",
    "المعالجة الداخلية",
    "الأثر المباشر",
    "إشارة",
    "معالجة",
    "استجابة",
    "توازن",
    "التحول الرئيسي",
    "النتيجة الحالية",
)


class TestV5110OrdinalsNoFillerArabicTags(unittest.TestCase):
    def test_wifi_list_has_no_orphan_ordinal_scenes_or_titles_and_keeps_opening_tail(self):
        spec = director_browser.script_to_spec(WIFI_LIST_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 6)
        # Opening title preserves full sentence including "دون أن تنتبه"
        self.assertIn("دون أن تنتبه", scenes[0]["title"])
        for sc in scenes:
            self.assertFalse(
                director_browser._is_bare_ordinal(sc["text"]),
                f"Orphan ordinal scene text: {sc}",
            )
            self.assertFalse(
                director_browser._is_bare_ordinal(sc["title"]),
                f"Orphan ordinal scene title: {sc}",
            )
            self.assertGreaterEqual(len(sc["title"].split()), 3, f"Title too short: {sc['title']!r}")

    def test_english_ordinal_title_does_not_stop_at_bare_ordinal(self):
        title = director_browser._short_title("First, keep the router away from thick metal cabinets.")
        self.assertFalse(director_browser._is_bare_ordinal(title))
        self.assertIn("router", title.lower())

    def test_no_generic_template_filler_in_wifi_list_or_lighthouse_story(self):
        for label, script in (("wifi", WIFI_LIST_SCRIPT), ("lighthouse", LIGHTHOUSE_STORY_SCRIPT)):
            spec = director_browser.script_to_spec(script)
            card_fields = []
            for sc in spec["scenes"]:
                for key in ("layers", "steps", "nodes", "panels", "items", "before", "after"):
                    if key in sc:
                        card_fields.append(sc[key])
            dumped = json.dumps(card_fields, ensure_ascii=False)
            for filler in BANNED_GENERIC_FILLERS:
                self.assertNotIn(
                    filler,
                    dumped,
                    f"Banned generic template filler {filler!r} leaked into {label} template cards",
                )

    def test_arabic_tags_filter_conjunction_prefixed_verbs(self):
        spec = director_browser.script_to_spec(WIFI_LIST_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        for tag in tags:
            parts = tag.split("_")
            for p in parts:
                self.assertFalse(
                    autopilot._is_arabic_verb(p),
                    f"Verb token {p!r} leaked into Arabic tag {tag!r}: {tags}",
                )
        self.assertNotIn("ويضعف_الأمان", tags)
        self.assertTrue(autopilot._is_arabic_verb("ويضعف"))
        self.assertTrue(autopilot._is_arabic_verb("فيحجب"))
        self.assertTrue(autopilot._is_arabic_verb("وتاهت"))

    def test_title_protects_wifi_compound_with_nbsp(self):
        spec = director_browser.script_to_spec(WIFI_LIST_SCRIPT)
        timings = [
            {"id": sc["id"], "start": i * 3.0, "end": (i + 1) * 3.0, "duration": 3.0, "words": []}
            for i, sc in enumerate(spec["scenes"])
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertIn("الواي\u00A0فاي", html)


if __name__ == "__main__":
    unittest.main()
