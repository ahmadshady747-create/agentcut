"""Round 32 (v5.20.0) tests: moon icon for dim light/night with sun guard, stomach icon
for digestion scenes, and Arabic poetry couplet preservation (صدر — عجز) across
_split_script_segments, _short_title, and diacritic-normalized icon matching.
"""
from __future__ import annotations

import unittest

from agentcut import director_browser


MYTH_VS_REALITY_SCRIPT = (
    "يعتقد كثيرون أن القراءة في الإضاءة الخافتة تُتلف البصر بشكل دائم، لكن أطباء العيون يؤكدون أنها تسبب إجهاداً مؤقتاً فقط. "
    "كما يشيع أن شرب الماء البارد يوقف الهضم فوراً، والحقيقة أن المعدة تُعدّل حرارته خلال لحظات. "
    "الأهم لوقاية العين وتنشيط التركيز هو أخذ فترات راحة منتظمة وإبعاد الشاشة قليلاً."
)

ARABIC_POEM_SCRIPT = (
    "يا سائرَ الدربِ الطويلِ على مهل — لا يبلغُ القمَمَ العواليَ من عَجِل\n"
    "إنّ السفينَ إذا استقامَ شراعُهُ — شقّ العُبابَ ولو تعاظمَ ما نَزَل\n"
    "والليلُ مهما طالَ فيهِ سكونُهُ — يطويهِ فجرٌ بالضياءِ وبالأمل\n"
    "فاصبرْ على تعبِ المسيرِ فإنّما — يعلو البناءُ إذا تآزرَ بالعمل"
)


class TestV5200MoonStomachPoetry(unittest.TestCase):
    def test_myths_scene1_gets_moon_and_scene4_gets_stomach(self):
        spec = director_browser.script_to_spec(MYTH_VS_REALITY_SCRIPT)
        self.assertEqual(spec["scenes"][0]["icon"], "moon")
        self.assertEqual(spec["scenes"][3]["icon"], "stomach")
        # Bright morning sun still maps to sun
        self.assertEqual(
            director_browser._pick_icon("إضاءة الصباح المشمسة الدافئة", 0, set()),
            "sun",
        )

    def test_arabic_poem_preserves_each_couplet_as_one_scene_with_intact_hemistich_title(self):
        spec = director_browser.script_to_spec(ARABIC_POEM_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertIn("—", sc["title"], f"Second hemistich was cut from title: {sc['title']!r}")
            self.assertEqual(sc["title"], sc["text"])
        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(icons[1], "wave")
        self.assertIn(icons[2], ("moon", "sun"))


if __name__ == "__main__":
    unittest.main()
