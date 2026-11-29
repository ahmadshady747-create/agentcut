"""Round 35 (v5.23.0) tests: balanced icon-only card styling in flat_reels.py,
expanded masculine Arabic فعيل adjective agreement in autopilot.py (الجزيء_البسيط),
and critical product review & verdict sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


RIDDLE_SCRIPT = (
    "لغز علمي سريع: ما الشيء الذي يغطي ثلاثة أرباع كوكبنا، لكنه لا يملك لوناً ولا طعماً ولا رائحة؟\n"
    "يتغيّر شكله بين صلب وسائل وبخار، ومع ذلك يبقى الأساس لكل خلية حية على الأرض.\n"
    "هل عرفت الإجابة؟ إنه الماء، الجزيء البسيط الذي صارت الحياة بفضله ممكنة منذ مليارات السنين.\n"
    "من قطرة المطر إلى المحيطات العميقة، يظل الماء أعظم معجزة كيميائية نراها كل يوم."
)

REVIEW_SCRIPT = (
    "شاشة الحبر الإلكتروني تمنح العين راحة ملموسة في القراءة الطويلة، لأنها تعكس الضوء الطبيعي مثل الورق الحقيقي.\n"
    "البطارية القوية تصمد أسابيع كاملة بشحنة واحدة، وتُبعدك تماماً عن إشعارات الهاتف ومشتّتات التصفّح السريع.\n"
    "العيب الواضح يظهر عند فتح ملفات الصور الملونة أو المستندات الكبيرة، إذ تصبح الاستجابة أبطأ من الأجهزة اللوحية.\n"
    "القرار النهائي: إذا كنت تقرأ الكتب النصية يومياً فالجهاز استثمار ممتاز، وإلا فالجهاز اللوحي العادي أنسب لك."
)


class TestV5230IconCardBalanceAdjReview(unittest.TestCase):
    def test_icon_only_card_class_and_css_balance(self):
        spec = director_browser.script_to_spec(REVIEW_SCRIPT)
        timings = [
            {
                "id": sc["id"],
                "start": i * 3.0,
                "end": (i + 1) * 3.0,
                "audio_start": i * 3.0,
                "duration": 3.0,
                "words": [{"word": w, "start": i * 3.0 + j * 0.2, "end": i * 3.0 + (j + 1) * 0.2}
                          for j, w in enumerate(sc["text"].split())],
            }
            for i, sc in enumerate(spec["scenes"])
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn(".art-card.art-card-icon-only", html)
        self.assertIn("width:244px;height:244px", html)
        self.assertIn("transform:scale(1.18)", html)
        self.assertIn('class="art-card art-card-icon-only anim"', html)
        # Ensure cards that DO have body text keep standard .art-card without icon-only class
        body_spec = director_browser.script_to_spec("مقدمة قصيرة.")
        body_spec["scenes"][0]["body"] = "سطر توضيحي مستقل"
        body_html = flat_reels.build_video_html(body_spec, timings[:1], embed_font=False)
        self.assertNotIn('class="art-card art-card-icon-only anim"', body_html)

    def test_masculine_faeil_adjectives_pair_and_eliminate_riddle_singletons(self):
        self.assertTrue(autopilot._is_arabic_adj_agreement("الجزيء", "البسيط"))
        self.assertTrue(autopilot._is_arabic_adj_agreement("الهواء", "النظيف"))
        self.assertTrue(autopilot._is_arabic_adj_agreement("الحل", "القريب"))
        self.assertTrue(autopilot._is_arabic_adj_agreement("الأمر", "العزيز"))
        self.assertTrue(autopilot._is_arabic_adj_agreement("البناء", "المتين"))

        spec = director_browser.script_to_spec(RIDDLE_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("الجزيء_البسيط", tags)
        self.assertIn("قطرة_المطر", tags)
        self.assertIn("المحيطات_العميقة", tags)
        # With >= 3 compounds found, singleton fallback must NOT fire
        for singleton in ("الأساس", "الأرض", "الإجابة"):
            self.assertNotIn(singleton, tags)

    def test_product_review_sample_scenes_icons_and_clean_compound_tags(self):
        spec = director_browser.script_to_spec(REVIEW_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 12, f"Truncated review title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body on review scene: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)
        self.assertIn("eye", icons)
        self.assertIn("battery", icons)
        self.assertIn("book", icons)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t != "طب_ازاي" and t != "فيديو_قصير"]
        self.assertGreaterEqual(len(compounds), 3, f"Expected >=3 compound tags, got {tags!r}")


if __name__ == "__main__":
    unittest.main()
