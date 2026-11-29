"""Round 33 (v5.21.0) tests: non-spoken separator filtering in karaoke captions,
masculine generic adjective exclusion + الدرب_الطويل compound pairing in poem tags,
and two-speaker dialogue turn splitting with intact titles.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, captions, director_browser, tts


ARABIC_POEM_SCRIPT = (
    "يا سائرَ الدربِ الطويلِ على مهل — لا يبلغُ القمَمَ العواليَ من عَجِل\n"
    "إنّ السفينَ إذا استقامَ شراعُهُ — شقّ العُبابَ ولو تعاظمَ ما نَزَل\n"
    "والليلُ مهما طالَ فيهِ سكونُهُ — يطويهِ فجرٌ بالضياءِ وبالأمل\n"
    "فاصبرْ على تعبِ المسيرِ فإنّما — يعلو البناءُ إذا تآزرَ بالعمل"
)

DIALOGUE_SCRIPT = (
    "التلميذ: لماذا نحفظ الأساسيات ما دامت الإجابات كلها على الهاتف؟\n"
    "المعلم: الهاتف يعطيك المعلومة، لكن عقلك وحده يربطها ويصنع منها فكرة جديدة.\n"
    "التلميذ: وهل القراءة البطيئة ما زالت مفيدة في زمن السرعة؟\n"
    "المعلم: نعم، لأن الفهم العميق يحتاج وقتاً هادئاً لا تختصره الشاشات السريعة."
)


class TestV5210CaptionsPunctDialogueTags(unittest.TestCase):
    def test_non_spoken_separators_stripped_from_weighted_timings_and_caption_chunks(self):
        line = "والليلُ مهما طالَ فيهِ سكونُهُ — يطويهِ فجرٌ بالضياءِ وبالأمل"
        timings = tts.estimate_weighted_word_timings(line, duration=4.0)
        words = [w["word"] for w in timings]
        self.assertNotIn("—", words)
        self.assertNotIn("–", words)
        # Also verify balance_caption_chunks strips standalone punctuation even if injected
        injected = [
            {"word": "سكونه", "start": 0.0, "end": 0.5},
            {"word": "—", "start": 0.5, "end": 0.7},
            {"word": "يطويه", "start": 0.7, "end": 1.2},
            {"word": "|", "start": 1.2, "end": 1.3},
            {"word": "فجر", "start": 1.3, "end": 1.8},
        ]
        chunks = captions.balance_caption_chunks(injected)
        flat = [w["word"] for ch in chunks for w in ch]
        self.assertEqual(flat, ["سكونه", "يطويه", "فجر"])

    def test_poem_tags_pair_aldarb_altaweel_and_block_masculine_adj_singletons(self):
        spec = director_browser.script_to_spec(ARABIC_POEM_SCRIPT)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertIn("الدرب_الطويل", tags)
        self.assertNotIn("الطويل", tags)
        self.assertNotIn("الدرب", tags)

    def test_dialogue_keeps_each_speaker_turn_independent_with_full_title(self):
        spec = director_browser.script_to_spec(DIALOGUE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            # Title must not stop at bare speaker label ("التلميذ:" or "المعلم:")
            self.assertGreaterEqual(len(sc["title"].split()), 4, f"Truncated dialogue title: {sc['title']!r}")
            self.assertTrue(
                sc["title"].startswith(("التلميذ:", "المعلم:")),
                f"Expected speaker prefix in title: {sc['title']!r}",
            )
        icons = [sc["icon"] for sc in scenes]
        self.assertIn("smartphone", icons)
        self.assertIn("brain", icons)
        self.assertIn("clock", icons)


if __name__ == "__main__":
    unittest.main()
