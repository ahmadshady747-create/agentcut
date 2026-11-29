"""Round 14 (AgentCut v5.2.0) verification tests:
- True LTR CSS direction: body.lang-en{direction:ltr} + native LTR timeline/BA CSS
- Hyphen-safe _short_title preserving intra-word hyphens and ASCII '?'
- Refined English tags (zero pronouns/prepositions/verbs/-ing participles) & Arabic tags (zero generic standalone adjectives/singleton padding)
"""
from __future__ import annotations

import unittest

import agentcut
from agentcut.autopilot import _extract_clean_arabic_tags, _extract_clean_english_tags
from agentcut.director_browser import _short_title, script_to_spec
from agentcut.flat_reels import build_video_html


class TestV520TrueLTRAndHyphenTitles(unittest.TestCase):
    def test_english_html_emits_body_lang_en_direction_ltr_and_ltr_timeline(self) -> None:
        spec = script_to_spec(
            "How do self-driving cars navigate foggy highways?\n\n"
            "Radar sensors cut visibility loss from 90% in dense fog to 10% on digital maps.\n\n"
            "Early prototypes rolled out in 2005 and by 2024 autonomous fleets served major cities.\n\n"
            "Sensor fusion keeps passengers safe."
        )
        timings = [{"id": sc["id"], "start": i * 3.0, "duration": 3.0, "words": []} for i, sc in enumerate(spec["scenes"])]
        html = build_video_html(spec, timings, embed_font=False)
        self.assertIn('<html dir="ltr" lang="en">', html)
        self.assertIn("body.lang-en{direction:ltr}", html)
        self.assertIn(".lang-en .tl-spine{right:auto;left:18px}", html)
        self.assertIn('class="fmt-vertical lang-en"', html)

    def test_short_title_preserves_hyphenated_words_and_ascii_question_mark(self) -> None:
        self.assertEqual(
            _short_title("How do noise-canceling headphones silence a loud cabin?"),
            "How do noise-canceling headphones silence a loud cabin?",
        )
        self.assertEqual(
            _short_title("How do self-driving cars navigate foggy highways?"),
            "How do self-driving cars navigate foggy highways?",
        )
        # Spaced dash still splits clauses properly
        self.assertEqual(
            _short_title("Active sonar maps the ocean - even in pitch dark"),
            "Active sonar maps the ocean",
        )


class TestV520RefinedBilingualTags(unittest.TestCase):
    def test_english_tags_block_verbs_pronouns_prepositions_and_ing(self) -> None:
        hp = (
            "How do noise-canceling headphones silence a loud cabin?\n\n"
            "Tiny microphones invert sound waves, dropping cabin noise from 85% around you to 15% inside your ears.\n\n"
            "Aviation headsets debuted in 1989 and by 2024 pocket earbuds mastered active cancellation.\n\n"
            "Pure acoustic physics turns chaos into calm."
        )
        spec = script_to_spec(hp)
        self.assertEqual(spec["scenes"][0]["title"], "How do noise-canceling headphones silence a loud cabin?")
        tags = _extract_clean_english_tags(spec)
        for good in ("Noise-canceling_Headphones", "Sound_Waves", "Cabin_Noise", "Aviation_Headsets", "Pocket_Earbuds", "Active_Cancellation", "Acoustic_Physics"):
            self.assertIn(good, tags)
        for bad in ("Invert_Sound", "Dropping_Cabin", "Around_You", "Inside_Your"):
            self.assertNotIn(bad, tags)

    def test_arabic_honeycomb_tags_eliminate_singleton_padding_and_generic_adjs(self) -> None:
        hc = (
            "لماذا يبني النحل خلاياه الشمعية بشكل سداسي منتظم بكل دقة؟\n\n"
            "يختار النحل الشكل السداسي لتخزين أكبر كمية رحيق بدل المربعات الواسعة.\n\n"
            "وهكذا توفر الخلية الهندسية المدهشة كمية الشمع الثمينة دون فراغات ضائعة."
        )
        tags = _extract_clean_arabic_tags(script_to_spec(hc))
        self.assertIn("الشكل_السداسي", tags)
        self.assertIn("الخلية_الهندسية", tags)
        for bad in ("النحل_الشكل", "النحل", "المدهشة", "الثمينة", "الشكل", "السداسي"):
            self.assertNotIn(bad, tags)

    def test_version_is_520(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (5, 2))


if __name__ == "__main__":
    unittest.main()
