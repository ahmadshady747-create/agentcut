"""Round 11 (AgentCut v4.11.0) hardening verification tests:
- Zero agentcut-thumb-* temp dir leaks in /tmp after render_thumbnail_png (success & failure)
- Clean 16:9 landscape watermark layout & DOM watermark_caption_overlap guard
- Clean Arabic metadata.json tags (compound noun phrases, zero bare years / raw verbs)
- Full-asset project.bundle.zip inside --publish-kit with zero missing_assets & unified target_duration
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from unittest import mock

import agentcut
from agentcut.autopilot import _extract_clean_arabic_tags, autopilot_produce
from agentcut.director_browser import script_to_spec
from agentcut.flat_reels import build_video_html
from agentcut.multi_export import render_thumbnail_png
from agentcut.visual_qc import DOM_INSPECT_JS, analyze_dom_measurements


def _make_wav(path: str, freq: int, dur: float) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"sine=f={freq}:r=44100:d={dur:.2f}",
            "-ac", "2", path,
        ],
        check=True,
        capture_output=True,
    )


class TestV4110ZeroThumbTempLeak(unittest.TestCase):
    def test_render_thumbnail_png_leaves_zero_agentcut_thumb_dirs_on_success_and_failure(self) -> None:
        spec = script_to_spec("اختبار تنظيف مجلد الصورة المصغرة.\n\nمشهد ثانٍ قصير.\n\nخاتمة سريعة.")
        tmp_root = tempfile.gettempdir()
        before = set(glob.glob(os.path.join(tmp_root, "agentcut-thumb-*")))

        with tempfile.TemporaryDirectory() as out_dir:
            out_png = os.path.join(out_dir, "thumb.png")
            # 1. Mocked success path
            with (
                mock.patch("agentcut.multi_export.PLAYWRIGHT_AVAILABLE", True),
                mock.patch("agentcut.multi_export.capture_single_frame", return_value=(True, {"output": out_png})),
            ):
                ok, _ = render_thumbnail_png(spec, out_png)
            self.assertTrue(ok)
            after_ok = set(glob.glob(os.path.join(tmp_root, "agentcut-thumb-*")))
            self.assertEqual(after_ok - before, set())

            # 2. Mocked failure path
            with (
                mock.patch("agentcut.multi_export.PLAYWRIGHT_AVAILABLE", True),
                mock.patch("agentcut.multi_export.capture_single_frame", return_value=(False, {"code": "FAIL"})),
            ):
                ok2, _ = render_thumbnail_png(spec, out_png)
            self.assertFalse(ok2)
            after_fail = set(glob.glob(os.path.join(tmp_root, "agentcut-thumb-*")))
            self.assertEqual(after_fail - before, set())


class TestV4110LandscapeWatermarkAndDOMGuard(unittest.TestCase):
    def test_landscape_css_separates_watermark_from_caption_bar(self) -> None:
        spec = script_to_spec("مشهد أول.\n\nمشهد ثانٍ.\n\nمشهد ثالث.", format_name="landscape")
        timings = [{"id": sc["id"], "start": i * 3.0, "duration": 3.0, "words": []} for i, sc in enumerate(spec["scenes"])]
        html = build_video_html(spec, timings, embed_font=False)
        self.assertIn(".fmt-landscape .scene{padding:24px 54px 42px}", html)
        self.assertIn(".fmt-landscape .brand-watermark{bottom:8px;left:54px;font-size:16px}", html)
        self.assertIn("brand-watermark", DOM_INSPECT_JS)

    def test_analyze_dom_measurements_detects_watermark_caption_overlap(self) -> None:
        base_stage = {"left": 0, "top": 0, "right": 1280, "bottom": 720, "width": 1280, "height": 720}
        overlapping = {
            "stage": base_stage,
            "activeSceneId": "scene-s1",
            "caption": {
                "left": 54, "top": 620, "right": 1226, "bottom": 696,
                "width": 1172, "height": 76, "overflowX": "visible", "overflowY": "visible",
            },
            "watermark": {
                "left": 22, "top": 680, "right": 120, "bottom": 706,
                "width": 98, "height": 26, "overflowX": "visible", "overflowY": "visible",
            },
        }
        defects = analyze_dom_measurements("s1", overlapping)
        self.assertIn("watermark_caption_overlap", {d["code"] for d in defects})

        clean = {
            "stage": base_stage,
            "activeSceneId": "scene-s1",
            "caption": {
                "left": 54, "top": 604, "right": 1226, "bottom": 678,
                "width": 1172, "height": 74, "overflowX": "visible", "overflowY": "visible",
            },
            "watermark": {
                "left": 54, "top": 690, "right": 140, "bottom": 712,
                "width": 86, "height": 22, "overflowX": "visible", "overflowY": "visible",
            },
        }
        self.assertEqual(analyze_dom_measurements("s1", clean), [])


class TestV4110CleanTagsAndFullAssetBundle(unittest.TestCase):
    def test_clean_arabic_tags_filter_verbs_and_bare_years(self) -> None:
        script = (
            "كيف تولّد الأقمار الصناعية كهرباءها المستمرة وسط فراغ الفضاء؟\n\n"
            "تلتقط ألواحها الشمسية أشعة الشمس المباشرة في المدار بلا سحب.\n\n"
            "بدأ استخدامها عام 1958 وتطورت بحلول عام 2024 لتشغّل محطات كاملة.\n\n"
            "هكذا يبقي ضوء النجم الأقرب شبكات الأرض متصلة بلا انقطاع."
        )
        spec = script_to_spec(script)
        tags = _extract_clean_arabic_tags(spec)
        self.assertIn("الأقمار_الصناعية", tags)
        for bad in ("1958", "2024", "تولّد", "تولد", "تلتقط", "استخدامها", "بدأ", "تطورت"):
            self.assertNotIn(bad, tags)

    def test_publish_kit_includes_full_asset_bundle_with_zero_missing_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "wavs")
            os.makedirs(adir, exist_ok=True)
            _make_wav(os.path.join(adir, "s1.wav"), 220, 2.0)
            _make_wav(os.path.join(adir, "s2.wav"), 330, 2.4)
            _make_wav(os.path.join(adir, "s3.wav"), 440, 2.1)

            seen_targets: list[tuple[str, float | None]] = []

            def _fake_render(spec, out_path, **kwargs):
                seen_targets.append((str(spec.get("format", "vertical")), spec.get("target_duration")))
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with open(out_path, "wb") as fh:
                    fh.write(b"FAKE_MP4")
                return True, {"output": out_path, "frames": 30}

            script = (
                "كيف تعمل القطارات المغناطيسية بسرعة فائقة؟\n\n"
                "تطفو القطارات المغناطيسية فوق المسار دون احتكاك مباشر.\n\n"
                "فتختصر المسافات الطويلة بين المدن الكبرى."
            )
            out_mp4 = os.path.join(tmp, "maglev.mp4")
            with mock.patch("agentcut.autopilot.render_video", side_effect=_fake_render):
                ok, info = autopilot_produce(
                    script,
                    out_mp4,
                    tts_provider="audio-dir",
                    audio_dir=adir,
                    publish_kit=True,
                )
            self.assertTrue(ok, info)
            kit_files = info["publish_kit"]["files"]
            self.assertTrue(os.path.isfile(kit_files["bundle_zip"]))
            self.assertEqual(kit_files["bundle_missing_assets"], [])

            with zipfile.ZipFile(kit_files["bundle_zip"], "r") as zf:
                names = zf.namelist()
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["missing_assets"], [])
            self.assertIn("assets/s1.wav", names)
            self.assertIn("assets/s2.wav", names)
            self.assertIn("assets/s3.wav", names)

            # Landscape render received exact target_duration matching probed total duration
            land_targets = [td for fmt, td in seen_targets if fmt == "landscape"]
            self.assertEqual(len(land_targets), 1)
            self.assertAlmostEqual(land_targets[0], info["duration"], delta=0.01)

    def test_version_is_4110(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (4, 11))


if __name__ == "__main__":
    unittest.main()
