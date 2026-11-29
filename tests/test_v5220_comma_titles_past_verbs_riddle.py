"""Round 34 (v5.22.0) tests: comma-safe full Arabic titles & non-truncated card bodies,
expanded Arabic past-tense verb filtering (كان sisters / hollow verbs),
default speaker-prefix stripping from dialogue TTS/captions (kept in titles),
and interactive science riddle & reveal scene/icon/tag verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser


DIALOGUE_SCRIPT = (
    "التلميذ: لماذا نحفظ الأساسيات ما دامت الإجابات كلها على الهاتف؟\n"
    "المعلم: الهاتف يعطيك المعلومة، لكن عقلك وحده يربطها ويصنع منها فكرة جديدة.\n"
    "التلميذ: وهل القراءة البطيئة ما زالت مفيدة في زمن السرعة؟\n"
    "المعلم: نعم، لأن الفهم العميق يحتاج وقتاً هادئاً لا تختصره الشاشات السريعة."
)

RIDDLE_SCRIPT = (
    "لغز علمي سريع: ما الشيء الذي يغطي ثلاثة أرباع كوكبنا، لكنه لا يملك لوناً ولا طعماً ولا رائحة؟\n"
    "يتغيّر شكله بين صلب وسائل وبخار، ومع ذلك يبقى الأساس لكل خلية حية على الأرض.\n"
    "هل عرفت الإجابة؟ إنه الماء، الجزيء البسيط الذي صارت الحياة بفضله ممكنة منذ مليارات السنين.\n"
    "من قطرة المطر إلى المحيطات العميقة، يظل الماء أعظم معجزة كيميائية نراها كل يوم."
)


class TestV5220CommaTitlesPastVerbsRiddle(unittest.TestCase):
    def test_dialogue_full_title_across_comma_no_truncated_body_and_speaker_stripped_from_spoken_text(self):
        spec = director_browser.script_to_spec(DIALOGUE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)

        # Scene 2 must preserve the full adversative clause across the Arabic comma
        s2 = scenes[1]
        self.assertIn("لكن عقلك وحده يربطها ويصنع منها فكرة جديدة", s2["title"])
        self.assertTrue(s2["title"].startswith("المعلم:"))
        self.assertFalse(s2.get("body"), f"Unexpected duplicate/truncated body on S2: {s2.get('body')!r}")

        # Scene 4 must not carry a truncated duplicate body under the icon
        s4 = scenes[3]
        self.assertIn("الشاشات السريعة", s4["title"])
        self.assertFalse(s4.get("body"), f"Unexpected truncated body on S4: {s4.get('body')!r}")

        # Default behavior: speaker prefixes stay in titles, stripped from spoken text (TTS + captions)
        for sc in scenes:
            self.assertTrue(sc["title"].startswith(("التلميذ:", "المعلم:")), sc["title"])
            self.assertFalse(
                sc["text"].startswith(("التلميذ:", "المعلم:")),
                f"Speaker prefix leaked into spoken text: {sc['text']!r}",
            )

    def test_hollow_and_kana_sister_past_verbs_filtered_from_tags(self):
        for verb in ("دامت", "صارت", "كانت", "زالت", "باتت", "ظلت", "بقيت", "عادت", "عرفت"):
            self.assertTrue(autopilot._is_arabic_verb(verb), f"Expected {verb!r} to be filtered as verb")

        dlg_spec = director_browser.script_to_spec(DIALOGUE_SCRIPT)
        dlg_tags = autopilot._extract_clean_arabic_tags(dlg_spec, max_tags=12)
        self.assertNotIn("دامت_الإجابات", dlg_tags)
        self.assertNotIn("زالت_مفيدة", dlg_tags)
        self.assertIn("القراءة_البطيئة", dlg_tags)
        self.assertIn("الفهم_العميق", dlg_tags)

    def test_riddle_script_keeps_four_full_comma_scenes_topical_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(RIDDLE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)

        # Full titles across commas and colons without truncation
        self.assertIn("لكنه لا يملك لوناً ولا طعماً ولا رائحة؟", scenes[0]["title"])
        self.assertIn("ومع ذلك يبقى الأساس لكل خلية حية على الأرض", scenes[1]["title"])
        self.assertIn("إنه الماء، الجزيء البسيط", scenes[2]["title"])
        self.assertIn("يظل الماء أعظم معجزة كيميائية نراها كل يوم", scenes[3]["title"])

        # Non-dialogue colon heading ("لغز علمي سريع:") must NOT be stripped from spoken text
        self.assertTrue(scenes[0]["text"].startswith("لغز علمي سريع:"))

        # Distinct topical icons
        icons = [sc["icon"] for sc in scenes]
        visible_icons = [sc["icon"] for sc in scenes if sc["type"] != "callout"]
        self.assertEqual(len(set(visible_icons)), len(visible_icons))
        self.assertIn("droplet", icons)

        # Clean tags without past-tense verb leaks
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("صارت_الحياة", tags)
        self.assertNotIn("عرفت_الإجابة", tags)


if __name__ == "__main__":
    unittest.main()
