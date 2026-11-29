"""Round 59 (v5.47.0) tests: automatic callout pull-quote/golden-rule template activation,
real/cloned-voice preflight.check_audio_dir & doctor_environment(audio_dir=...) hardening,
and Round 59 Rule of Thirds photography composition sample verification.
"""
from __future__ import annotations

import os
import tempfile
import unittest

from agentcut import autopilot, director_browser, flat_reels, preflight


RULE_OF_THIRDS_SCRIPT = (
    "حين تضع موضوع الصورة في منتصف الإطار تماماً يبدو المشهد جامداً وأقلّ جذباً للعين البشرية.\n"
    "تقول القاعدة الذهبية في التصوير: «قسّم الإطار إلى تسعة مربعات متساوية وضع العنصر الأهم على أحد نقاط التقاطع الأربعة».\n"
    "فهذا التوزيع اللامتماثل يخلق توازناً طبيعياً ويقود نظر المشاهد بسلاسة عبر تفاصيل الصورة كلها.\n"
    "ومع الممارسة السريعة ستحوّل شبكة الأثلاث في عدستك إلى عادة بصرية ترفع جودة لقطاتك فوراً."
)


class TestV5470CalloutAudioDirPreflightThirds(unittest.TestCase):
    def test_rule_of_thirds_s2_activates_callout_with_clean_quote_and_author(self):
        spec = director_browser.script_to_spec(RULE_OF_THIRDS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "callout")
        self.assertEqual(
            s2["quote"],
            "قسّم الإطار إلى تسعة مربعات متساوية وضع العنصر الأهم على أحد نقاط التقاطع الأربعة",
        )
        self.assertEqual(s2["author"], "تقول القاعدة الذهبية في التصوير")
        self.assertNotIn("«", s2["quote"])
        self.assertNotIn("»", s2["quote"])

        timings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(scenes)]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="callout-card', html)
        self.assertIn(s2["quote"], html)
        self.assertIn(s2["author"], html)

    def test_preflight_check_audio_dir_and_doctor_wiring(self):
        # 1. Missing directory
        r_no_dir = preflight.check_audio_dir("/nonexistent_agentcut_audio_dir_5470", ["s1", "s2"])
        self.assertFalse(r_no_dir["ok"])
        self.assertEqual(r_no_dir["missing"], ["s1", "s2"])
        self.assertTrue(len(r_no_dir["warnings"]) >= 1)

        with tempfile.TemporaryDirectory() as td:
            # 2. Valid directory with all 4 scenes (.mp3 + .wav mix)
            for sid, ext in (("s1", ".wav"), ("s2", ".mp3"), ("s3", ".mp3"), ("s4", ".wav")):
                with open(os.path.join(td, f"{sid}{ext}"), "wb") as f:
                    f.write(b"RIFFdummydata1234")
            r_ok = preflight.check_audio_dir(td, ["s1", "s2", "s3", "s4"])
            self.assertTrue(r_ok["ok"])
            self.assertEqual(len(r_ok["matched"]), 4)
            self.assertEqual(r_ok["missing"], [])
            self.assertEqual(r_ok["empty"], [])

            # Wired into doctor_environment
            doc_ok = preflight.doctor_environment(audio_dir=td, scene_ids=["s1", "s2", "s3", "s4"])
            self.assertIsNotNone(doc_ok["audio_dir_check"])
            self.assertTrue(doc_ok["audio_dir_check"]["ok"])

            # 3. Missing scene s3
            os.remove(os.path.join(td, "s3.mp3"))
            r_miss = preflight.check_audio_dir(td, ["s1", "s2", "s3", "s4"])
            self.assertFalse(r_miss["ok"])
            self.assertEqual(r_miss["missing"], ["s3"])

            # 4. Empty 0-byte file for s3
            with open(os.path.join(td, "s3.mp3"), "wb") as f:
                pass
            r_empty = preflight.check_audio_dir(td, ["s1", "s2", "s3", "s4"])
            self.assertFalse(r_empty["ok"])
            self.assertEqual(r_empty["empty"], ["s3"])
            self.assertTrue(any("0-byte" in w for w in r_empty["warnings"]))

    def test_rule_of_thirds_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(RULE_OF_THIRDS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 12)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 13)

        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(visible_icons, ["camera", "scale", "network"])
        self.assertEqual(len(set(visible_icons)), 3)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("القاعدة_الذهبية", tags)
        self.assertIn("شبكة_الأثلاث", tags)
        self.assertIn("العين_البشرية", tags)


if __name__ == "__main__":
    unittest.main()
