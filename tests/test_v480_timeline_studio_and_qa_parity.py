"""Round 8 (AgentCut v4.8.0) verification tests:
- Real overflow-aware DOM inspection (zero false-positive text_clipping on overflow: visible)
- Parity between live Chromium DOM rules and static fallback (too_many_bars > 3, title_too_long > 12)
- Visual refinements: _short_title 10-word preservation & no dangling prepositions, leaf icon + negation-aware trend_up
- Interactive Timeline Editor in studio_web.py (UI + /api/scenes/reorder, /api/scene/update, /api/qa, /api/auto-heal, /api/export/srt, /api/export/otio + Path Traversal guards)
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest

import agentcut
from agentcut.director_browser import _short_title, script_to_spec
from agentcut.studio_web import build_studio_ui_html, handle_studio_api
from agentcut.visual_qc import (
    DOM_INSPECT_JS,
    analyze_dom_measurements,
    auto_heal_spec,
    inspect_dom_layout,
)


class TestV480VisualQAParityAndRefinements(unittest.TestCase):
    def test_dom_inspect_js_reads_overflow_and_bar_count(self) -> None:
        self.assertIn("overflowX", DOM_INSPECT_JS)
        self.assertIn("overflowY", DOM_INSPECT_JS)
        self.assertIn("barCount", DOM_INSPECT_JS)
        self.assertIn("titleWordCount", DOM_INSPECT_JS)

    def test_visible_overflow_does_not_trigger_false_positive_text_clipping(self) -> None:
        # Simulates live Chromium Cairo typography where scrollHeight > clientHeight on overflow: visible
        clean_chromium_meas = {
            "stage": {"left": 0, "top": 0, "right": 720, "bottom": 1280, "width": 720, "height": 1280},
            "activeSceneId": "scene-s2",
            "title": {
                "left": 48, "top": 140, "right": 672, "bottom": 260,
                "width": 624, "height": 120,
                "scrollWidth": 624, "clientWidth": 624,
                "scrollHeight": 135, "clientHeight": 120,
                "overflowX": "visible", "overflowY": "visible",
                "wordCount": 8,
            },
            "card": {
                "left": 44, "top": 420, "right": 676, "bottom": 960,
                "width": 632, "height": 540,
                "scrollWidth": 632, "clientWidth": 632,
                "scrollHeight": 540, "clientHeight": 540,
                "overflowX": "visible", "overflowY": "visible",
            },
            "bigstat": {
                "left": 120, "top": 460, "right": 600, "bottom": 684,
                "width": 480, "height": 224,
                "scrollWidth": 480, "clientWidth": 480,
                "scrollHeight": 322, "clientHeight": 224,
                "overflowX": "visible", "overflowY": "visible",
            },
            "caption": {
                "left": 48, "top": 1060, "right": 672, "bottom": 1150,
                "width": 624, "height": 90,
                "scrollWidth": 624, "clientWidth": 624,
                "scrollHeight": 90, "clientHeight": 90,
                "overflowX": "visible", "overflowY": "visible",
            },
            "barCount": 2,
            "titleWordCount": 8,
        }
        defects = analyze_dom_measurements("s2", clean_chromium_meas)
        self.assertEqual(defects, [])

    def test_hidden_overflow_and_density_guards_detected_and_healed(self) -> None:
        bad_chromium_meas = {
            "stage": {"left": 0, "top": 0, "right": 720, "bottom": 1280, "width": 720, "height": 1280},
            "activeSceneId": "scene-s1",
            "title": {
                "left": 48, "top": 140, "right": 672, "bottom": 260,
                "width": 624, "height": 120,
                "scrollWidth": 624, "clientWidth": 624,
                "scrollHeight": 180, "clientHeight": 120,
                "overflowX": "visible", "overflowY": "hidden",
                "wordCount": 15,
            },
            "barCount": 4,
            "titleWordCount": 15,
        }
        defects = analyze_dom_measurements("s1", bad_chromium_meas)
        codes = {d["code"] for d in defects}
        self.assertIn("text_clipping", codes)
        self.assertIn("too_many_bars", codes)
        self.assertIn("title_too_long", codes)

        # Static path parity + full auto-heal to 0 defects
        bad_spec = {
            "id": "v480-heal",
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
        audit_static = inspect_dom_layout(bad_spec, force_static=True)
        self.assertFalse(audit_static["ok"])
        healed, report = auto_heal_spec(bad_spec, force_static=True)
        self.assertTrue(report["healed"])
        self.assertEqual(report["defects_after"], 0)
        self.assertLessEqual(len(healed["scenes"][0]["bars"]), 3)
        self.assertLessEqual(len(healed["scenes"][0]["title"].split()), 7)

    def test_short_title_and_leaf_icon_with_negated_growth(self) -> None:
        ocean = (
            "لماذا يسود الظلام الدامس في أعماق المحيط رغم شمس الظهيرة؟ "
            "لأن ضوء الشمس يهبط من 100% عند السطح إلى 1% فقط على عمق مئتي متر، "
            "فلا تنمو نباتات بحرية تحت هذا الخط أبداً."
        )
        spec = script_to_spec(ocean)
        # 10-word question preserved completely
        self.assertEqual(spec["scenes"][0]["title"], "لماذا يسود الظلام الدامس في أعماق المحيط رغم شمس الظهيرة؟")
        # No dangling "إلى" at end of scene 2 title
        self.assertFalse(spec["scenes"][1]["title"].endswith("إلى"))
        self.assertTrue(spec["scenes"][1]["title"].endswith("1%"))
        # Plant/leaf icon chosen instead of trend_up under negation
        self.assertEqual(spec["scenes"][2]["icon"], "leaf")

        # Explicit dangling preposition guard when next word is non-numeric
        trimmed = _short_title("كلمة أولى ثانية ثالثة رابعة خامسة سادسة سابعة إلى مكان بعيد جداً اليوم", 9)
        self.assertFalse(trimmed.endswith("إلى"))


class TestV480InteractiveTimelineStudio(unittest.TestCase):
    def test_studio_html_contains_timeline_inspector_and_actions(self) -> None:
        html = build_studio_ui_html()
        for needle in (
            "timeline_track",
            "scene_inspector",
            "draggable",
            "reorderScenes",
            "saveSceneEdits",
            "runVisualQA",
            "runAutoHeal",
            "exportSRT",
            "exportOTIO",
            "startAsyncRender",
            "win.setTime",
        ):
            self.assertIn(needle, html)

    def test_studio_timeline_api_endpoints_and_security_guards(self) -> None:
        code, gen = handle_studio_api(
            "POST",
            "/api/script-to-spec",
            {
                "title": "اختبار الاستوديو",
                "brand_kit": "tab_ezzay",
                "format": "vertical",
                "script": "المشهد الأول للاختبار.\n\nالمشهد الثاني فيه نسبة 75%.\n\nالمشهد الثالث للخلاصة.",
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(gen["ok"])
        self.assertEqual(len(gen["timings"]), 3)
        spec = gen["spec"]
        ids = [sc["id"] for sc in spec["scenes"]]

        # Reorder scenes
        rev_ids = list(reversed(ids))
        code_r, reord = handle_studio_api("POST", "/api/scenes/reorder", {"spec": spec, "scene_ids": rev_ids})
        self.assertEqual(code_r, 200)
        self.assertEqual([sc["id"] for sc in reord["spec"]["scenes"]], rev_ids)

        # Invalid reorder returns 400
        code_bad, _ = handle_studio_api("POST", "/api/scenes/reorder", {"spec": spec, "scene_ids": ["s1"]})
        self.assertEqual(code_bad, 400)

        # Update single scene
        code_u, upd = handle_studio_api(
            "POST",
            "/api/scene/update",
            {
                "spec": reord["spec"],
                "scene_id": rev_ids[0],
                "updates": {"title": "عنوان محدث", "icon": "leaf", "transition": "slide_up", "j_cut": 0.15},
            },
        )
        self.assertEqual(code_u, 200)
        self.assertEqual(upd["spec"]["scenes"][0]["title"], "عنوان محدث")
        self.assertEqual(upd["spec"]["scenes"][0]["icon"], "leaf")
        self.assertIn("cache_diff", upd)

        # Visual QA + Auto-Heal endpoints
        code_qa, qa_res = handle_studio_api("POST", "/api/qa", {"spec": upd["spec"], "force_static": True})
        self.assertEqual(code_qa, 200)
        self.assertIn("defect_count", qa_res)

        code_ah, ah_res = handle_studio_api("POST", "/api/auto-heal", {"spec": upd["spec"], "force_static": True})
        self.assertEqual(code_ah, 200)
        self.assertTrue(ah_res["ok"])
        self.assertIn("html", ah_res)

        # Export SRT + OTIO inside safe workspace root
        with tempfile.TemporaryDirectory() as tmp:
            old_root = os.environ.get("AGENTCUT_STUDIO_ROOT")
            os.environ["AGENTCUT_STUDIO_ROOT"] = tmp
            try:
                c_srt, r_srt = handle_studio_api("POST", "/api/export/srt", {"spec": upd["spec"], "output_path": "out.srt"})
                self.assertEqual(c_srt, 200)
                self.assertTrue(r_srt["ok"])
                self.assertTrue(os.path.isfile(os.path.join(tmp, "out.srt")))

                c_otio, r_otio = handle_studio_api("POST", "/api/export/otio", {"spec": upd["spec"], "output_path": "out.otio"})
                self.assertEqual(c_otio, 200)
                self.assertTrue(r_otio["ok"])
                self.assertTrue(os.path.isfile(os.path.join(tmp, "out.otio")))

                # Path Traversal MUST be blocked on all new endpoints
                for ep in ("/api/qa", "/api/auto-heal"):
                    c_blk, r_blk = handle_studio_api("POST", ep, {"spec": upd["spec"], "base_dir": "../../etc"})
                    self.assertEqual(c_blk, 400)
                    self.assertEqual(r_blk["code"], "PATH_TRAVERSAL_BLOCKED")
                for ep in ("/api/export/srt", "/api/export/otio"):
                    c_blk, r_blk = handle_studio_api("POST", ep, {"spec": upd["spec"], "output_path": "../../evil.out"})
                    self.assertEqual(c_blk, 400)
                    self.assertEqual(r_blk["code"], "PATH_TRAVERSAL_BLOCKED")
            finally:
                if old_root is None:
                    os.environ.pop("AGENTCUT_STUDIO_ROOT", None)
                else:
                    os.environ["AGENTCUT_STUDIO_ROOT"] = old_root

    def test_version_is_480(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (4, 8))


if __name__ == "__main__":
    unittest.main()
