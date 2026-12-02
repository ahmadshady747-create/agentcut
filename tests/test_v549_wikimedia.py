"""v5.49.0 tests: Wikimedia Commons image search wired into autopilot."""
from __future__ import annotations

import io
import os
import pathlib
import tempfile
import unittest
from unittest import mock

import agentcut
from agentcut import __main__ as cli_main
from agentcut import autopilot, director_browser, media_resolver


class _FakeHTTPResponse:
    def __init__(self, payload: bytes, headers: dict[str, str] | None = None):
        self._buf = io.BytesIO(payload)
        self.headers = headers or {}

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *args) -> bool:
        return False


class TestV549Wikimedia(unittest.TestCase):
    def test_version_bumped_to_5_49_0(self):
        self.assertEqual(agentcut.__version__, "5.49.0")
        ver_file = pathlib.Path(__file__).resolve().parent.parent / "VERSION"
        self.assertEqual(ver_file.read_text(encoding="utf-8").strip(), "5.49.0")

    def test_director_sets_media_query_for_icon_and_latin_and_skips_data_scenes(self):
        script = (
            "فنجان القهوة الصباحية ينشط الذهن منذ اللحظة الأولى.\n\n"
            "ارتفعت الإنتاجية بنسبة 45% خلال ستة أشهر فقط.\n\n"
            "تحدث Schacht عن خطة اقتصادية جريئة لإعادة الإعمار.\n\n"
            "في النهاية القراءة اليومية تصنع الفارق الحقيقي."
        )
        spec = director_browser.script_to_spec(script)
        scenes = spec["scenes"]
        self.assertEqual(len(scenes), 4)

        # s1: intro with coffee icon -> curated icon query "coffee"
        self.assertEqual(scenes[0]["type"], "intro")
        self.assertEqual(scenes[0]["icon"], "coffee")
        self.assertEqual(scenes[0].get("media_query"), "coffee")

        # s2: statistic data scene -> NEVER sets media_query
        self.assertEqual(scenes[1]["type"], "statistic")
        self.assertNotIn("media_query", scenes[1])

        # s3: concept with Latin proper noun "Schacht" -> "Schacht"
        self.assertEqual(scenes[2]["type"], "concept")
        self.assertEqual(scenes[2].get("media_query"), "Schacht")

        # s4: conclusion does NOT call _image_or_icon -> NEVER sets media_query
        self.assertEqual(scenes[3]["type"], "conclusion")
        self.assertNotIn("media_query", scenes[3])

    def test_director_skips_chart_scenes_and_respects_existing_image_or_explicit_query(self):
        chart_script = (
            "مقدمة عن الكاميرا والعدسات الحديثة.\n\n"
            "تتوزع مصادر الطاقة بين 50% شمسية و30% رياح و20% مياه.\n\n"
            "خلاصة تجربة التصوير."
        )
        spec = director_browser.script_to_spec(chart_script)
        chart_scenes = [s for s in spec["scenes"] if s["type"].startswith("chart")]
        self.assertTrue(chart_scenes, "Expected a chart_donut scene")
        for cs in chart_scenes:
            self.assertNotIn("media_query", cs)

        # Direct helper checks: (a) explicit media_query preserved, existing image blocks media_query
        explicit_scene = {"type": "concept", "text": "Moon", "icon": "book", "media_query": "custom query"}
        self.assertEqual(director_browser._derive_media_query(explicit_scene), "custom query")

        has_image_scene = {"type": "intro", "text": "Moon", "icon": "book", "image": "already.jpg"}
        self.assertIsNone(director_browser._derive_media_query(has_image_scene))

    def test_resolve_spec_media_offline_records_skipped_and_sets_no_image(self):
        spec = {
            "id": "offline-test",
            "scenes": [
                {
                    "id": "s1",
                    "type": "intro",
                    "icon": "coffee",
                    "media_query": "coffee",
                    "text": "القهوة الصباحية.",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            resolved, report = media_resolver.resolve_spec_media(
                spec, base_dir=td, cache_dir=td, allow_network=False
            )
            self.assertNotIn("image", resolved["scenes"][0])
            self.assertEqual(len(report["network_queries"]), 1)
            self.assertTrue(report["network_queries"][0].get("skipped_offline"))
            self.assertEqual(report["network_queries"][0].get("query"), "coffee")

    def test_resolve_spec_media_mocked_search_and_download_sets_local_path(self):
        fake_url = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Coffee_Cup.jpg"
        fake_bytes = b"\xff\xd8\xff\xe0" + b"FAKEJPEGDATA" * 16
        spec = {
            "id": "online-test",
            "scenes": [
                {
                    "id": "s1",
                    "type": "intro",
                    "icon": "coffee",
                    "media_query": "coffee",
                    "text": "القهوة الصباحية.",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(media_resolver, "search_wikimedia_image", return_value=fake_url) as m_search,
                mock.patch.object(
                    media_resolver.urllib.request,
                    "urlopen",
                    return_value=_FakeHTTPResponse(fake_bytes, {"Content-Length": str(len(fake_bytes))}),
                ) as m_open,
            ):
                resolved, report = media_resolver.resolve_spec_media(
                    spec, base_dir=td, cache_dir=td, allow_network=True
                )
            m_search.assert_called_once_with("coffee")
            m_open.assert_called_once()
            img_path = resolved["scenes"][0].get("image")
            self.assertIsInstance(img_path, str)
            self.assertTrue(os.path.isfile(img_path))
            self.assertIn(os.path.join(td, "wikimedia"), img_path)
            self.assertTrue(img_path.endswith(".jpg"))
            self.assertEqual(pathlib.Path(img_path).read_bytes(), fake_bytes)
            self.assertEqual(report["network_queries"][0]["local_path"], img_path)
            self.assertEqual(report["network_queries"][0]["url"], fake_url)

    def test_resolve_spec_media_download_oversized_keeps_remote_url(self):
        fake_url = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Huge.png"
        spec = {
            "id": "huge-test",
            "scenes": [{"id": "s1", "type": "concept", "icon": "camera", "media_query": "camera"}],
        }
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(media_resolver, "search_wikimedia_image", return_value=fake_url),
                mock.patch.object(
                    media_resolver.urllib.request,
                    "urlopen",
                    return_value=_FakeHTTPResponse(b"x", {"Content-Length": str(9 * 1024 * 1024)}),
                ),
            ):
                resolved, report = media_resolver.resolve_spec_media(
                    spec, base_dir=td, cache_dir=td, allow_network=True
                )
            self.assertEqual(resolved["scenes"][0].get("image"), fake_url)
            self.assertTrue(report["network_queries"][0].get("download_skipped"))

    def test_resolve_spec_media_lookup_failure_leaves_scene_unchanged(self):
        spec = {
            "id": "fail-test",
            "scenes": [
                {
                    "id": "s1",
                    "type": "concept",
                    "icon": "book",
                    "media_query": "books",
                    "text": "الكتاب خير جليس.",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(
                media_resolver, "search_wikimedia_image", side_effect=RuntimeError("network down")
            ):
                resolved, report = media_resolver.resolve_spec_media(
                    spec, base_dir=td, cache_dir=td, allow_network=True
                )
            sc = resolved["scenes"][0]
            self.assertNotIn("image", sc)
            self.assertEqual(sc["icon"], "book")
            self.assertIn("media_query:books", report["missing"])
            self.assertIn("network down", report["network_queries"][0].get("error", ""))

    def test_cli_wikimedia_flag_reaches_autopilot_produce(self):
        captured: dict = {}

        def _fake_autopilot(*args, **kwargs):
            captured["args"] = args
            captured["kwargs"] = kwargs
            return True, {"output": args[1], "wikimedia": {"network_queries": []}}

        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "out.mp4")
            with mock.patch.object(autopilot, "autopilot_produce", side_effect=_fake_autopilot):
                rc_on = cli_main.main(["autopilot", "نص تجريبي عن القهوة.", out_mp4, "--wikimedia"])
            self.assertEqual(rc_on, 0)
            self.assertTrue(captured["kwargs"].get("wikimedia"))

            captured.clear()
            with mock.patch.object(autopilot, "autopilot_produce", side_effect=_fake_autopilot):
                rc_off = cli_main.main(["autopilot", "نص تجريبي عن القهوة.", out_mp4])
            self.assertEqual(rc_off, 0)
            self.assertFalse(captured["kwargs"].get("wikimedia"))

    def test_autopilot_produce_gates_resolve_spec_media_on_wikimedia_flag(self):
        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "demo.mp4")
            fake_report = {"resolved": [], "missing": [], "pdf_pages": [], "network_queries": [{"query": "coffee"}]}

            def _fake_tts(_text, nar_path, **_kw):
                pathlib.Path(nar_path).write_bytes(b"RIFF" + b"\x00" * 64)
                return {"audio_path": nar_path, "tts_mode": "audio_dir", "fallback": False}

            def _fake_timings(spec, _base_dir):
                return (
                    [{"id": s["id"], "start": 0.0, "duration": 2.0, "words": []} for s in spec["scenes"]],
                    2.0 * len(spec["scenes"]),
                    [],
                )

            def _fake_render(_spec, out_path, **_kw):
                pathlib.Path(out_path).write_bytes(b"mp4")
                return True, {"output": out_path}

            with (
                mock.patch.object(autopilot, "resolve_spec_media", side_effect=lambda sp, **kw: (sp, fake_report)) as m_res,
                mock.patch.object(autopilot, "synthesize_speech", side_effect=_fake_tts),
                mock.patch.object(autopilot, "compute_scene_timings", side_effect=_fake_timings),
                mock.patch.object(autopilot, "render_video", side_effect=_fake_render),
            ):
                ok_off, info_off = autopilot.autopilot_produce(
                    "القهوة الصباحية تنشط الدماغ.", out_mp4, export_srt=False, wikimedia=False
                )
                self.assertTrue(ok_off)
                m_res.assert_not_called()
                self.assertIsNone(info_off.get("wikimedia"))

                ok_on, info_on = autopilot.autopilot_produce(
                    "القهوة الصباحية تنشط الدماغ.", out_mp4, export_srt=False, wikimedia=True
                )
                self.assertTrue(ok_on)
                m_res.assert_called_once()
                self.assertTrue(m_res.call_args.kwargs.get("allow_network"))
                self.assertEqual(info_on.get("wikimedia"), fake_report)


if __name__ == "__main__":
    unittest.main()
