"""Round 10 (AgentCut v4.10.0) verification tests:
- Director refinements: real event text per year in timeline (no commas), clock icon priority, sun priority over flame
- One-command --publish-kit (vertical 9:16 + landscape 16:9 + thumbnail + metadata.json + .srt + .otio)
- Studio Web POST /api/import/bundle round-trip (export -> import -> exact spec restored) + Path Traversal guard
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import agentcut
from agentcut.autopilot import autopilot_produce, build_publish_metadata
from agentcut.bundle import export_project_bundle, import_project_bundle
from agentcut.director_browser import script_to_spec
from agentcut.server import TOOLS
from agentcut.studio_web import build_studio_ui_html, handle_studio_api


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


class TestV4100DirectorTimelineAndIcons(unittest.TestCase):
    def test_timeline_extracts_real_event_text_without_commas_and_uses_clock(self) -> None:
        script = (
            "كيف تحولت صحراء المغرب إلى منارة عالمية للطاقة النظيفة؟\n\n"
            "في المغرب تمتد محطة نور للطاقة الشمسية فوق مساحة شاسعة قرب ورزازات.\n\n"
            "انطلقت المرحلة الأولى عام 2016 وتوسعت بحلول عام 2025 لتغذي مئات آلاف المنازل.\n\n"
            "هكذا تصنع الطاقة المتجددة مستقبلاً أكثر استدامة للمدن."
        )
        spec = script_to_spec(script)
        s2 = spec["scenes"][1]
        s3 = spec["scenes"][2]
        self.assertEqual(s2["icon"], "sun")
        self.assertEqual(s3["type"], "timeline")
        self.assertEqual(s3["icon"], "clock")
        items = s3.get("items") or []
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["tag"], "2016")
        self.assertEqual(items[1]["tag"], "2025")
        self.assertNotIn("مرحلة 2016", items[0]["text"])
        self.assertNotIn("مرحلة 2025", items[1]["text"])
        self.assertIn("المرحلة الأولى", items[0]["text"])
        self.assertIn("توسعت", items[1]["text"])


class TestV4100PublishKit(unittest.TestCase):
    def test_autopilot_publish_kit_produces_vertical_landscape_metadata_srt_otio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "wavs")
            os.makedirs(adir, exist_ok=True)
            _make_wav(os.path.join(adir, "s1.wav"), 220, 2.0)
            _make_wav(os.path.join(adir, "s2.wav"), 300, 2.5)
            _make_wav(os.path.join(adir, "s3.wav"), 380, 2.2)

            rendered_formats: list[str] = []

            def _fake_render(spec, out_path, **kwargs):
                rendered_formats.append(str(spec.get("format", "vertical")))
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with open(out_path, "wb") as fh:
                    fh.write(b"FAKE_MP4_" + str(spec.get("format", "")).encode("ascii"))
                return True, {"output": out_path, "frames": 30}

            script = (
                "كيف أصبحت الألواح الشمسية أرخص مصدر كهرباء في التاريخ؟\n\n"
                "بدأ تصنيعها التجاري عام 1954 وتضاعفت كفاءتها بحلول عام 2024 لتنافس الوقود التقليدي.\n\n"
                "اليوم تضيء الطاقة الشمسية ملايين المنازل حول العالم."
            )
            out_mp4 = os.path.join(tmp, "solar.mp4")
            with mock.patch("agentcut.autopilot.render_video", side_effect=_fake_render):
                ok, info = autopilot_produce(
                    script,
                    out_mp4,
                    tts_provider="audio-dir",
                    audio_dir=adir,
                    publish_kit=True,
                )
            self.assertTrue(ok, info)
            self.assertIn("vertical", rendered_formats)
            self.assertIn("landscape", rendered_formats)

            kit = info.get("publish_kit") or {}
            self.assertTrue(os.path.isdir(kit["dir"]))
            files = kit["files"]
            self.assertTrue(os.path.isfile(files["vertical_mp4"]))
            self.assertTrue(os.path.isfile(files["landscape_mp4"]))
            self.assertTrue(os.path.isfile(files["srt"]))
            self.assertTrue(os.path.isfile(files["otio"]))
            self.assertTrue(os.path.isfile(files["metadata_json"]))
            self.assertTrue(files["thumbnail_png"] or files["thumbnail_html"])

            with open(files["metadata_json"], "r", encoding="utf-8") as mfh:
                meta = json.load(mfh)
            self.assertEqual(meta["schema"], "agentcut.publish_metadata.v1")
            self.assertTrue(meta["title"])
            self.assertIn("الفصول:", meta["description"])
            self.assertEqual(len(meta["chapters"]), 3)
            self.assertEqual(meta["chapters"][0]["time"], "00:00")
            self.assertGreaterEqual(len(meta["tags"]), 4)

    def test_mcp_autopilot_tool_exposes_publish_kit(self) -> None:
        ap_tool = next(t for t in TOOLS if t["name"] == "autopilot_produce")
        self.assertIn("publish_kit", ap_tool["inputSchema"]["properties"])


class TestV4100StudioBundleImportRoundTrip(unittest.TestCase):
    def test_export_then_import_bundle_round_trip_and_path_guard(self) -> None:
        html = build_studio_ui_html()
        self.assertIn("importBundle", html)
        self.assertIn("/api/import/bundle", html)

        orig_spec = script_to_spec(
            "مقدمة اختبار الاستيراد.\n\n"
            "انطلقت التجربة عام 2010 وتوسعت عام 2025 في عدة مدن.\n\n"
            "خاتمة واضحة للتجربة."
        )
        with tempfile.TemporaryDirectory() as tmp:
            old_root = os.environ.get("AGENTCUT_STUDIO_ROOT")
            os.environ["AGENTCUT_STUDIO_ROOT"] = tmp
            try:
                c_exp, r_exp = handle_studio_api(
                    "POST",
                    "/api/export/bundle",
                    {"spec": orig_spec, "output_path": "roundtrip.bundle.zip"},
                )
                self.assertEqual(c_exp, 200)
                self.assertTrue(r_exp["ok"])

                c_imp, r_imp = handle_studio_api(
                    "POST",
                    "/api/import/bundle",
                    {"bundle_path": "roundtrip.bundle.zip"},
                )
                self.assertEqual(c_imp, 200)
                self.assertTrue(r_imp["ok"])
                self.assertEqual(r_imp["spec"]["id"], orig_spec["id"])
                self.assertEqual(
                    [sc["title"] for sc in r_imp["spec"]["scenes"]],
                    [sc["title"] for sc in orig_spec["scenes"]],
                )
                self.assertEqual(len(r_imp["timings"]), len(orig_spec["scenes"]))
                self.assertIn("window.setTime", r_imp["html"])

                # Path Traversal MUST be blocked
                c_blk, r_blk = handle_studio_api(
                    "POST",
                    "/api/import/bundle",
                    {"bundle_path": "../../etc/passwd"},
                )
                self.assertEqual(c_blk, 400)
                self.assertEqual(r_blk["code"], "PATH_TRAVERSAL_BLOCKED")
            finally:
                if old_root is None:
                    os.environ.pop("AGENTCUT_STUDIO_ROOT", None)
                else:
                    os.environ["AGENTCUT_STUDIO_ROOT"] = old_root

    def test_version_is_4100(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (4, 10))


if __name__ == "__main__":
    unittest.main()
