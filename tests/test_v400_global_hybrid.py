"""Tests for AgentCut v4.0.0 Global Cartography, Multi-Platform Social Posts & Character Cutaways."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import editorial_media, flat_reels, geo_maps, media_resolver  # noqa: E402


class TestGlobalCartographyAndCharacterHybridV400(unittest.TestCase):
    def test_version_and_global_any_country_support(self):
        self.assertTrue(agentcut.__version__.startswith(("4.", "5.")))
        self.assertGreaterEqual(len(geo_maps.list_geojson_countries()), 40)
        self.assertEqual(geo_maps.resolve_country_code("اليابان"), "JPN")
        self.assertEqual(geo_maps.resolve_country_code("France"), "FRA")
        self.assertEqual(geo_maps.resolve_country_code("US"), "USA")
        self.assertEqual(geo_maps.resolve_country_code("ليبيا"), "LBY")
        self.assertIsNotNone(geo_maps.resolve_city_coords("طوكيو"))
        self.assertIsNotNone(geo_maps.resolve_city_coords("London"))

        # Test rendering a non-MENA global map using Arabic/English names & city gazetteer
        svg = geo_maps.build_geojson_map_svg({
            "countries": ["اليابان", "كوريا الجنوبية", "الصين"],
            "highlight_countries": ["اليابان"],
            "pins": [
                {"id": "tk", "city": "طوكيو", "value": "العاصمة"},
                {"id": "sl", "city": "سيول", "value": "شريك تجاري"},
            ],
            "routes": [{"from": "tk", "to": "sl"}],
            "camera_path": [
                {"t": 0.0, "city": "طوكيو", "zoom": 1.15},
                {"t": 3.0, "city": "سيول", "zoom": 1.40},
            ],
        })
        self.assertIn('data-code="JPN"', svg)
        self.assertIn("طوكيو", svg)
        self.assertIn("map-beacon", svg)

        # Test loading an external GeoJSON file (for any of the 195 countries on Earth)
        with tempfile.TemporaryDirectory() as td:
            gj_path = os.path.join(td, "custom_world.geojson")
            sample_gj = {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "properties": {"ISO_A3": "ISL", "NAME": "Iceland"},
                    "geometry": {"type": "Polygon", "coordinates": [[[-24.0, 64.0], [-14.0, 64.0], [-14.0, 66.5], [-24.0, 66.5], [-24.0, 64.0]]]},
                }],
            }
            with open(gj_path, "w", encoding="utf-8") as fh:
                json.dump(sample_gj, fh)
            ext_svg = geo_maps.build_geojson_map_svg({
                "geojson_file": gj_path,
                "countries": ["ISL"],
                "highlight_countries": ["ISL"],
            })
            self.assertIn('data-code="ISL"', ext_svg)

    def test_multi_platform_social_posts_and_character_cutaways(self):
        self.assertIn("person_spotlight", flat_reels.SCENE_TYPES)
        self.assertGreaterEqual(len(flat_reels.SCENE_TYPES), 33)

        scenes = [
            {
                "id": "x1",
                "type": "social_post",
                "title": "تغريدة على منصة X",
                "platform_style": "x",
                "author": "شخصية عامة",
                "handle": "@public_figure",
                "date": "28 نوفمبر 2026",
                "post_text": "تصريح مهم حول [[التحول الاقتصادي العالمي]] في المرحلة المقبلة.",
                "quoted_post": {"author": "مؤسسة دولية", "text": "توقعات نمو جديدة لعام 2027."},
                "metrics": [{"value": "14.2K", "label": "إعادة نشر"}, {"value": "89K", "label": "إعجاب"}],
                "person_pip": {
                    "name": "شخصية عامة",
                    "role": "خبير اقتصادي",
                    "video": "speaker_clip.mp4",
                    "video_offset": 3.0,
                    "start": 0.8,
                    "end": 3.8,
                    "position": "top_left",
                },
                "narration": "x1.wav",
                "text": "في تغريدة حديثة على منصة إكس أشار المتحدث إلى التحول الاقتصادي.",
            },
            {
                "id": "fb1",
                "type": "social_post",
                "title": "منشور فيسبوك",
                "platform_style": "facebook",
                "author": "الصفحة الرسمية",
                "handle": "صفحة موثقة",
                "date": "منذ ساعتين",
                "post_text": "إعلان رسمي جديد يوضح [[تفاصيل المبادرة]] للجمهور.",
                "reactions": "12.4K",
                "metrics": [{"value": "840", "label": "تعليق"}, {"value": "1.9K", "label": "مشاركة"}],
                "narration": "fb1.wav",
                "text": "كما نشر الحساب الرسمي توضيحاً مفصلاً على فيسبوك.",
            },
            {
                "id": "p1",
                "type": "person_spotlight",
                "title": "من هو المتحدث؟",
                "name": "د. طارق المنصور",
                "role": "باحث في الاقتصاد الدولي",
                "organization": "معهد السياسات العامة",
                "archive_year": "أرشيف 2026",
                "video": "interview_cut.mp4",
                "video_offset": 1.5,
                "clip_duration": 3.0,
                "quote": "الشفافية الرقمية هي [[خط الدفاع الأول]] عن الاقتصاد.",
                "facts": ["خبرة 18 عاماً في السياسات المالية", "شارك في إعداد 4 تقارير دولية"],
                "narration": "p1.wav",
                "text": "الدكتور طارق المنصور يرى أن الشفافية الرقمية هي خط الدفاع الأول.",
            },
        ]
        spec = {
            "id": "v400_hybrid_test",
            "palette": "editorial",
            "format": "vertical",
            "look": "vox_paper",
            "scenes": scenes,
        }
        ok, errs = flat_reels.validate_reel_spec(spec)
        self.assertTrue(ok, f"Spec validation failed: {errs}")

        timings = [
            {"id": sc["id"], "start": i * 4.0, "duration": 4.0, "audio_start": i * 4.0,
             "words": flat_reels.even_word_timings(sc["text"].split(), i * 4.0, (i + 1) * 4.0)}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertNotIn("@keyframes", html)
        self.assertNotIn("transition:", html)
        self.assertNotIn("animation:", html)

        for marker in ("ed-soc-style-x", "ed-soc-style-facebook", "ed-soc-quoted", "ed-person-stage", "ed-person-lower", "ed-pip-box", "data-clip-dur"):
            self.assertIn(marker, html)

        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        proc = subprocess.run(["node", "--check"], input=scripts[-1], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
