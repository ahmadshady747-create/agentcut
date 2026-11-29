"""Round 58 (v5.46.0) tests: expanded compass with navigation terms & narrowed "قمرة" in camera
(Bird Migration S4 -> compass instead of camera), automatic colon-aware process template
with .step lead-in sync, and Round 58 First-Aid Protocol sample verification.
"""
from __future__ import annotations

import re
import unittest

from agentcut import autopilot, director_browser, flat_reels


BIRD_COMPASS_SCRIPT = (
    "تقطع الطيور المهاجرة آلاف الكيلومترات فوق البحار المفتوحة ليلاً دون خرائط أو أقمار صناعية ومع ذلك لا تضلّ طريقها.\n"
    "ترتكز هذه البوصلة الحيوية على ثلاث ركائز: بروتينات حساسة للضوء في شبكية العين، واستشعار ميل المجال المغناطيسي، وذاكرة بصرية للمعالم الساحلية.\n"
    "بفضل هذا التكامل الدقيق ترى الطيور خطوط المجال المغناطيسي كأنها خريطة مضيئة مرسومة فوق الأفق مباشرة.\n"
    "وهكذا تكشف الطبيعة أن أدقّ أجهزة الملاحة على الكوكب ليست في قمرة الطائرة، بل داخل عين طائر صغير."
)

FIRST_AID_SCRIPT = (
    "عند التعرّض لحرق منزلي بسيط يقع كثيرون في خطأ وضع الثلج أو معجون الأسنان مما يزيد تلف الجلد.\n"
    "يتّبع الإسعاف الأولي الصحيح ثلاث خطوات: تبريد الموضع بماء جارٍ فاتر عشر دقائق، ثم نزع الخواتم والساعة بلطف، ثم تغطيته بضماد طبي معقّم.\n"
    "فالتبريد التدريجي بالماء يسحب الحرارة الكامنة من الأنسجة العميقة ويخفّف الألم والتورّم خلال دقائق قليلة.\n"
    "وبهذا البروتوكول الهادئ تحمي الجلد من الالتهاب وتسرّع الشفاء دون مضاعفات غير ضرورية."
)


class TestV5460CompassProcessFirstAid(unittest.TestCase):
    def test_bird_compass_s4_picks_compass_instead_of_camera(self):
        spec = director_browser.script_to_spec(BIRD_COMPASS_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[3]["icon"], "compass")
        self.assertNotEqual(scenes[3]["icon"], "camera")
        icons = [sc["icon"] for sc in scenes]
        self.assertEqual(len(set(icons)), 4)

        # Explicit camera / camera obscura phrasing still picks camera
        self.assertEqual(director_browser._pick_icon("التقطت الكاميرا صورة واضحة بعدسة دقيقة.", 0, set()), "camera")

    def test_first_aid_s2_activates_process_with_three_steps_and_lead_sync(self):
        spec = director_browser.script_to_spec(FIRST_AID_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "process")
        self.assertEqual(s2["title"], "يتّبع الإسعاف الأولي الصحيح ثلاث خطوات")
        self.assertEqual(
            [st["text"] for st in (s2.get("steps") or [])],
            [
                "تبريد الموضع بماء جارٍ فاتر عشر دقائق",
                "نزع الخواتم والساعة بلطف",
                "تغطيته بضماد طبي معقّم",
            ],
        )

        timings = [{"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []} for i, sc in enumerate(scenes)]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="steps">', html)
        self.assertIn("'.step'", html)
        ratios = [float(x) for x in re.findall(r'data-lead-ratio="([0-9.]+)"', html)]
        self.assertGreaterEqual(ratios[1], 0.22)
        for st in s2["steps"]:
            self.assertIn(st["text"], html)

    def test_first_aid_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(FIRST_AID_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 14)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 12)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 12)

        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(visible_icons, ["flame", "thermometer", "shield"])
        self.assertEqual(len(set(visible_icons)), 3)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("الإسعاف_الأولي", tags)
        self.assertIn("تبريد_الموضع", tags)
        self.assertIn("الأنسجة_العميقة", tags)


if __name__ == "__main__":
    unittest.main()
