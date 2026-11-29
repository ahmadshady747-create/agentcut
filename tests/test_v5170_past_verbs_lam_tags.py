"""Round 29 (v5.17.0) tests: Arabic past-tense verb filtering in tags, triliteral
لـ masdar stripping (لدعم_الطلاب -> دعم_الطلاب), verify_publish_kit handling of
legacy tts_mode='unknown' kits under --require-speech, and literary quote reflection.
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

from agentcut import autopilot, bundle, director_browser


LIBRARY_NEWS_BRIEF = (
    "أعلنت بلدية المدينة اليوم افتتاح ثلاث مكتبات عامة تعمل حتى منتصف الليل لدعم الطلاب والباحثين. "
    "وأوضح البيان أن القاعات الجديدة تضم مساحات قراءة هادئة وغرف عمل جماعي مجانية بالكامل. "
    "كما أشارت الإدارة إلى تزويد الفروع بشبكة ألياف ضوئية سريعة وأجهزة حاسوب حديثة. "
    "ومن المقرر توسيع المبادرة لتشمل أحياء إضافية مع بداية الفصل الدراسي المقبل."
)

LITERARY_QUOTE_SCRIPT = (
    "ليس كل صمت فراغاً، ففي الهدوء تنضج الأفكار الكبيرة قبل أن تولد الكلمات. "
    "قد يبدو الطريق الطويل بطيئاً في أوله، لكن الخطوات الثابتة تصنع أثراً لا يمحوه الزمن. "
    "من يزرع بذرة الصبر في يومه يحصد طمأنينة القلب في غده. "
    "الحكمة الحقيقية أن تعرف متى تتكلم بوضوح، ومتى تترك للأيام أن تجيب عنك."
)


class TestV5170PastVerbsLamTags(unittest.TestCase):
    def test_news_brief_filters_past_verbs_and_strips_lam_before_triliteral_masdar(self):
        spec = director_browser.script_to_spec(LIBRARY_NEWS_BRIEF)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertNotIn("وأوضح_البيان", tags)
        self.assertNotIn("أشارت_الإدارة", tags)
        self.assertNotIn("لدعم_الطلاب", tags)
        self.assertIn("دعم_الطلاب", tags)
        self.assertIn("بلدية_المدينة", tags)
        self.assertTrue(autopilot._is_arabic_verb("وأوضح"))
        self.assertTrue(autopilot._is_arabic_verb("أشارت"))
        self.assertTrue(autopilot._is_arabic_verb("أعلنت"))
        self.assertTrue(autopilot._is_arabic_verb("فأضافت"))
        self.assertFalse(autopilot._is_arabic_verb("أوقات"))

    def test_verify_publish_kit_legacy_unknown_tts_mode_warns_by_default_and_fails_with_require_speech(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta_path = os.path.join(tmp, "metadata.json")
            srt_path = os.path.join(tmp, "subtitles.srt")
            mp4_path = os.path.join(tmp, "vertical_9x16.mp4")
            bdl_path = os.path.join(tmp, "project.bundle.zip")
            open(srt_path, "w", encoding="utf-8").write("1\n00:00:00,000 --> 00:00:02,000\nحكمة\n")
            open(mp4_path, "wb").write(b"fake")
            # Legacy metadata without tts_mode key
            meta = {
                "include_square": False,
                "files": {"vertical_mp4": "vertical_9x16.mp4", "srt": "subtitles.srt"},
            }
            open(meta_path, "w", encoding="utf-8").write(json.dumps(meta))
            open(bdl_path, "wb").write(b"fake")

            with mock.patch.object(bundle, "_probe_mp4_duration", return_value=2.0), \
                 mock.patch.object(bundle, "inspect_project_bundle", return_value=(True, {"file_count": 3, "manifest": {"missing_assets": []}})):
                ok_def, rep_def = bundle.verify_publish_kit(tmp, require_speech=False)
                self.assertTrue(ok_def)
                self.assertEqual(rep_def["tts_mode"], "unknown")
                self.assertFalse(rep_def["speech_ok"])
                self.assertTrue(any("legacy kit" in w for w in rep_def["warnings"]))

                ok_req, rep_req = bundle.verify_publish_kit(tmp, require_speech=True)
                self.assertFalse(ok_req)
                self.assertFalse(rep_req["speech_ok"])
                self.assertTrue(any("legacy kit" in iss for iss in rep_req["issues"]))

    def test_literary_quote_reflection_builds_clean_scenes_and_noun_tags(self):
        spec = director_browser.script_to_spec(LITERARY_QUOTE_SCRIPT)
        self.assertGreaterEqual(len(spec["scenes"]), 4)
        for sc in spec["scenes"]:
            self.assertNotEqual(sc["type"], "statistic")
            self.assertNotEqual(sc["type"], "timeline")
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        for tag in tags:
            for part in tag.split("_"):
                self.assertFalse(autopilot._is_arabic_verb(part), f"Verb leaked in {tag!r}: {tags}")


if __name__ == "__main__":
    unittest.main()
