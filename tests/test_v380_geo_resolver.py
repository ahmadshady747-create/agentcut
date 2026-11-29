"""Tests for AgentCut v3.8.0 GeoJSON Multi-Stop Maps & Smart Media Resolver (Batch 3)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import flat_reels, geo_maps, media_resolver  # noqa: E402


class TestGeoMapsAndMediaResolverV380(unittest.TestCase):
    def test_version_and_geojson_countries(self):
        self.assertTrue(agentcut.__version__.startswith(("3.", "4.", "5.")))
        codes = geo_maps.list_geojson_countries()
        for c in ("LBY", "TUN", "EGY", "DZA", "ITA", "SAU", "TUR"):
            self.assertIn(c, codes)

    def test_geojson_map_camera_path_and_node_js_execution(self):
        scenes = [
            {
                "id": "g1",
                "type": "map_spotlight",
                "title": "مسار الإيرادات والتهريب",
                "countries": ["LBY", "TUN", "EGY", "ITA"],
                "highlight_countries": ["LBY"],
                "pins": [
                    {"id": "sirte", "lat": 31.2, "lon": 16.6, "label": "الهلال النفطي", "value": "94.2B LYD"},
                    {"id": "tripoli", "lat": 32.89, "lon": 13.19, "label": "طرابلس", "value": "المصرف المركزي"},
                    {"id": "med", "lat": 37.8, "lon": 12.4, "label": "المتوسط", "value": "مسار بحري"},
                ],
                "routes": [
                    {"from": "sirte", "to": "tripoli"},
                    {"from": "tripoli", "to": "med"},
                ],
                "camera_path": [
                    {"t": 0.0, "lat": 30.5, "lon": 17.0, "zoom": 1.05},
                    {"t": 2.5, "lat": 32.89, "lon": 13.19, "zoom": 1.48},
                    {"t": 5.0, "lat": 35.2, "lon": 13.0, "zoom": 1.25},
                ],
                "narration": "g1.wav",
                "text": "تنتقل الكاميرا من الهلال النفطي إلى طرابلس ثم نحو المتوسط.",
            }
        ]
        spec = {"id": "geo_test", "palette": "editorial", "format": "vertical", "scenes": scenes}
        timings = [{
            "id": "g1", "start": 0.0, "duration": 5.0, "audio_start": 0.0,
            "words": flat_reels.even_word_timings(scenes[0]["text"].split(), 0.0, 5.0),
        }]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        self.assertIn("ed-geojson-map", html)
        self.assertIn("data-cam-path=", html)
        self.assertNotIn("@keyframes", html)
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        proc = subprocess.run(["node", "--check"], input=scripts[-1], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")

    def test_media_resolver_local_embed_and_offline_guard(self):
        with tempfile.TemporaryDirectory() as td:
            svg_file = os.path.join(td, "sample.svg")
            with open(svg_file, "w", encoding="utf-8") as fh:
                fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>')
            spec = {
                "id": "res_test",
                "scenes": [
                    {
                        "id": "s1",
                        "type": "broll_overlay",
                        "image": "sample.svg",
                        "media_query": "Tripoli Libya",
                        "narration": "s1.wav",
                        "text": "تجربة محلل الوسائط.",
                    },
                    {
                        "id": "s2",
                        "type": "news_clipping",
                        "media_query": "Central Bank of Libya",
                        "narration": "s2.wav",
                        "text": "اختبار عدم الاتصال بالإنترنت.",
                    },
                ],
            }
            resolved, report = media_resolver.resolve_spec_media(
                spec, base_dir=td, embed_local=True, allow_network=False
            )
            self.assertTrue(resolved["scenes"][0]["image"].startswith("data:image/svg+xml;base64,"))
            self.assertEqual(len(report["resolved"]), 1)
            self.assertEqual(len(report["network_queries"]), 1)
            self.assertTrue(report["network_queries"][0]["skipped_offline"])


if __name__ == "__main__":
    unittest.main()
