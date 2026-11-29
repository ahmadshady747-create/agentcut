"""Round 60 (v5.48.0 — Production Release Freeze) tests:
1. Closed callout icon-less guard (callout never steals an icon needed by a following scene).
2. Unified 14-template live smoke test (map_spotlight, chart_donut, comparison, layers, cycle,
   checklist, funnel, matrix_2x2, chart_line, chart_bars, split, process, callout, timeline)
   asserting automatic activation, deterministic HTML/SVG output (zero CSS @keyframes /
   transition: / animation:), and preflight.doctor_environment + check_audio_dir readiness.
3. Round 60 Sports Commentary closing sample verification.
"""
from __future__ import annotations

import os
import tempfile
import unittest

from agentcut import autopilot, director_browser, flat_reels, preflight


SPORTS_COMMENTARY_SCRIPT = (
    "في اللحظة الحاسمة أمام منطقة الجزاء يضرب اللاعب الكرة بباطن القدم فتدور بسرعة خاطفة نحو الزاوية البعيدة.\n"
    "ومع دورانها في الهواء يشتدّ الضغط على جانب ويخفّ على الجانب الآخر فتلتفّ الكرة حول الحائط البشري بقوس مدهش.\n"
    "يرتمي الحارس نحو المسار الأول لكنه يفاجأ بانحراف الكرة في الجزء الأخير من الثانية لتسكن الشباك العليا.\n"
    "هكذا تحسم الفيزياء والمهارة معاً أجمل أهداف الملاعب حين يتحوّل الدوران الدقيق إلى ركلة لا تُصدّ."
)

_S1_PAD = "في كل يوم نرى ظواهر وتقنيات دقيقة تعمل بصمت خلف الكواليس دون أن ننتبه لتفاصيلها."
_S3_PAD = "هذا الترابط المتقن يفسّر كيف تتحوّل الفكرة البسيطة إلى نظام عملي موثوق يخدم الملايين."
_S4_PAD = "وهكذا تمنحنا المعرفة الواضحة نظرة أعمق لكل تفصيل صغير يحيط بحياتنا اليومية."


