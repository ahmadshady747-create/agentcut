"""Round 52 (v5.40.0) tests: narrowed "رحلة" in rocket, expanded hourglass/flame/shield,
icon-less visual templates no longer consume used_icons (Rock Cycle S1 -> hourglass,
S3 -> flame, S4 -> globe), automatic colon-aware checklist template activation,
and Round 52 Phishing Audit sample verification.
"""
from __future__ import annotations

import unittest

from agentcut import autopilot, director_browser, flat_reels


ROCK_CYCLE_SCRIPT = (
    "تبدو الصخور الصلبة تحت أقدامنا ثابتة إلى الأبد، لكنها في الواقع تعيش رحلة تحوّل مستمرة عبر ملايين السنين.\n"
    "تدور القشرة الأرضية في دورة متجددة: تبرُد الحمم إلى صخور نارية، ثم تتفتت بالتعرية إلى صخور رسوبية، ثم تنضغط بالحرارة إلى صخور متحوّلة.\n"
    "وتحت أعماق القارات تنصهر الصخور المتحوّلة من جديد لتعود صهارةً ساخنة تغذّي البراكين وتبدأ الرحلة مرة أخرى.\n"
    "وهكذا تعيد الأرض تدوير مادتها الصلبة بلا توقف في نظام جيولوجي مغلق لا يضيع منه شيء."
)

PHISHING_AUDIT_SCRIPT = (
    "تصل ملايين رسائل التصيّد الإلكتروني يومياً متخفّيةً بشعارات بنوك وشركات معروفة لسرقة بيانات الدخول.\n"
    "قبل النقر على أي رابط مريب افحص ثلاث علامات: عنوان المرسل الحقيقي، وصيغة الاستعجال المفتعلة، واسم النطاق في الرابط.\n"
    "فتلك الإشارات الصغيرة تكشف التزوير فوراً وتحمي حساباتك البنكية وبريدك الشخصي من الاختراق.\n"
    "وتذكّر دائماً أن التحقق الهادئ لثوانٍ قليلة يوفّر عليك أسابيع من استعادة الحسابات وحماية الخصوصية."
)


class TestV5400FlameHourglassChecklistPhishing(unittest.TestCase):
    def test_rock_cycle_s1_hourglass_s3_flame_and_s4_globe(self):
        spec = director_browser.script_to_spec(ROCK_CYCLE_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["icon"], "hourglass")
        self.assertEqual(scenes[2]["icon"], "flame")
        self.assertEqual(scenes[3]["icon"], "globe")

        # Explicit spaceflight phrasing still picks rocket
        self.assertEqual(director_browser._pick_icon("انطلقت رحلة فضائية نحو القمر.", 0, set()), "rocket")

    def test_phishing_audit_s2_activates_checklist_with_three_items(self):
        spec = director_browser.script_to_spec(PHISHING_AUDIT_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        s2 = scenes[1]
        self.assertEqual(s2["type"], "checklist")
        self.assertEqual(s2["title"], "قبل النقر على أي رابط مريب افحص ثلاث علامات")
        self.assertEqual(
            s2["items"],
            [
                "عنوان المرسل الحقيقي",
                "صيغة الاستعجال المفتعلة",
                "اسم النطاق في الرابط",
            ],
        )

        timings = [
            {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        self.assertIn('<div class="checklist">', html)
        for item in s2["items"]:
            self.assertIn(item, html)

    def test_phishing_audit_full_titles_unique_visible_icons_and_clean_tags(self):
        spec = director_browser.script_to_spec(PHISHING_AUDIT_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len(scenes[0]["title"].split()), 13)
        self.assertGreaterEqual(len(scenes[2]["title"].split()), 12)
        self.assertGreaterEqual(len(scenes[3]["title"].split()), 13)

        self.assertEqual(scenes[0]["icon"], "chat_bubble")
        self.assertEqual(scenes[2]["icon"], "shield")
        self.assertEqual(scenes[3]["icon"], "clock")
        visible_icons = [scenes[0]["icon"], scenes[2]["icon"], scenes[3]["icon"]]
        self.assertEqual(len(set(visible_icons)), 3)

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("التصيد_الإلكتروني", tags)
        self.assertIn("بيانات_الدخول", tags)
        self.assertIn("حماية_الخصوصية", tags)


if __name__ == "__main__":
    unittest.main()
