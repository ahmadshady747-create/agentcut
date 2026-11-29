"""Round 7 (AgentCut v4.7.0) verification tests:
- Loud TTS fallback diagnostics, --strict-tts hard failure, and edge-tts word_timings persistence
- Sequential SRT overlap normalization with j_cut (prev_end <= next_start - 10ms)
- Flexible "من X% [<=4 words] إلى Y% [<=4 words]" bar extractor & final-% primary stat
- Real getBoundingClientRect DOM layout inspection (analyze_dom_measurements + inspect_dom_layout + auto_heal_spec)
- Full 34-tool MCP server expansion
- Declarative plugins.py, portable bundle.py, sequential batch.py, and new CLI commands
"""
from __future__ import annotations

import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import agentcut
from agentcut.__main__ import main as cli_main
from agentcut.autopilot import autopilot_produce, export_spec_srt, normalize_srt_cues
from agentcut.batch import batch_produce, load_batch_jobs
from agentcut.bundle import export_project_bundle, inspect_project_bundle
from agentcut.director_browser import script_to_spec
from agentcut.plugins import (
    get_plugin,
    list_plugins,
    load_plugins_from_dir,
    register_custom_brand_kit,
    register_custom_icon,
    register_scene_template,
    unregister_plugin,
)
from agentcut.server import TOOLS, dispatch_tool
from agentcut.tts import synthesize_speech
from agentcut.visual_qc import (
    DOM_INSPECT_JS,
    analyze_dom_measurements,
    auto_heal_spec,
    inspect_dom_layout,
)


