"""Round 53 (v5.41.0) tests: 3-letter stem leading و/ف tag stripping with root-و/ف protection
(Phishing Audit "واسم_النطاق" -> "اسم_النطاق"), automatic colon-aware funnel template activation
with zero fabricated percentages, and Round 53 Water Purification funnel sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


PHISHING_AUDIT_SCRIPT = (
    "تصل ملايين رسائل التصيّد الإلكتروني يومياً متخفّيةً بشعارات بنوك وشركات معروفة لسرقة بيانات الدخول.\n"
    "قبل النقر على أي رابط مريب افحص ثلاث علامات: عنوان المرسل الحقيقي، وصيغة الاستعجال المفتعلة، واسم النطاق في الرابط.\n"
    "فتلك الإشارات الصغيرة تكشف التزوير فوراً وتحمي حساباتك البنكية وبريدك الشخصي من الاختراق.\n"
    "وتذكّر دائماً أن التحقق الهادئ لثوانٍ قليلة يوفّر عليك أسابيع من استعادة الحسابات وحماية الخصوصية."
)

WATER_PURIFICATION_SCRIPT = (
    "قبل أن تصل قطرة الماء الصافية إلى صنبور بيتك تمرّ برحلة تنقية دقيقة داخل محطات المعالجة الحديثة.\n"
    "تتصفّى المياه الخام عبر أربع مراحل: حجز الشوائب الكبيرة بالشبكات، ثم ترسيب الرمال الثقيلة، ثم الترشيح بالرمل والفحم، ثم التعقيم النهائي.\n"
    "وتتكفّل طبقة الفحم النشط بامتصاص الروائح والمواد العضوية الدقيقة التي تعبر المرشحات التقليدية بسهولة.\n"
    "وبفضل هذا القمع التدريجي تخرج المياه مطابقةً لمعايير السلامة وجاهزةً للشرب اليومي بثقة."
)


class TestV5410WawTriTagsFunnelWater(unittest.TestCase):
    def test_phishing_tags_strip_leading_waw_to_ism_al_nitaq_and_protect_roots(self):
        spec = director_browser.script_to_spec(PHISHING_AUDIT_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("اسم_النطاق", tags)
        self.assertNotIn("واسم_النطاق", tags)

        # Genuine root-و/ف nouns must NOT be stripped
        root_spec = director_browser.script_to_spec(
            "تتغيّر قيمة وقت الوصول ووزن الحزمة وفحص الجودة حسب المسافة."
        )
        root_tags = autopilot._extract_clean_arabic_tags(root_spec, max_tags=12)
        self.assertNotIn("قت_الوصول", root_tags)
        self.assertNotIn("زن_الحزمة", root_tags)
        self.assertNotIn("حص_الجودة", root_tags)

    def test_water_purification_s2_activates_funnel_with_four_stages_and_no_fake_pct(self):
        spec = director_browser.script_to_spec(WATER_PURIFICATION_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "funnel")
        self.assertEqual(s2["title"], "تتصفّى المياه الخام عبر أربع مراحل")

        stages = s2.get("stages") or []
        self.assertEqual(len(stages), 4)
        self.assertEqual(
            [st["label"] for st in stages],
            [
                "حجز الشوائب الكبيرة بالشبكات",
                "ترسيب الرمال الثقيلة",
                "الترشيح بالرمل والفحم",
                "التعقيم النهائي",
            ],
        )
        self.assertTrue(all(st.get("value") == "" for st in stages))

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="funnel-stack">', html)
        self.assertNotIn('<span class="funnel-val">', html)
        for st in stages:
            self.assertIn(st["label"], html)

    def test_water_purification_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(WATER_PURIFICATION_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 12)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 12)

        self.assertEqual(scenes[0]["icon"], "droplet")
        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(len(set(visible_icons)), 3, f"Expected 3 distinct visible icons, got {visible_icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 6, f"Expected >=6 compound tags, got {tags!r}")
        self.assertIn("قطرة_الماء", tags)
        self.assertIn("التعقيم_النهائي", tags)
        self.assertIn("معايير_السلامة", tags)


if __name__ == "__main__":
    unittest.main()
