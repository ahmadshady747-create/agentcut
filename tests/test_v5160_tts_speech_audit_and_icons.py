"""Round 28 (v5.16.0) tests: zero-duration edge-tts fallback through espeak,
loud tts_mode & --require-speech audit in verify_publish_kit, botanical vs cognitive
disambiguation for 'عقل النعناع', Libyan Scene 4/5 icon polish, and Arabic news brief.
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

from agentcut import autopilot, bundle, director_browser, tts


MINT_TUTORIAL_SCRIPT = (
    "ابدأ باختيار أصيص واسع بفتحات تصريف سفلية حتى لا تتعفن الجذور. "
    "املأ الأصيص بتربة خفيفة ممزوجة بالسماد العضوي لضمان التهوية الجيدة. "
    "اغرس عقل النعناع الطازجة على عمق بسيط، ثم اروها بالماء المعتدل دون إغراق. "
    "ضع الأصيص قرب نافذة مشمسة تصلها إضاءة الصباح الهادئة. "
    "قلّم القمم النامية بانتظام ليتفرع النبات بكثافة ويمنحك أوراقاً عطرة طوال الموسم."
)

LIBYAN_DIALECT_SCRIPT = (
    "في الصبح البدري وسط المدينة القديمة في طرابلس، تفتح الدكاكين أبوابها وتفوح ريحة القهوة العربية والشاهي الأخضر في الزقاق. "
    "يجتمع الجيران قدام المحلات يتبادلوا الأخبار والضحكة الصافية قبل ما تبدأ زحمة اليوم. "
    "طاسة الشاهي بالرغوة واللوز المحمص تجمع الناس على طاولة واحدة وتخلي الصباح يبدأ بهدوء وود. "
    "هذي بساطة القعدة الليبية اللي تحافظ على روح الحوش والشارع مهما تغير الوقت."
)

LIBRARY_NEWS_BRIEF = (
    "أعلنت بلدية المدينة اليوم افتتاح ثلاث مكتبات عامة تعمل حتى منتصف الليل لدعم الطلاب والباحثين. "
    "وأوضح البيان أن القاعات الجديدة تضم مساحات قراءة هادئة وغرف عمل جماعي مجانية بالكامل. "
    "كما أشارت الإدارة إلى تزويد الفروع بشبكة ألياف ضوئية سريعة وأجهزة حاسوب حديثة. "
    "ومن المقرر توسيع المبادرة لتشمل أحياء إضافية مع بداية الفصل الدراسي المقبل."
)


class TestV5160TtsSpeechAuditAndIcons(unittest.TestCase):
    def test_verify_publish_kit_reports_tts_mode_and_enforces_require_speech(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Create minimal valid publish kit with offline_fallback tts_mode
            meta_path = os.path.join(tmp, "metadata.json")
            srt_path = os.path.join(tmp, "subtitles.srt")
            mp4_path = os.path.join(tmp, "vertical_9x16.mp4")
            bdl_path = os.path.join(tmp, "project.bundle.zip")
            open(srt_path, "w", encoding="utf-8").write("1\n00:00:00,000 --> 00:00:02,000\nمرحباً\n")
            open(mp4_path, "wb").write(b"fake")
            meta = {
                "tts_mode": "offline_fallback",
                "include_square": False,
                "files": {"vertical_mp4": "vertical_9x16.mp4", "srt": "subtitles.srt"},
            }
            open(meta_path, "w", encoding="utf-8").write(json.dumps(meta))
            open(bdl_path, "wb").write(b"fake")

            with mock.patch.object(bundle, "_probe_mp4_duration", return_value=2.0), \
                 mock.patch.object(bundle, "inspect_project_bundle", return_value=(True, {"file_count": 3, "manifest": {"missing_assets": []}})):
                ok_warn, rep_warn = bundle.verify_publish_kit(tmp, require_speech=False)
                self.assertTrue(ok_warn)
                self.assertEqual(rep_warn["tts_mode"], "offline_fallback")
                self.assertFalse(rep_warn["speech_ok"])
                self.assertTrue(any("offline_fallback" in w for w in rep_warn["warnings"]))

                ok_strict, rep_strict = bundle.verify_publish_kit(tmp, require_speech=True)
                self.assertFalse(ok_strict)
                self.assertFalse(rep_strict["speech_ok"])
                self.assertTrue(any("offline_fallback" in iss for iss in rep_strict["issues"]))

                # Now switch metadata to real espeak_fallback speech -> passes require_speech
                meta["tts_mode"] = "espeak_fallback"
                open(meta_path, "w", encoding="utf-8").write(json.dumps(meta))
                ok_sp, rep_sp = bundle.verify_publish_kit(tmp, require_speech=True)
                self.assertTrue(ok_sp)
                self.assertTrue(rep_sp["speech_ok"])
                self.assertEqual(rep_sp["warnings"], [])

    def test_mint_scene_3_plant_cuttings_never_picks_brain(self):
        spec = director_browser.script_to_spec(MINT_TUTORIAL_SCRIPT)
        cuttings = [sc for sc in spec["scenes"] if "عقل النعناع" in sc["text"]]
        self.assertEqual(len(cuttings), 1)
        self.assertNotEqual(cuttings[0]["icon"], "brain")
        self.assertIn(cuttings[0]["icon"], ("tree", "leaf"))
        # Explicit cognitive text still picks brain
        self.assertEqual(director_browser._pick_icon("الدماغ والعقل البشري يعالجان التفكير", 0, set()), "brain")

    def test_libyan_scene_4_gets_sparkles_and_scene_5_restores_clock(self):
        spec = director_browser.script_to_spec(LIBYAN_DIALECT_SCRIPT)
        self.assertEqual(spec["scenes"][0]["icon"], "sun")
        self.assertEqual(spec["scenes"][1]["icon"], "coffee")
        self.assertEqual(spec["scenes"][2]["icon"], "handshake")
        self.assertEqual(spec["scenes"][3]["icon"], "sparkles")
        self.assertIn(spec["scenes"][4]["icon"], ("clock", "handshake"))

    def test_library_news_brief_builds_clean_scenes_icons_and_tags(self):
        spec = director_browser.script_to_spec(LIBRARY_NEWS_BRIEF)
        self.assertGreaterEqual(len(spec["scenes"]), 4)
        icons = [sc["icon"] for sc in spec["scenes"]]
        self.assertIn("book", icons)
        self.assertIn("network", icons)
        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        self.assertGreaterEqual(len(tags), 5)


if __name__ == "__main__":
    unittest.main()