class TestV470LoudTTSAndAlignment(unittest.TestCase):
    def test_strict_tts_aborts_cleanly_when_edge_tts_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_mp3 = os.path.join(tmp, "s1.mp3")
            with mock.patch("agentcut.tts._HAS_EDGE_TTS", False), mock.patch("agentcut.autopilot.PLAYWRIGHT_AVAILABLE", True):
                res = synthesize_speech("اختبار الصوت الصارم", out_mp3, strict=True)
            self.assertIn("error", res)
            self.assertEqual(res["code"], "STRICT_TTS_FAILED")
            self.assertEqual(res["tts_mode"], "failed")
            self.assertFalse(os.path.isfile(out_mp3))

    def test_offline_fallback_reports_mode_and_reason_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_mp4 = os.path.join(tmp, "out.mp4")
            err_buf = io.StringIO()
            with (
                mock.patch("agentcut.tts._HAS_EDGE_TTS", False),
                mock.patch("agentcut.tts.shutil.which", return_value=None),
                mock.patch(
                    "agentcut.autopilot.render_video",
                    return_value=(True, {"output": out_mp4, "frames": 30}),
                ),
                redirect_stderr(err_buf),
            ):
                ok, info = autopilot_produce(
                    "لماذا لا يفسد العسل الطبيعي حتى بعد آلاف السنين؟ لأن رطوبته تنخفض من 80% في الرحيق إلى 17% فقط بعد نضجه.",
                    out_mp4,
                    strict_tts=False,
                )
            self.assertTrue(ok)
            self.assertEqual(info["tts_mode"], "offline_fallback")
            self.assertTrue(len(info["tts_fallback_scenes"]) >= 1)
            self.assertEqual(info["tts_fallback_reason"], "edge_tts_not_installed")
            self.assertTrue(len(info["warnings"]) >= 1)
            self.assertIn("[AgentCut WARNING]", err_buf.getvalue())

    def test_autopilot_strict_tts_fails_cleanly_on_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_mp4 = os.path.join(tmp, "strict.mp4")
            with mock.patch("agentcut.tts._HAS_EDGE_TTS", False), mock.patch("agentcut.autopilot.PLAYWRIGHT_AVAILABLE", True):
                ok, info = autopilot_produce(
                    "اختبار صارم لمحرك الصوت العربي.",
                    out_mp4,
                    strict_tts=True,
                )
            self.assertFalse(ok)
            self.assertEqual(info["code"], "STRICT_TTS_FAILED")
            self.assertEqual(info["tts_mode"], "failed")

    def test_edge_tts_word_timings_persisted_without_deepgram(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_mp4 = os.path.join(tmp, "edge.mp4")

            def _fake_edge_tts(text: str, output_audio: str, **kwargs):
                os.makedirs(os.path.dirname(output_audio), exist_ok=True)
                with open(output_audio, "wb") as fh:
                    fh.write(b"ID3FAKE")
                toks = text.split()
                wt = [{"word": w, "start": round(i * 0.3, 3), "end": round((i + 1) * 0.3, 3)} for i, w in enumerate(toks)]
                return {
                    "audio": output_audio,
                    "duration": round(len(toks) * 0.3, 3),
                    "word_timings": wt,
                    "fallback": False,
                    "tts_mode": "edge_tts",
                    "fallback_reason": None,
                }

            with (
                mock.patch("agentcut.autopilot.synthesize_speech", side_effect=_fake_edge_tts),
                mock.patch("agentcut.flat_reels.probe_audio_duration", return_value=2.4),
                mock.patch(
                    "agentcut.autopilot.render_video",
                    return_value=(True, {"output": out_mp4, "frames": 60}),
                ),
            ):
                ok, info = autopilot_produce(
                    "لماذا تلمع النجوم ليلاً؟ لأن الضوء يسافر ملايين الكيلومترات حتى يصل لأعيننا.",
                    out_mp4,
                    deepgram_api_key=None,
                )
            self.assertTrue(ok)
            self.assertEqual(info["tts_mode"], "edge_tts")
            self.assertEqual(info["alignment_mode"], "edge_tts")
            self.assertGreaterEqual(info["edge_tts_aligned_scenes"], 1)
            with open(info["spec_path"], "r", encoding="utf-8") as fh:
                spec_saved = json.load(fh)
            for sc in spec_saved["scenes"]:
                self.assertTrue(sc.get("words", "").endswith(".words.json"))
                self.assertTrue(os.path.isfile(os.path.join(info["work_dir"], sc["words"])))


class TestV470SRTOverlapAndFlexibleBars(unittest.TestCase):
    def test_normalize_srt_cues_eliminates_j_cut_overlap(self) -> None:
        raw = [
            {"start": 0.0, "end": 1.9, "text": "لماذا لا يفسد العسل"},
            {"start": 1.9, "end": 3.78, "text": "الطبيعي حتى بعد آلاف السنين؟"},
            # 120ms j_cut overlap: starts at 3.660 before previous ended at 3.780
            {"start": 3.66, "end": 5.5, "text": "لأن رطوبته تنخفض من 80%"},
        ]
        norm = normalize_srt_cues(raw, min_gap_sec=0.01)
        self.assertEqual(len(norm), 3)
        for prev, curr in zip(norm, norm[1:]):
            self.assertLessEqual(prev["end"], curr["start"] - 0.01 + 1e-6)
            self.assertGreaterEqual(prev["end"] - prev["start"], 0.15 - 1e-6)

    def test_export_spec_srt_produces_monotonic_non_overlapping_timestamps(self) -> None:
        spec = {"id": "jcut", "scenes": [{"id": "s1", "text": "أ ب ج د"}, {"id": "s2", "text": "هـ و ز ح"}]}
        timings = [
            {
                "id": "s1",
                "start": 0.0,
                "duration": 3.78,
                "words": [
                    {"word": "أ", "start": 0.0, "end": 0.9},
                    {"word": "ب", "start": 0.9, "end": 1.8},
                    {"word": "ج", "start": 1.8, "end": 2.8},
                    {"word": "د", "start": 2.8, "end": 3.78},
                ],
            },
            {
                "id": "s2",
                "start": 3.78,
                "audio_start": 3.66,
                "j_cut": 0.12,
                "duration": 4.0,
                "words": [
                    {"word": "هـ", "start": 3.66, "end": 4.6},
                    {"word": "و", "start": 4.6, "end": 5.6},
                    {"word": "ز", "start": 5.6, "end": 6.6},
                    {"word": "ح", "start": 6.6, "end": 7.66},
                ],
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            srt_out = os.path.join(tmp, "out.srt")
            ok, info = export_spec_srt(spec, timings, srt_out)
            self.assertTrue(ok)
            self.assertEqual(info["cues"], 2)
            content = open(srt_out, "r", encoding="utf-8").read()
            ts_pairs = re.findall(r"(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)", content)
            self.assertEqual(len(ts_pairs), 2)

            def _to_ms(t: str) -> int:
                h, m, rest = t.split(":")
                s, ms = rest.split(",")
                return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)

            self.assertLessEqual(_to_ms(ts_pairs[0][1]), _to_ms(ts_pairs[1][0]) - 10)

    def test_flexible_from_to_bar_extractor_with_descriptive_phrases(self) -> None:
        honey = (
            "لماذا لا يفسد العسل الطبيعي حتى بعد آلاف السنين؟ "
            "لأن رطوبته تنخفض من 80% في الرحيق إلى 17% فقط بعد نضجه، "
            "فلا تجد البكتيريا ماءً تعيش فيه، فتبقى الجرة صالحة للأكل قروناً كاملة."
        )
        spec = script_to_spec(honey)
        stat_sc = next(sc for sc in spec["scenes"] if sc["type"] == "statistic")
        self.assertEqual(stat_sc["stat"]["value"], "17%")
        bars = stat_sc.get("bars") or []
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0]["label"], "في الرحيق")
        self.assertEqual(bars[0]["display"], "80%")
        self.assertEqual(bars[1]["label"], "بعد نضجه")
        self.assertEqual(bars[1]["display"], "17%")


