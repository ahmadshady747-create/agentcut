"""Round 36 (v5.24.0) tests: natural Moon vs. satellite icon disambiguation,
counterfactual Form VIII & Form V Arabic past-tense verb filtering in tags,
and full Arabic titles on single-percentage statistic scenes ("What If?" sample).
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


WHATIF_MOON_SCRIPT = (
    "ماذا لو اختفى القمر فجأة هذه الليلة من سماء الأرض؟\n"
    "ستنخفض حركة المد والجزر في المحيطات بنسبة 70% تقريباً، فتتغيّر التيارات البحرية الساحلية بشكل حاد.\n"
    "ومع مرور الزمن سيميل محور الأرض بلا توازن، فتتحوّل الفصول الأربعة إلى طقس قاسٍ ومتقلب.\n"
    "القمر ليس مجرد منظر ليلي هادئ، بل هو المرساة الصامتة التي تحفظ استقرار مناخ كوكبنا."
)


class TestV5240WhatIfMoonPastVerbsStatTitles(unittest.TestCase):
    def test_natural_moon_picks_moon_while_artificial_satellite_picks_satellite(self):
        natural_icon = director_browser._pick_icon("ماذا لو اختفى القمر فجأة هذه الليلة من سماء الأرض؟", 0, set())
        self.assertEqual(natural_icon, "moon")

        sat_icon = director_browser._pick_icon("الأقمار الصناعية تدور حول الأرض لنقل إشارات الاتصالات.", 0, set())
        self.assertEqual(sat_icon, "satellite")

    def test_counterfactual_form_viii_and_v_past_verbs_filtered_from_tags(self):
        for verb in ("اختفى", "اختفت", "انخفض", "انخفضت", "اضطرب", "اضطربت", "توقف", "توقفت", "تغير", "تغيرت", "تقلبت"):
            self.assertTrue(autopilot._is_arabic_verb(verb), f"Expected {verb!r} to be filtered as past verb")
        # Masdar ending in اء must remain a noun (not treated as a past verb)
        self.assertFalse(autopilot._is_arabic_past_verb("اختفاء"))

        spec = director_browser.script_to_spec(WHATIF_MOON_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("اختفى_القمر", tags)
        self.assertNotIn("توقف_المد", tags)
        self.assertNotIn("تتغير_التيارات", tags)
        # Verify synthetic counterfactual "لو توقف المد..." also stays clean
        synth_spec = director_browser.script_to_spec("لو توقف المد والجزر فجأة وتغيرت التيارات البحرية في المحيطات.")
        synth_tags = autopilot._extract_clean_arabic_tags(synth_spec, max_tags=12)
        self.assertNotIn("توقف_المد", synth_tags)
        self.assertNotIn("تغيرت_التيارات", synth_tags)

    def test_whatif_sample_single_percentage_stat_scene_keeps_full_title_and_moon_icon(self):
        spec = director_browser.script_to_spec(WHATIF_MOON_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "moon")

        # Scene 2 has a single percentage (70%): title must stay complete across comma (not cut to 9 words)
        s2 = scenes[1]
        self.assertIn("70%", s2["title"])
        self.assertIn("التيارات البحرية الساحلية بشكل حاد", s2["title"])
        self.assertGreaterEqual(len(s2["title"].split()), 13, f"Truncated single-pct stat title: {s2['title']!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)


if __name__ == "__main__":
    unittest.main()
