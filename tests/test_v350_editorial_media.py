"""Tests for AgentCut v3.5.0 Editorial Hybrid Media Engine."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import editorial_media, flat_reels  # noqa: E402


def _make_timings(scenes: list[dict], dur: float = 4.0) -> list[dict]:
    out = []
    t = 0.0
    for sc in scenes:
        words = sc["text"].split()
        out.append({
            "id": sc["id"],
            "start": round(t, 3),
            "duration": dur,
            "audio_start": round(t, 3),
            "words": flat_reels.even_word_timings(words, t, t + dur),
        })
        t += dur
    return out


class TestEditorialHybridMediaV350(unittest.TestCase):
    def test_version_and_scene_types_registered(self):
        self.assertTrue(agentcut.__version__.startswith(("3.", "4.", "5.")))
        for st in ("news_clipping", "social_post", "broll_overlay", "map_spotlight", "document_zoom"):
            self.assertIn(st, flat_reels.SCENE_TYPES)

    def test_all_four_map_regions_build_valid_svg(self):
        regions = editorial_media.list_map_regions()
        self.assertEqual(set(regions), {"libya", "mena", "mediterranean", "world"})
        for r in regions:
            svg = editorial_media.build_map_svg({
                "region": r,
                "routes": [{"from": "tripoli", "to": "sirte"}],
            })
            self.assertIn("<svg", svg)
            self.assertIn("map-cam", svg)
            self.assertIn("map-pin", svg)

    def test_all_five_editorial_scenes_build_and_have_no_css_animations(self):
        scenes = [
            {
                "id": "s1",
                "type": "news_clipping",
                "title": "تقرير أممي موثق",
                "publication": "فريق خبراء الأمم المتحدة",
                "date": "24 مارس 2026",
                "headline": "تسرب أكثر من 3 مليارات دولار عبر شبكات الوقود",
                "excerpt": "رصد التقرير تحويل [[أكثر من 3 مليارات دولار]] خارج سيطرة المؤسسة الوطنية للنفط.",
                "stamp": "تقرير S/2026/224",
                "narration": "s1.wav",
                "text": "رصد التقرير الأممي تسرب أكثر من ثلاثة مليارات دولار.",
            },
            {
                "id": "s2",
                "type": "map_spotlight",
                "title": "خريطة تدفق الأموال والوقود",
                "region": "libya",
                "routes": [{"from": "sirte", "to": "tripoli"}],
                "narration": "s2.wav",
                "text": "تتركز الإيرادات في الهلال النفطي وتُدار عبر طرابلس.",
            },
            {
                "id": "s3",
                "type": "document_zoom",
                "title": "ديوان المحاسبة الليبي",
                "doc_title": "تقرير ديوان المحاسبة",
                "ref": "LAB-2026",
                "lines": [
                    "إجمالي الإيرادات العامة: 165 مليار دينار",
                    "فجوة النقد الأجنبي تجاوزت 6.15 مليار دولار",
                    "انخفاض أرباح المصرف المركزي إلى 2.9 مليار دينار",
                ],
                "focus_line": 1,
                "callout_title": "الفجوة الدولارية",
                "callout_value": "$6.15B+",
                "callout_note": "فارق بين النقد الأجنبي المورد والمباع",
                "narration": "s3.wav",
                "text": "كشف ديوان المحاسبة فجوة دولارية تجاوزت ستة مليارات.",
            },
            {
                "id": "s4",
                "type": "social_post",
                "title": "إعلان الميزانية الموحدة",
                "author": "مصرف ليبيا المركزي",
                "handle": "@CentralBankLY",
                "platform": "بيان رسمي",
                "date": "11 أبريل 2026",
                "post_text": "الإعلان عن اعتماد [[أول ميزانية موحدة]] منذ أكثر من 13 عاماً لضبط الإنفاق العام.",
                "metrics": [{"value": "2026", "label": "اتفاق مالي"}],
                "narration": "s4.wav",
                "text": "أعلن المصرف المركزي اعتماد أول ميزانية موحدة منذ ثلاث عشرة سنة.",
            },
            {
                "id": "s5",
                "type": "broll_overlay",
                "title": "مستقبل المال العام",
                "location": "طرابلس — ليبيا",
                "stat": "165B LYD",
                "headline": "الشفافية الرقمية تبدأ بتوحيد الإنفاق",
                "subtitle": "بيانات موثقة من المصرف المركزي وديوان المحاسبة",
                "ken_burns": "pan_left",
                "narration": "s5.wav",
                "text": "الشفافية الرقمية تبدأ بتوحيد الإنفاق والرقابة.",
            },
        ]
        spec = {
            "id": "libya_editorial_demo",
            "palette": "editorial",
            "format": "vertical",
            "series_tag": "تحقيق خاص",
            "scenes": scenes,
        }
        ok, errs = flat_reels.validate_reel_spec(spec)
        self.assertTrue(ok, f"Spec validation failed: {errs}")

        timings = _make_timings(scenes, dur=4.0)
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)

        # Zero CSS animations/transitions/keyframes rule
        self.assertNotIn("@keyframes", html)
        self.assertNotIn("transition:", html)
        self.assertNotIn("animation:", html)

        # Verify all 5 editorial components rendered
        for marker in ("ed-clip-card", "ed-hl-bg", "ed-map-svg", "map-route", "ed-doc-lens", "ed-soc-card", "ed-broll-frame"):
            self.assertIn(marker, html)

        # Verify JS syntax cleanly in Node
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        self.assertGreaterEqual(len(scripts), 1)
        proc = subprocess.run(["node", "--check"], input=scripts[-1], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, f"Node syntax error: {proc.stderr}")

    def test_broll_overlay_supports_video_and_image_sources(self):
        vid_html = editorial_media.build_broll_overlay_html({
            "video": "clip.mp4",
            "video_offset": 2.5,
            "ken_burns": "zoom_out",
            "headline": "لقطة أرشيفية",
        })
        self.assertIn("<video", vid_html)
        self.assertIn('data-offset="2.50"', vid_html)
        self.assertIn('data-kb="zoom_out"', vid_html)

        img_html = editorial_media.build_broll_overlay_html({
            "image": "photo.jpg",
            "ken_burns": "tilt_up",
            "headline": "صورة ميدانية",
        })
        self.assertIn("<img", img_html)
        self.assertIn('data-kb="tilt_up"', img_html)


if __name__ == "__main__":
    unittest.main()
