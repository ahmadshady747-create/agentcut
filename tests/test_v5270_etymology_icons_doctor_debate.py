"""Round 39 (v5.27.0) tests: expanded book/scroll/globe keywords for etymology & history,
proactive offline-speech warning in agentcut doctor when espeak-ng is missing,
and two-sided mini-debate (remote vs. office work) sample verification.
"""
from __future__ import annotations

import unittest
from unittest import mock

from agentcut import autopilot, director_browser, preflight


ETYMOLOGY_SCRIPT = (
    "أصل كلمة «صفر» في الإنجليزية والفرنسية يعود مباشرة إلى الكلمة العربية «صِفر» التي تعني الفراغ التام في الحساب.\n"
    "حين انتقلت الأرقام العربية إلى أوروبا في العصور الوسطى، تُرجم اللفظ إلى اللاتينية «زيفيروم» ثم اختُصر لاحقاً إلى «زيرو».\n"
    "ورغم أن الصفر يمثّل اللاشيء ظاهرياً، فإنه يستخدم اليوم لبناء النظام الثنائي الذي يشغّل كل الحواسيب والشبكات الحديثة.\n"
    "وهكذا تحوّلت كلمة عربية قصيرة من أربعة أحرف إلى حجر الأساس الصامت في لغة البرمجة والاقتصاد الرقمي العالمي."
)

DEBATE_SCRIPT = (
    "هل العمل عن بُعد هو مستقبل الوظائف فعلاً، أم أن المكتب الحضوري لا يزال ضرورة مهنية لا غنى عنها؟\n"
    "أنصار العمل عن بُعد يرون أنه يوفّر ساعات المواصلات المرهقة، ويرفع التركيز الفردي ويمنح الموظف مرونة حقيقية مع أسرته.\n"
    "في المقابل يحذّر مؤيدو العمل المكتبي من ضعف الانتماء المؤسسي وتباطؤ التعلّم السريع الذي يولد من الاحتكاك اليومي المباشر.\n"
    "وبين الرأيين تتجه الشركات الناجحة اليوم إلى النموذج الهجين الذي يجمع هدوء البيت مع حيوية اللقاء الأسبوعي في المكتب."
)


class TestV5270EtymologyIconsDoctorDebate(unittest.TestCase):
    def test_etymology_regression_uses_book_and_scroll_or_globe_instead_of_bulb_sparkles(self):
        spec = director_browser.script_to_spec(ETYMOLOGY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "book")
        self.assertIn(scenes[1]["icon"], ("scroll", "globe"))
        self.assertNotIn(scenes[0]["icon"], ("bulb", "sparkles"))
        self.assertNotIn(scenes[1]["icon"], ("bulb", "sparkles"))

    def test_doctor_emits_proactive_speech_warning_when_offline_speech_missing(self):
        # Case 1: espeak-ng missing -> proactive warning & install hint emitted
        with mock.patch("shutil.which", return_value=None):
            res = preflight.doctor_environment(probe_browser=False)
        tts_info = res["tts_providers"]
        self.assertFalse(tts_info["offline_speech_ready"])
        self.assertTrue(tts_info["speech_warning"])
        self.assertIn("sine", tts_info["speech_warning"].lower())
        self.assertTrue(tts_info["speech_install_hint"])
        self.assertIn("espeak-ng", tts_info["speech_install_hint"])
        self.assertTrue(res["warnings"])

        # Case 2: espeak-ng present -> no speech warning
        def _fake_which(name: str):
            return "/usr/bin/espeak-ng" if name == "espeak-ng" else None

        with mock.patch("shutil.which", side_effect=_fake_which):
            res_ok = preflight.doctor_environment(probe_browser=False)
        self.assertTrue(res_ok["tts_providers"]["offline_speech_ready"])
        self.assertIsNone(res_ok["tts_providers"]["speech_warning"])
        self.assertEqual(res_ok["warnings"], [])

    def test_mini_debate_sample_scenes_full_titles_unique_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(DEBATE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 16, f"Truncated debate title: {sc['title']!r}")
            self.assertFalse(sc.get("body"), f"Unexpected duplicate body: {sc.get('body')!r}")

        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("التركيز_الفردي", tags)
        self.assertIn("النموذج_الهجين", tags)


if __name__ == "__main__":
    unittest.main()