class TestV470VisualQADOMAndAutoHeal(unittest.TestCase):
    def test_dom_inspect_js_uses_get_bounding_client_rect(self) -> None:
        self.assertIn("getBoundingClientRect", DOM_INSPECT_JS)

    def test_analyze_dom_measurements_detects_overflow_clipping_and_overlap(self) -> None:
        bad_meas = {
            "stage": {"left": 0, "top": 0, "right": 720, "bottom": 1280, "width": 720, "height": 1280},
            "activeSceneId": "scene-s1",
            "title": {
                "left": -10, "top": 80, "right": 740, "bottom": 420,
                "width": 750, "height": 340,
                "scrollWidth": 780, "clientWidth": 720,
                "scrollHeight": 390, "clientHeight": 340,
            },
            "card": {
                "left": 40, "top": 400, "right": 680, "bottom": 1060,
                "width": 640, "height": 660,
                "scrollWidth": 640, "clientWidth": 640,
                "scrollHeight": 660, "clientHeight": 660,
            },
            "caption": {
                "left": 40, "top": 1040, "right": 680, "bottom": 1180,
                "width": 640, "height": 140,
                "scrollWidth": 640, "clientWidth": 640,
                "scrollHeight": 140, "clientHeight": 140,
            },
        }
        defects = analyze_dom_measurements("s1", bad_meas)
        codes = {d["code"] for d in defects}
        self.assertIn("horizontal_overflow", codes)
        self.assertIn("text_clipping", codes)
        self.assertIn("title_card_overlap", codes)
        self.assertIn("caption_card_overlap", codes)

    def test_inspect_dom_layout_and_auto_heal_spec(self) -> None:
        bad_spec = {
            "id": "qa-heal-test",
            "brand_kit": "tab_ezzay",
            "scenes": [
                {
                    "id": "s1",
                    "type": "statistic",
                    "narration": "s1.mp3",
                    "text": "عنوان طويل جداً يتجاوز كل الحدود المعقولة في شاشة الفيديو العمودية المخصصة للعرض السريع اليوم",
                    "title": "عنوان طويل جداً يتجاوز كل الحدود المعقولة في شاشة الفيديو العمودية المخصصة للعرض السريع اليوم",
                    "stat": {"value": "50%", "label": ""},
                    "bars": [
                        {"label": "أ", "value": 80, "display": "80%"},
                        {"label": "ب", "value": 60, "display": "60%"},
                        {"label": "ج", "value": 40, "display": "40%"},
                        {"label": "د", "value": 20, "display": "20%"},
                    ],
                }
            ],
        }
        audit = inspect_dom_layout(bad_spec)
        self.assertFalse(audit["ok"])
        self.assertGreaterEqual(audit["defect_count"], 2)

        healed, report = auto_heal_spec(bad_spec)
        self.assertTrue(report["healed"])
        self.assertLess(report["defects_after"], report["defects_before"])
        self.assertLessEqual(len(healed["scenes"][0]["bars"]), 3)
        self.assertLessEqual(len(healed["scenes"][0]["title"].split()), 7)


