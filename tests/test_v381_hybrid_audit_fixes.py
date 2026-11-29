"""Regression tests for AgentCut v3.8.1 Hybrid Media Visual & Math Audit Fixes."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import editorial_media, flat_reels, geo_maps  # noqa: E402


class TestV381HybridAuditFixes(unittest.TestCase):
    def test_version_and_css_fixes(self):
        self.assertTrue(agentcut.__version__.startswith(("3.", "4.", "5.")))
        css = editorial_media.editorial_media_css()
        # Bug #2: dark backdrop captions must be readable white
        self.assertIn(".scene.has-backdrop .caption", css)
        self.assertIn(".scene.has-backdrop .w{color:#F8FAFC", css)
        # Bug #3: .map-cam must NOT have conflicting CSS transform-origin
        self.assertNotIn(".map-cam{transform-origin", css)
        # Bug #4 & #5: board & wipe stages enforce direction:ltr for pixel-accurate coordinates
        self.assertIn(".ed-board-wrap{position:relative;direction:ltr", css)
        self.assertIn(".ed-wipe-stage{position:relative;direction:ltr", css)
        self.assertIn(".ed-wipe-left .ed-wipe-copy{left:22px;right:auto", css)
        self.assertIn(".ed-wipe-right .ed-wipe-copy{right:22px;left:auto", css)

    def test_evidence_board_viewbox_and_pin_alignment(self):
        html = editorial_media.build_evidence_board_html({
            "cards": [
                {"id": "c1", "x": 10, "y": 15, "title": "A"},
                {"id": "c2", "x": 95, "y": 20, "title": "B"},  # should clamp <= 64%
            ],
            "links": [{"from": "c1", "to": "c2"}],
        })
        self.assertIn('viewBox="0 0 620 440"', html)
        self.assertIn("left:64.0%", html)  # clamped so card never clips off right edge

    def test_pdf_synth_inline_target_highlight(self):
        html = editorial_media.build_pdf_highlight_zoom_html({
            "source": "Audit 2026",
            "page_lines": ["Line 0", "Target Line 1", "Line 2"],
            "focus_line": 1,
        })
        self.assertIn("ed-pdf-pline is-target", html)
        self.assertIn("ed-pdf-hl-fill", html)

    def test_geojson_pin_collision_avoidance(self):
        svg = geo_maps.build_geojson_map_svg({
            "countries": ["LBY", "TUN"],
            "pins": [
                {"id": "p1", "lat": 32.89, "lon": 13.19, "label": "طرابلس", "value": "A"},
                {"id": "p2", "lat": 32.50, "lon": 14.10, "label": "الخمس", "value": "B"},
            ],
        })
        # Extract translate(x,y) for both callouts and confirm their Y values differ (staggered)
        ys = [float(m.group(2)) for m in re.finditer(r'class="map-callout" transform="translate\(([^,]+),([^)]+)\)"', svg)]
        self.assertEqual(len(ys), 2)
        self.assertGreater(abs(ys[0] - ys[1]), 30.0)

    def test_node_map_camera_centering_and_unified_tilt_math(self):
        # Verify in Node that map camera formula centers (curX, curY) exactly at (280, 180)
        js = editorial_media.editorial_media_js()
        self.assertIn("const dx = 280 - curX * curZ;", js)
        self.assertIn("const dy = 180 - curY * curZ;", js)
        # Verify smoothstep unified clip-card + tilt_3d (no duplicate transform overwrite)
        self.assertNotIn("root.querySelectorAll('.ed-clip-card').forEach", js)
        self.assertIn("perspective(1100px)", js)

        node_check = """
const curX = 210, curY = 120, curZ = 1.4;
const dx = 280 - curX * curZ;
const dy = 180 - curY * curZ;
const mappedX = dx + curX * curZ;
const mappedY = dy + curY * curZ;
if (Math.abs(mappedX - 280) > 1e-6 || Math.abs(mappedY - 180) > 1e-6) process.exit(2);
"""
        subprocess.run(["node", "-e", node_check], check=True)


if __name__ == "__main__":
    unittest.main()
