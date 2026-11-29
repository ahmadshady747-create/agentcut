"""Tests for AgentCut v4.3.0 Round 3 Fixes & Coverage for the 8 Untested Modules."""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import (  # noqa: E402
    cache,
    deepgram_align,
    director_browser,
    flat_reels,
    json_tools,
    script_polisher,
    skills_registry,
    text_metrics,
    tts,
    youtube_publisher,
)


class TestV430Round3VisualAndScripts(unittest.TestCase):
    def test_version_and_conclusion_title_and_no_duplicate_icons_or_stat_labels(self):
        self.assertTrue(agentcut.__version__.startswith(("4.", "5.")))
        sample = (
            "لماذا تشعر بجفاف شديد داخل الطائرة؟ "
            "لأن رطوبة المقصورة تهبط إلى 15% فقط مقابل 25% في الصحراء الكبرى، "
            "فيفقد جسمك الماء بسرعة دون أن تنتبه، وشرب كوب ماء كل ساعة يحميك."
        )
        spec = director_browser.script_to_spec(sample, spec_id="plane-r3")
        scenes = spec["scenes"]
        self.assertGreaterEqual(len(scenes), 3)

        # No icon repeated across scenes
        icons_used = [sc.get("icon") for sc in scenes if sc.get("icon")]
        self.assertEqual(len(icons_used), len(set(icons_used)), f"Duplicate icons found: {icons_used}")

        # Statistic scene does not duplicate title in statlabel or numeric value in bar label
        stat_sc = next(sc for sc in scenes if sc["type"] == "statistic")
        self.assertNotEqual(stat_sc["stat"].get("label", "").strip(), stat_sc["title"].strip())
        for b in stat_sc.get("bars") or []:
            disp = str(b.get("display", ""))
            if disp:
                self.assertNotIn(disp, str(b.get("label", "")))

        # Conclusion scene renders h1.title
        timings = [
            {"id": sc["id"], "start": i * 4.0, "duration": 4.0, "audio_start": i * 4.0,
             "words": flat_reels.even_word_timings(sc["text"].split(), i * 4.0, (i + 1) * 4.0)}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        concl_sc = scenes[-1]
        self.assertEqual(concl_sc["type"], "conclusion")
        self.assertIn(f'<h1 class="title anim" data-delay="0.04">{concl_sc["title"]}</h1>', html)

    def test_node_zero_blank_frames_at_every_scene_boundary(self):
        sample = (
            "لماذا تشعر بجفاف شديد داخل الطائرة؟ "
            "لأن رطوبة المقصورة تهبط إلى 15% فقط مقابل 25% في الصحراء الكبرى، "
            "فيفقد جسمك الماء بسرعة دون أن تنتبه، وشرب كوب ماء كل ساعة يحميك."
        )
        spec = director_browser.script_to_spec(sample, spec_id="boundary-node")
        scenes = spec["scenes"]
        timings = [
            {"id": sc["id"], "start": i * 4.0, "duration": 4.0, "audio_start": i * 4.0,
             "words": flat_reels.even_word_timings(sc["text"].split(), i * 4.0, (i + 1) * 4.0)}
            for i, sc in enumerate(scenes)
        ]
        html = flat_reels.build_flat_reels_html(spec, timings, embed_font=False)
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        js_code = scripts[-1]

        scene_ids = [sc["id"] for sc in scenes]
        node_test = f"""
function mk(id='') {{
  const s = new Set(['scene']);
  return {{
    id, style: {{}}, dataset: {{}}, textContent: '', offsetHeight: 0,
    classList: {{
      add: c => s.add(c),
      remove: c => s.delete(c),
      contains: c => s.has(c),
      toggle: (c, v) => v ? s.add(c) : s.delete(c),
    }},
    querySelectorAll: () => [],
    querySelector: () => null,
    setAttribute: () => {{}},
  }};
}}
const ids = {scene_ids!r};
const sceneEls = {{}};
ids.forEach(id => {{ sceneEls['scene-' + id] = mk('scene-' + id); }});
const pb = mk('progressbar');
global.window = {{}};
global.document = {{
  body: {{ offsetHeight: 1280, dataset: {{ tilt3d: '0' }} }},
  getElementById: id => id === 'progressbar' ? pb : (sceneEls[id] || null),
  querySelector: () => null,
  querySelectorAll: sel => sel === '.scene' ? Object.values(sceneEls) : [],
}};
{js_code}
// Test exact boundary of EVERY scene: t = 0.0, 4.0, 8.0, 12.0
for (let i = 0; i < SCENES.length; i++) {{
  const sc = SCENES[i];
  window.setTime(sc.start);
  const curEl = sceneEls['scene-' + sc.id];
  if (i === 0) {{
    // First scene opens completely visible with zero clip at t = 0
    if (curEl.style.opacity !== '1' || (curEl.style.clipPath && curEl.style.clipPath !== '')) {{
      console.error('Scene 0 blank/clipped at t=0:', curEl.style);
      process.exit(10);
    }}
  }} else {{
    // Every subsequent scene must keep previous scene visible underneath at t = sc.start
    const prevEl = sceneEls['scene-' + SCENES[i - 1].id];
    if (!prevEl.classList.contains('prev-scene') || prevEl.style.opacity !== '1') {{
      console.error('Blank frame at boundary of scene', sc.id, prevEl.style);
      process.exit(11);
    }}
  }}
  // After 0.25s transition completes, prev-scene must be cleared
  window.setTime(sc.start + 0.25);
  if (i > 0 && sceneEls['scene-' + SCENES[i - 1].id].classList.contains('prev-scene')) {{
    console.error('prev-scene not cleared after transition for', sc.id);
    process.exit(12);
  }}
}}
"""
        subprocess.run(["node", "-e", node_test], check=True)

    def test_verify_scripts_run_cleanly_without_legacy_imports(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        for name in ("verify_editorial_essay.py", "verify_real_cinematic.py"):
            sp = root / "scripts" / name
            txt = sp.read_text(encoding="utf-8")
            self.assertNotIn("agentcut.srt", txt)
            self.assertNotIn("agentcut.render", txt)
            proc = subprocess.run(
                [sys.executable, str(sp)],
                env={**os.environ, "PYTHONPATH": str(root / "src")},
                text=True, capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, f"{name} failed: {proc.stderr}")


class TestV430EightPreviouslyUntestedModules(unittest.TestCase):
    def test_deepgram_align_parse_and_align(self):
        fake_resp = {
            "results": {
                "channels": [{
                    "alternatives": [{
                        "transcript": "مرحبا بالعالم",
                        "words": [
                            {"word": "مرحبا", "start": 0.0, "end": 0.6, "confidence": 0.99},
                            {"word": "بالعالم", "start": 0.7, "end": 1.4, "confidence": 0.98},
                        ],
                    }]
                }]
            }
        }
        parsed = deepgram_align.parse_deepgram_response(fake_resp)
        self.assertEqual(len(parsed["words"]), 2)
        self.assertEqual(deepgram_align.normalize_for_alignment("مَرْحَبًا!"), "مرحبا")
        aligned = deepgram_align.align_script_with_timings("مرحبا بالعالم", parsed["words"])
        self.assertEqual(len(aligned["word_timings"]), 2)

    def test_youtube_publisher_metadata_extraction(self):
        brief = {
            "title": "سر الكابلات البحرية",
            "topic": "كيف يعمل الإنترنت العالمي",
            "scenes": [{"id": "s1", "title": "المقدمة", "text": "نص تجريبي"}],
        }
        meta = youtube_publisher.extract_youtube_metadata_from_brief(brief)
        self.assertIn("title", meta)
        self.assertIn("الكابلات", meta["title"])

    def test_tts_helpers_and_voice_detection(self):
        self.assertTrue(tts.is_arabic("مرحبا بكم في اختبار الصوت"))
        self.assertFalse(tts.is_arabic("Hello world audio test"))
        ar_voice = tts.detect_voice("مرحبا بكم")
        en_voice = tts.detect_voice("Hello world")
        self.assertIn("ar-", ar_voice)
        self.assertIn("en-", en_voice)
        voices = tts.list_voices()
        self.assertTrue(bool(voices))

    def test_cache_roundtrip_and_stats(self):
        with tempfile.TemporaryDirectory() as td:
            sc_hash = cache.compute_scene_hash({"id": "s1", "title": "اختبار"})
            self.assertTrue(len(sc_hash) >= 16)
            src = os.path.join(td, "clip.mp4")
            with open(src, "wb") as fh:
                fh.write(b"FAKEVIDEO" * 512)
            proj_dir = os.path.join(td, "proj")
            os.makedirs(proj_dir, exist_ok=True)
            cache.store_scene_cache(sc_hash, src, project_dir=proj_dir)
            hit = cache.lookup_scene_cache(sc_hash, project_dir=proj_dir)
            self.assertIsNotNone(hit)
            stats = cache.get_cache_stats(project_dir=proj_dir)
            self.assertGreaterEqual(stats.get("count", stats.get("entries", 1)), 1)
            cache.clear_cache(project_dir=proj_dir)

    def test_json_tools_validate_format_minify(self):
        res = json_tools.validate_json_syntax('{"a": 1}')
        self.assertTrue(res["valid"])
        self.assertIsNone(res["error"])
        self.assertIn("\n", json_tools.format_json('{"a":1}'))
        self.assertEqual(json_tools.minify_json('{\n  "a": 1\n}'), '{"a":1}')

    def test_text_metrics_analyze_and_duration(self):
        metrics = text_metrics.analyze_text("هذا نص عربي قصير لاختبار قياس سرعة القراءة.")
        self.assertGreater(metrics["words"], 5)
        dur = text_metrics.estimate_reading_duration("هذا نص عربي قصير لاختبار قياس سرعة القراءة.")
        self.assertGreater(dur, 1.0)

    def test_script_polisher_clean_and_srt(self):
        cleaned = script_polisher.clean_spoken_text("  مرحبا   بكم **اليوم** في #اختبار  ")
        self.assertNotIn("**", cleaned)
        with tempfile.TemporaryDirectory() as td:
            out_srt = os.path.join(td, "s1.srt")
            written = script_polisher.generate_srt_for_scene("مرحبا بكم في اختبار الترجمة", 3.0, out_srt)
            self.assertTrue(os.path.isfile(written))
            self.assertIn("-->", pathlib.Path(written).read_text(encoding="utf-8"))

    def test_skills_registry_list_and_get(self):
        skills = skills_registry.list_agentcut_skills()
        self.assertGreaterEqual(len(skills), 1)
        first = skills[0]
        name = first["name"] if isinstance(first, dict) else str(first)
        detail = skills_registry.get_agentcut_skill(name)
        self.assertIsNotNone(detail)


if __name__ == "__main__":
    unittest.main()