class TestV5480ProductionFreezeAllTemplatesSmoke(unittest.TestCase):
    def test_callout_iconless_guard_does_not_steal_icon_from_following_scene(self):
        script = (
            "يبدأ المصوّر يومه بضبط الإضاءة الطبيعية قبل بدء العمل.\n"
            "تقول القاعدة الذهبية في التصوير: «التقط الصورة بالكاميرا من زاوية منخفضة لتمنح الكادر عمقاً وحضوراً بصرياً».\n"
            "وبعد ذلك تحفظ الكاميرا اللقطة بوضوح عالٍ عبر عدسة واسعة الزاوية.\n"
            "وفي الختام تبرز التفاصيل الدقيقة بفضل الصبر والتمرين المستمر."
        )
        spec = director_browser.script_to_spec(script)
        scenes = spec["scenes"]
        self.assertEqual(scenes[1]["type"], "callout")
        self.assertEqual(scenes[1]["icon"], "camera")
        # Scene 3 (visible concept) MUST still be allowed to pick camera!
        self.assertEqual(scenes[2]["icon"], "camera")

    def test_all_14_live_templates_smoke_deterministic_html_and_preflight(self):
        template_cases = [
            (
                "map_spotlight",
                "تبحر السفينة العملاقة من الصين عبر المحيط الهندي ثم تعبر قناة السويس في مصر في طريقها نحو إيطاليا.",
                'data-code="CHN"',
            ),
            (
                "chart_donut",
                "تتوزع الميزانية المتوازنة بين 50% للضروريات الأساسية، و30% للرغبات والترفيه، و20% للادخار وبناء الاحتياطي.",
                "donut-layout",
            ),
            (
                "comparison",
                "تعمل الخميرة الفورية بسرعة لإنتاج الغاز خلال ساعة، بينما تعتمد الخميرة الطبيعية على بكتيريا نافعة تخمّر العجين ببطء.",
                '<div class="panels">',
            ),
            (
                "layers",
                "يرتكز الطريق الروماني على ثلاث طبقات: أساس من الحجارة الكبيرة للتصريف، وحصى مضغوط للتوازن، وبلاط مسطّح محكم في الأعلى.",
                '<div class="layers-stack">',
            ),
            (
                "cycle",
                "تدور القشرة الأرضية في دورة متجددة: تبرُد الحمم إلى صخور نارية، ثم تتفتت بالتعرية إلى صخور رسوبية، ثم تنضغط بالحرارة إلى صخور متحوّلة.",
                '<div class="cycle-wrap">',
            ),
            (
                "checklist",
                "قبل النقر على أي رابط مريب افحص ثلاث علامات: عنوان المرسل الحقيقي، وصيغة الاستعجال المفتعلة، واسم النطاق في الرابط.",
                '<div class="checklist">',
            ),
            (
                "funnel",
                "تتصفّى المياه الخام عبر أربع مراحل: حجز الشوائب الكبيرة بالشبكات، ثم ترسيب الرمال الثقيلة، ثم الترشيح بالرمل والفحم، ثم التعقيم النهائي.",
                '<div class="funnel-stack">',
            ),
            (
                "matrix_2x2",
                "تصنّف مصفوفة الأولويات أعمالك في أربع خانات: عاجل ومهم نفّذه فوراً، مهم وغير عاجل خطّط له، عاجل وغير مهم فوّضه، وغير مهم اتركه.",
                '<div class="matrix-grid">',
            ),
            (
                "chart_line",
                "هبط منحنى تكلفة الألواح الشمسية بشكل متسارع: 100 دولار في 2010، و40 دولاراً في 2015، و18 دولاراً في 2020، و10 دولارات في 2025.",
                "chart-line-path",
            ),
            (
                "chart_bars",
                "تكشف اختبارات الأداء بالأعمدة الفارق بين الصيف والشتاء: الهاتف 100% مقابل 75%، والسيارة 95% مقابل 68%، والدرون 90% مقابل 60%.",
                "gbar-rect",
            ),
            (
                "split",
                "ترتكز هذه البوصلة الحيوية على ثلاث ركائز: بروتينات حساسة للضوء في شبكية العين، واستشعار ميل المجال المغناطيسي، وذاكرة بصرية للمعالم الساحلية.",
                '<div class="split-grid">',
            ),
            (
                "process",
                "يتّبع الإسعاف الأولي الصحيح ثلاث خطوات: تبريد الموضع بماء جارٍ فاتر عشر دقائق، ثم نزع الخواتم والساعة بلطف، ثم تغطيته بضماد طبي معقّم.",
                '<div class="steps">',
            ),
            (
                "callout",
                "تقول القاعدة الذهبية في التصوير: «قسّم الإطار إلى تسعة مربعات متساوية وضع العنصر الأهم على أحد نقاط التقاطع الأربعة».",
                '<div class="callout-card',
            ),
            (
                "timeline",
                "بدأت القصة عام 1876 بأول مكالمة هاتفية، ثم ظهرت الهواتف المحمولة عام 1973، وانطلقت الهواتف الذكية عام 2007.",
                '<div class="timeline">',
            ),
        ]
        self.assertEqual(len(template_cases), 14)

        for expected_type, s2_line, html_marker in template_cases:
            with self.subTest(template=expected_type):
                script_txt = f"{_S1_PAD}\n{s2_line}\n{_S3_PAD}\n{_S4_PAD}"
                spec = director_browser.script_to_spec(script_txt)
                s2 = spec["scenes"][1]
                self.assertEqual(s2["type"], expected_type)
                timings = [
                    {"id": sc["id"], "start": i * 5.0, "duration": 5.0, "words": []}
                    for i, sc in enumerate(spec["scenes"])
                ]
                html = flat_reels.build_video_html(spec, timings, embed_font=False)
                self.assertIn(html_marker, html)
                self.assertIn("window.setTime", html)
                self.assertNotIn("@keyframes", html)
                self.assertNotIn("transition:", html)
                self.assertNotIn("animation:", html)

        # Preflight + real-voice audio_dir readiness check
        with tempfile.TemporaryDirectory() as td:
            for sid in ("s1", "s2", "s3", "s4"):
                with open(os.path.join(td, f"{sid}.wav"), "wb") as f:
                    f.write(b"RIFF0000WAVE")
            doc = preflight.doctor_environment(audio_dir=td, scene_ids=["s1", "s2", "s3", "s4"])
            self.assertTrue(doc["audio_dir_check"]["ok"])

    def test_round_60_sports_commentary_closing_sample(self):
        spec = director_browser.script_to_spec(SPORTS_COMMENTARY_SCRIPT)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)
        for sc in scenes:
            self.assertGreaterEqual(len(sc["title"].split()), 13, f"Truncated title: {sc['title']!r}")

        visible_icons = [sc["icon"] for sc in scenes if sc["type"] != "callout"]
        self.assertEqual(len(set(visible_icons)), len(visible_icons))

        tags = autopilot._extract_clean_arabic_tags(spec, max_tags=12)
        compounds = [t for t in tags if "_" in t and t not in ("طب_ازاي", "فيديو_قصير")]
        self.assertGreaterEqual(len(compounds), 5, f"Expected >=5 compound tags, got {tags!r}")
        self.assertIn("منطقة_الجزاء", tags)
        self.assertIn("الحائط_البشري", tags)


if __name__ == "__main__":
    unittest.main()
