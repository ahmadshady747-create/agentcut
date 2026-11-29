"""Tests for AgentCut v3.9.0 Precision Cartography & High-Craft Broadcast Polish."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import editorial_media, flat_reels, geo_maps  # noqa: E402


class TestPrecisionCartographyAndCraftV390(unittest.TestCase):
    def test_version_and_high_detail_mercator_cartography(self):
        self.assertTrue(agentcut.__version__.startswith(("3.", "4.", "5.")))
        codes = geo_maps.list_geojson_countries()
        for c in ("LBY", "TUN", "EGY", "DZA", "ITA", "MLT", "GRC", "TCD", "NER", "SDN"):
            self.assertIn(c, codes)
        # Libya polygon should have high coastline accuracy (>= 45 vertices)
        self.assertGreaterEqual(len(geo_maps.BUILTIN_GEOJSON["LBY"]["polygons"][0]), 45)
        # Italy includes mainland + Sicily + Sardinia (3 polygons)
        self.assertEqual(len(geo_maps.BUILTIN_GEOJSON["ITA"]["polygons"]), 3)

        svg = geo_maps.build_geojson_map_svg({
            "countries": ["LBY", "TUN", "EGY", "DZA", "ITA", "MLT", "TCD", "NER", "SDN"],
            "highlight_countries": ["LBY"],
            "pins": [
                {"id": "sirte", "lat": 31.2, "lon": 16.6, "label": "الهلال النفطي", "value": "94.2B"},
                {"id": "tripoli", "lat": 32.89, "lon": 13.19, "label": "طرابلس", "value": "المركزي"},
            ],
            "routes": [{"from": "sirte", "to": "tripoli"}],
            "camera_path": [
                {"t": 0.0, "lat": 27.5, "lon": 17.5, "zoom": 1.02},
                {"t": 3.0, "lat": 32.2, "lon": 15.0, "zoom": 1.45},
            ],
        })
        for marker in ("edSeaGrad", "edMapHatch", "map-beacon", "map-coord-hud", "map-hud", "km"):
            self.assertIn(marker, svg)

    def test_annotations_source_ribbon_themed_broll_and_segmented_progress(self):
        scenes = [
            {
                "id": "s1",
                "type": "broll_overlay",
                "theme": "geopolitics",
                "location": "طرابلس — ليبيا",
                "stat": "$3B+",
                "headline": "خريطة المال العام",
                "source_ribbon": "المصدر الموثق: فريق خبراء الأمم المتحدة S/2026/224",
                "annotations": [
                    {"type": "circle_draw", "x": 20, "y": 30, "label": "نقطة حاسمة"},
                    {"type": "arrow_draw", "x": 65, "y": 42, "label": "تتبع المسار"},
                ],
                "narration": "s1.wav",
                "text": "أين يذهب المال العام في ليبيا خلال عام 2026؟",
            },
            {
                "id": "s2",
                "type": "map_spotlight",
                "title": "دقة الخريطة الجغرافية",
                "countries": ["LBY", "TUN", "EGY", "DZA", "ITA", "MLT"],
                "highlight_countries": ["LBY"],
                "source_ribbon": "المصدر: بيانات مصرف ليبيا المركزي 2026",
                "narration": "s2.wav",
                "text": "خريطة دقيقة بإسقاط ميركاتور ومسار كاميرا متحرك.",
            },
        ]
        spec = {
            "id": "precision_v390_test",
            "palette": "editorial",
            "format": "vertical",
            "look": "vox_paper",
            "tilt_3d": True,
            "segmented_progress": True,
            "scenes": scenes,
        }
        timings = [
            {"id": "s1", "start": 0.0, "duration": 4.0, "audio_start": 0.0,
             "words": flat_reels.even_word_timings(scenes[0]["text"].split(), 0.0, 4.0)},
            {"id": "s2", "start": 4.0, "duration": 4.0, "audio_start": 4.0,
             "words": flat_reels.even_word_timings(scenes[1]["text"].split(), 4.0, 8.0)},
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertNotIn("@keyframes", html)
        self.assertNotIn("transition:", html)
        self.assertNotIn("animation:", html)
        for cls in ("ed-annot-layer", "ed-annot-path", "ed-src-ribbon", "ed-seg-progress", "ed-broll-theme-geopolitics"):
            self.assertIn(cls, html)

        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        proc = subprocess.run(["node", "--check"], input=scripts[-1], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
