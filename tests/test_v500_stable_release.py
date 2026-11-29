"""Round 12 (AgentCut v5.0.0 Stable Release) verification tests:
- Clause-scoped non-overlapping Arabic tag bigrams (no cross-scene or overlapping junk pairs)
- _short_title never ends on dangling Arabic words like بدل or دون
- Complete 6-file exports/ inside project.bundle.zip (+ contact_sheet.png) with zero missing_assets
- README.md accurately documents v5.0.0, all 34 MCP tools, audio-dir, --strict-tts, Studio, and --publish-kit
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import tempfile
import unittest
import zipfile
from unittest import mock

import agentcut
from agentcut.autopilot import _extract_clean_arabic_tags, autopilot_produce
from agentcut.director_browser import _short_title, script_to_spec
from agentcut.server import TOOLS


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


def _make_tiny_mp4(path: str) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=navy:s=320x180:d=1.0",
            "-f", "lavfi", "-i", "sine=f=240:r=44100:d=1.0",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            "-shortest", path,
        ],
        check=True,
        capture_output=True,
    )


class TestV500TagsAndDanglingTitles(unittest.TestCase):
    def test_short_title_never_ends_on_badal_or_doon(self) -> None:
        atomic = (
            "كيف تقيس الساعات الذرية الزمن بدقة مذهلة لا تخطئ لآلاف السنين؟\n\n"
            "تعتمد الساعات الذرية على ذبذبات ذرات السيزيوم المستقرة بدل التروس الميكانيكية.\n\n"
            "وبفضل هذه الدقة المتناهية تعمل أنظمة الملاحة العالمية دون انحراف يذكر."
        )
        spec = script_to_spec(atomic)
        for sc in spec["scenes"]:
            last_word = sc["title"].split()[-1]
            self.assertNotIn(last_word, ("بدل", "دون", "بدون", "إلى", "في", "من", "على"))

        self.assertFalse(_short_title("تعتمد الساعات الذرية على ذبذبات ذرات السيزيوم المستقرة بدل التروس الميكانيكية", 9).endswith("بدل"))
        self.assertFalse(_short_title("وبفضل هذه الدقة المتناهية تعمل أنظمة الملاحة العالمية دون انحراف يذكر", 9).endswith("دون"))

    def test_clause_scoped_non_overlapping_arabic_tags(self) -> None:
        atomic = (
            "كيف تقيس الساعات الذرية الزمن بدقة مذهلة لا تخطئ لآلاف السنين؟\n\n"
            "تعتمد الساعات الذرية على ذبذبات ذرات السيزيوم المستقرة بدل التروس الميكانيكية.\n\n"
            "وبفضل هذه الدقة المتناهية تعمل أنظمة الملاحة العالمية دون انحراف يذكر."
        )
        spec = script_to_spec(atomic)
        tags = _extract_clean_arabic_tags(spec)
        self.assertIn("الساعات_الذرية", tags)
        self.assertIn("ذرات_السيزيوم", tags)
        self.assertIn("التروس_الميكانيكية", tags)
        self.assertTrue("أنظمة_الملاحة" in tags or "الملاحة_العالمية" in tags)
        for junk in ("الميكانيكية_وبفضل", "الذرية_الزمن", "الزمن_بدقة"):
            self.assertNotIn(junk, tags)


class TestV500CompleteBundleExportsAndContactSheet(unittest.TestCase):
    def test_publish_kit_bundle_contains_all_six_exports_and_contact_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = os.path.join(tmp, "wavs")
            os.makedirs(adir, exist_ok=True)
            _make_wav(os.path.join(adir, "s1.wav"), 220, 2.0)
            _make_wav(os.path.join(adir, "s2.wav"), 330, 2.2)
            _make_wav(os.path.join(adir, "s3.wav"), 440, 2.1)

            def _fake_render(spec, out_path, **kwargs):
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                _make_tiny_mp4(out_path)
                return True, {"output": out_path, "frames": 30}

            script = (
                "كيف تبحر الغواصات في الأعماق المظلمة دون نوافذ؟\n\n"
                "تستخدم الغواصات موجات السونار الصوتية لرسم خريطة قاع البحر بدقة.\n\n"
                "فتتحرك بأمان تام وسط ظلام المحيط العميق."
            )
            out_mp4 = os.path.join(tmp, "sub.mp4")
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
            self.assertTrue(os.path.isfile(kit_files["contact_sheet_png"]))
            self.assertTrue(os.path.isfile(kit_files["bundle_zip"]))
            self.assertEqual(kit_files["bundle_missing_assets"], [])

            with zipfile.ZipFile(kit_files["bundle_zip"], "r") as zf:
                names = set(zf.namelist())
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))

            self.assertEqual(manifest["missing_assets"], [])
            for required in (
                "exports/vertical_9x16.mp4",
                "exports/landscape_16x9.mp4",
                "exports/subtitles.srt",
                "exports/timeline.otio",
                "exports/metadata.json",
                "exports/contact_sheet.png",
            ):
                self.assertIn(required, names)
            self.assertTrue("exports/thumbnail.png" in names or "exports/thumbnail.html" in names)


class TestV500ReadmeAndVersion(unittest.TestCase):
    def test_readme_documents_v500_features_and_all_34_mcp_tools(self) -> None:
        repo_root = pathlib.Path(__file__).resolve().parent.parent
        readme = (repo_root / "README.md").read_text(encoding="utf-8")
        for needle in ("5.0.0", "34", "audio-dir", "--strict-tts", "--publish-kit", "studio_web.py", "/api/import/bundle"):
            self.assertIn(needle, readme)
        self.assertEqual(len(TOOLS), 34)
        for tool in TOOLS:
            self.assertIn(tool["name"], readme)

    def test_version_is_500(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (5, 0))


if __name__ == "__main__":
    unittest.main()
