"""Regression test suite for AgentCut v3.4.6 (8 Visual, Timing & Studio Bugfixes)."""
from __future__ import annotations

import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import charts, flat_reels, studio_web  # noqa: E402


def _sine_wav(path: str, duration: float = 1.5, freq: int = 440) -> None:
    rate = 48000
    frames = int(duration * rate)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        data = bytearray()
        for i in range(frames):
            v = int(10000 * math.sin(2 * math.pi * freq * i / rate))
            data += struct.pack("<h", v)
        wf.writeframes(bytes(data))


class TestV346Bugfixes(unittest.TestCase):
    def test_zero_jitter_captions_and_fill_box_svg_origin(self):
        spec = {
            "id": "v346-css",
            "brand_kit": "tab_ezzay",
            "scenes": [
                {
                    "id": "s1",
                    "type": "statistic",
                    "narration": "a.wav",
                    "text": "أكثر من 3 مليارات دولار في تقارير 2026.",
                    "stat": {"value": "$3B+", "label": "مليارات"},
                }
            ],
        }
        timings = [
            {
                "id": "s1",
                "start": 0.0,
                "duration": 3.0,
                "words": flat_reels.even_word_timings(spec["scenes"][0]["text"].split(), 0.0, 3.0),
            }
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        # Bug 1: pre-allocated transparent border on .w prevents horizontal jitter
        self.assertIn(".cap-style-highlighter_bar .w{display:inline-block;padding:1px 8px;\nborder-radius:10px;border:2.5px solid transparent}", html)
        # Bug 2: fill-box center replaces hardcoded 32px 32px
        self.assertIn(".svg-spin,.svg-pulse,.svg-tick{transform-box:fill-box;transform-origin:center}", html)
        self.assertNotIn("32px 32px", html)
        # Bug 4: multi-char stat ($3B+) gets .bigstat-md class
        self.assertIn('class="bigstat bigstat-md"', html)

    def test_charts_svg_ltr_numbers(self):
        svg = charts.build_grouped_bars_svg({
            "groups": [{"label": "سبتمبر", "values": [94.2, 17.4]}],
            "unit": "م",
        })
        self.assertIn('direction="ltr" unicode-bidi="isolate"', svg)

    def test_j_cut_word_timing_alignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            _sine_wav(os.path.join(tmp, "s1.wav"), 2.0)
            _sine_wav(os.path.join(tmp, "s2.wav"), 2.0)
            spec = {
                "id": "jcut-sync",
                "j_cut": 0.15,
                "scenes": [
                    {"id": "s1", "type": "intro", "narration": "s1.wav", "text": "أول مشهد."},
                    {"id": "s2", "type": "conclusion", "narration": "s2.wav", "text": "ثاني مشهد."},
                ],
            }
            timings, _tot, errs = flat_reels.compute_scene_timings(spec, tmp)
            self.assertEqual(errs, [])
            # Scene 2 visual start is 2.0, audio_start is 1.85 -> first word starts at 1.85
            self.assertAlmostEqual(timings[1]["start"], 2.0, places=2)
            self.assertAlmostEqual(timings[1]["audio_start"], 1.85, places=2)
            self.assertAlmostEqual(timings[1]["words"][0]["start"], 1.85, places=2)

    def test_studio_web_responsive_stage_shell(self):
        ui = studio_web.build_studio_ui_html()
        self.assertIn("stage-shell", ui)
        self.assertIn("transform-origin:top left", ui)
        code, data = studio_web.handle_studio_api(
            "POST",
            "/api/script-to-spec",
            {"title": "تست", "format": "vertical", "script": "جملة أولى. جملة ثانية."},
        )
        self.assertEqual(code, 200)
        self.assertEqual(data["width"], 720)
        self.assertEqual(data["height"], 1280)

    def test_node_clippath_clear_and_gapfree_caption_at_end(self):
        self.assertTrue(agentcut.__version__.startswith(("3.", "4.", "5.")))
        spec = {
            "id": "node-v346",
            "brand_kit": "tab_ezzay",
            "scenes": [
                {"id": "s1", "type": "intro", "narration": "a.wav", "text": "كلمة أولى ثانية."}
            ],
        }
        timings = [
            {
                "id": "s1",
                "start": 0.0,
                "duration": 2.0,
                "words": flat_reels.even_word_timings(spec["scenes"][0]["text"].split(), 0.0, 2.0),
            }
        ]
        html = flat_reels.build_video_html(spec, timings, embed_font=False)
        m = re.search(r"<script>([\s\S]*?)</script>", html)
        assert m
        node_test = """
function mk(cls='', ds={}) {
  const s = new Set(cls.split(/\\s+/).filter(Boolean));
  return { style:{}, dataset:{...ds}, textContent:'', offsetHeight:0,
    classList:{add:c=>s.add(c),remove:c=>s.delete(c),contains:c=>s.has(c),toggle:(c,v)=>v?s.add(c):s.delete(c)},
    querySelectorAll:()=>[], querySelector:()=>null };
}
const pb = mk(), grid = mk('paper-grid');
const ch0 = mk('cap-chunk', {s:'0.0', e:'2.0'});
const sc1 = mk('scene');
sc1.querySelectorAll = sel => sel === '.cap-chunk' ? [ch0] : [];
global.window = {};
global.document = {
  body: { offsetHeight: 1280 },
  getElementById: id => id === 'progressbar' ? pb : sc1,
  querySelector: sel => sel === '.paper-grid' ? grid : null,
  querySelectorAll: () => [],
};
""" + m.group(1) + """
window.setTime(0.1); const c1 = sc1.style.clipPath;
window.setTime(2.0); const c2 = sc1.style.clipPath; const onEnd = ch0.classList.contains('on');
if (c2 !== '' || !onEnd) process.exit(4);
"""
        subprocess.run(["node", "-e", node_test], check=True)


if __name__ == "__main__":
    unittest.main()
