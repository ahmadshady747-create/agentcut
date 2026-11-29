"""Round 54 (v5.42.0) tests: lead-in narration sync offset for multi-stage templates,
expanded shield ("سلامة") & layers ("طبقة"), singular masculine gender guard in tags
(Water Purification S3 -> layers, S4 -> shield, "قطرة_الماء" instead of "الماء_الصافية"),
automatic colon-aware matrix_2x2 template, and Round 54 Eisenhower Matrix sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


WATER_PURIFICATION_SCRIPT = (
    "قبل أن تصل قطرة الماء الصافية إلى صنبور بيتك تمرّ برحلة تنقية دقيقة داخل محطات المعالجة الحديثة.\n"
    "تتصفّى المياه الخام عبر أربع مراحل: حجز الشوائب الكبيرة بالشبكات، ثم ترسيب الرمال الثقيلة، ثم الترشيح بالرمل والفحم، ثم التعقيم النهائي.\n"
    "وتتكفّل طبقة الفحم النشط بامتصاص الروائح والمواد العضوية الدقيقة التي تعبر المرشحات التقليدية بسهولة.\n"
    "وبفضل هذا القمع التدريجي تخرج المياه مطابقةً لمعايير السلامة وجاهزةً للشرب اليومي بثقة."
)

EISENHOWER_MATRIX_SCRIPT = (
    "حين تتراكم المهام اليومية فوق مكتبك لا تكفي قائمة طويلة لتحديد ما يستحق وقتك أولاً.\n"
    "تصنّف مصفوفة الأولويات أعمالك في أربع خانات: عاجل ومهم نفّذه فوراً، مهم وغير عاجل خطّط له، عاجل وغير مهم فوّضه، وغير مهم اتركه.\n"
    "بهذه القسمة الرباعية ينتقل تركيزك من إطفاء الحرائق المستمر إلى بناء المشاريع العميقة التي تصنع فارقاً حقيقياً.\n"
    "وفي نهاية الأسبوع ستكتشف أن إنجازك تضاعف ليس لأنك عملت ساعات أطول، بل لأنك اخترت المعركة الصحيحة."
)


class TestV5420FunnelSyncShieldMatrixEisenhower(unittest.TestCase):
    def test_water_purification_sync_icons_and_masculine_singular_tag_guard(self):
        spec = director_browser.script_to_spec(WATER_PURIFICATION_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "droplet")
        self.assertEqual(scenes[2]["icon"], "layers")
        self.assertEqual(scenes[3]["icon"], "shield")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("الماء_الصافية", tags)
        self.assertIn("قطرة_الماء", tags)
        # Broken-plural feminine adjective agreement still preserved
        self.assertIn("المواد_العضوية", tags)
        self.assertIn("المرشحات_التقليدية", tags)

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn("_leadSels", html)
        self.assertIn("data-lead-ratio=", html)

    def test_eisenhower_matrix_s2_activates_matrix_2x2_with_four_clean_quadrants(self):
        spec = director_browser.script_to_spec(EISENHOWER_MATRIX_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "matrix_2x2")
        self.assertEqual(s2["title"], "تصنّف مصفوفة الأولويات أعمالك في أربع خانات")

        quads = s2.get("quadrants") or []
        self.assertEqual(len(quads), 4)
        self.assertEqual([q["tag"] for q in quads], ["خانة 1", "خانة 2", "خانة 3", "خانة 4"])
        self.assertEqual(
            [q["title"] for q in quads],
            [
                "عاجل ومهم نفّذه فوراً",
                "مهم وغير عاجل خطّط له",
                "عاجل وغير مهم فوّضه",
                "غير مهم اتركه",
            ],
        )

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="matrix-grid">', html)
        for q in quads:
            self.assertIn(q["title"], html)

    def test_eisenhower_matrix_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(EISENHOWER_MATRIX_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 13)

        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(len(set(visible_icons)), 3, f"Expected 3 distinct visible icons, got {visible_icons!r}")

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("المهام_اليومية", tags)
        self.assertIn("مصفوفة_الأولويات", tags)
        self.assertIn("المشاريع_العميقة", tags)


if __name__ == "__main__":
    unittest.main()