class TestV470MCPPluginsBundleBatch(unittest.TestCase):
    def test_mcp_server_exposes_34_tools_and_dispatches_new_tools(self) -> None:
        self.assertEqual(len(TOOLS), 34)
        names = {t["name"] for t in TOOLS}
        for req in (
            "polish_script",
            "synthesize_speech",
            "list_tts_voices",
            "align_audio",
            "inspect_dom_layout",
            "auto_heal_spec",
            "resolve_media",
            "list_geo_countries",
            "manage_plugins",
            "export_project_bundle",
            "batch_produce",
        ):
            self.assertIn(req, names)

        r_pol = dispatch_tool("polish_script", {"script_text": "[موسيقى]   مرحباً   بالعالم!  "})
        self.assertTrue(r_pol["ok"])
        self.assertIn("مرحباً", r_pol["cleaned_text"])

        r_geo = dispatch_tool("list_geo_countries", {})
        self.assertTrue(r_geo["ok"])
        self.assertGreaterEqual(r_geo["country_count"], 30)

        r_voices = dispatch_tool("list_tts_voices", {"language_prefix": "ar"})
        self.assertTrue(r_voices["ok"])
        self.assertGreaterEqual(r_voices["count"], 1)

    def test_plugins_registry_and_directory_loader(self) -> None:
        meta = register_custom_brand_kit("v470_test_kit", {"palette": "dark", "brand": "اختبار"})
        self.assertEqual(meta["name"], "v470_test_kit")
        self.assertIsNotNone(get_plugin("brand_kit:v470_test_kit"))

        register_custom_icon("v470_star", '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>')
        register_scene_template("v470_tpl", {"layout": "scale"}, base_type="statistic")
        self.assertGreaterEqual(list_plugins()["count"], 3)

        with tempfile.TemporaryDirectory() as tmp:
            pfile = os.path.join(tmp, "custom_kit.json")
            with open(pfile, "w", encoding="utf-8") as fh:
                json.dump({"kind": "brand_kit", "name": "dir_loaded_kit", "config": {"palette": "editorial"}}, fh)
            ok, info = load_plugins_from_dir(tmp)
            self.assertTrue(ok)
            self.assertIn("brand_kit:dir_loaded_kit", info["loaded"])

        self.assertTrue(unregister_plugin("v470_test_kit"))
        self.assertTrue(unregister_plugin("v470_star"))
        self.assertTrue(unregister_plugin("v470_tpl"))
        self.assertTrue(unregister_plugin("dir_loaded_kit"))

    def test_portable_project_bundle_export_and_inspect(self) -> None:
        spec = script_to_spec("لماذا السماء زرقاء؟ لأن الغلاف الجوي يشتت الضوء الأزرق بقوة.")
        with tempfile.TemporaryDirectory() as tmp:
            fake_srt = os.path.join(tmp, "sample.srt")
            open(fake_srt, "w", encoding="utf-8").write("1\n00:00:00,000 --> 00:00:02,000\nمرحباً\n")
            out_zip = os.path.join(tmp, "project.bundle.zip")
            ok, info = export_project_bundle(spec, out_zip, srt_path=fake_srt)
            self.assertTrue(ok)
            self.assertTrue(os.path.isfile(out_zip))
            self.assertGreaterEqual(info["file_count"], 4)

            ok_i, insp = inspect_project_bundle(out_zip)
            self.assertTrue(ok_i)
            self.assertTrue(insp["valid"])
            self.assertEqual(insp["schema"], "agentcut.bundle.v1")
            self.assertIn("preview.html", insp["files"])
            self.assertIn("exports/sample.srt", insp["files"])

    def test_batch_produce_and_cli_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = os.path.join(tmp, "jobs.jsonl")
            with open(manifest, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "j1", "script_text": "الفيديو الأول القصير للتجربة."}) + "\n")
                fh.write(json.dumps({"id": "j2", "script_text": "الفيديو الثاني القصير للتجربة."}) + "\n")
            loaded = load_batch_jobs(manifest)
            self.assertEqual(len(loaded), 2)

            def _fake_render(spec, out_mp4, **kwargs):
                os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
                open(out_mp4, "wb").write(b"FAKE_MP4")
                return True, {"output": out_mp4, "frames": 30}

            out_dir = os.path.join(tmp, "batch_out")
            with (
                mock.patch("agentcut.tts._HAS_EDGE_TTS", False),
                mock.patch("agentcut.autopilot.PLAYWRIGHT_AVAILABLE", True),
                mock.patch("agentcut.autopilot.render_video", side_effect=_fake_render),
                redirect_stderr(io.StringIO()),
            ):
                ok, report = batch_produce(manifest, out_dir, export_bundles=True)
            self.assertTrue(ok)
            self.assertEqual(report["succeeded"], 2)
            self.assertEqual(report["failed"], 0)
            self.assertTrue(os.path.isfile(report["report_path"]))
            self.assertTrue(os.path.isfile(report["results"][0]["bundle_zip"]))

            # CLI smoke: plugins + autopilot --strict-tts
            out_buf = io.StringIO()
            with redirect_stdout(out_buf):
                rc = cli_main(["plugins"])
            self.assertEqual(rc, 0)
            self.assertIn("builtin_brand_kits", out_buf.getvalue())

            script_file = os.path.join(tmp, "s.txt")
            open(script_file, "w", encoding="utf-8").write("نص تجريبي قصير.")
            out_buf2 = io.StringIO()
            with mock.patch("agentcut.tts._HAS_EDGE_TTS", False), mock.patch("agentcut.autopilot.PLAYWRIGHT_AVAILABLE", True), redirect_stdout(out_buf2):
                rc2 = cli_main(["autopilot", script_file, os.path.join(tmp, "x.mp4"), "--strict-tts"])
            self.assertEqual(rc2, 1)
            self.assertIn("STRICT_TTS_FAILED", out_buf2.getvalue())

    def test_version_is_470(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (4, 7))


if __name__ == "__main__":
    unittest.main()
