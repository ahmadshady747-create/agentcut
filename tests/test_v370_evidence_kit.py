"""Tests for AgentCut v3.7.0 Full Documentary Evidence Kit (Batch 2)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agentcut import flat_reels  # noqa: E402


def _timings(scenes: list[dict], dur: float = 5.0) -> list[dict]:
    out = []
    t = 0.0
    for sc in scenes:
        words = sc["text"].split()
        out.append({
            "id": sc["id"],
            "start": round(t, 3),
            "duration": dur,
            "audio_start": round(t, 3),
            "words": flat_reels.even_word_timings(words, t, t + dur),
        })
        t += dur
    return out


class TestDocumentaryEvidenceKitV370(unittest.TestCase):
    def test_32_scene_types_registered(self):
        self.assertGreaterEqual(len(flat_reels.SCENE_TYPES), 32)
        for st in ("pdf_highlight_zoom", "evidence_board", "media_split_wipe", "chat_evidence"):
            self.assertIn(st, flat_reels.SCENE_TYPES)

    def test_all_four_evidence_kit_scenes_build_and_validate_js(self):
        scenes = [
            {
                "id": "e1",
                "type": "pdf_highlight_zoom",
                "title": "اقتطاع مباشر من التقرير الأممي",
                "source": "UN S/2026/224 — ص 18",
                "page_lines": [
                    "Section IV: Fuel & Oil Diversion Networks",
                    "Over $3 billion diverted outside NOC accounts (2024-2025)",
                    "Parallel subsidy channels linked to cross-border smuggling",
                ],
                "target_box": {"x": 8, "y": 38, "w": 84, "h": 18, "zoom": 1.38},
                "caption_note": "تظليل مباشر فوق السطر الحاسم في الوثيقة",
                "narration": "e1.wav",
                "text": "في الصفحة الثامنة عشرة يظهر الرقم الحاسم بوضوح.",
            },
            {
                "id": "e2",
                "type": "evidence_board",
                "title": "شبكة الروابط المالية",
                "cards": [
                    {"id": "c1", "x": 16, "y": 18, "tag": "المصدر", "title": "عائدات النفط", "value": "94.2B LYD"},
                    {"id": "c2", "x": 62, "y": 24, "tag": "الوسيط", "title": "دعم الوقود", "value": "إنفاق موازٍ"},
                    {"id": "c3", "x": 38, "y": 64, "tag": "النتيجة", "title": "فجوة الدولار", "value": "$6.15B+"},
                ],
                "links": [
                    {"from": "c1", "to": "c2"},
                    {"from": "c2", "to": "c3"},
                ],
                "narration": "e2.wav",
                "text": "ترتبط عائدات النفط بملف دعم الوقود لتنتج فجوة دولارية ضخمة.",
            },
            {
                "id": "e3",
                "type": "media_split_wipe",
                "title": "المعلن مقابل الواقع",
                "left": {"badge": "المعلن", "title": "اتفاق ميزانية موحدة", "stat": "أبريل 2026"},
                "right": {"badge": "الواقع", "title": "إنفاق موازٍ وفجوة نقدية", "stat": "$6.15B+"},
                "narration": "e3.wav",
                "text": "بين المعلن في البيانات الرسمية والواقع المالي فجوة واضحة.",
            },
            {
                "id": "e4",
                "type": "chat_evidence",
                "title": "مراسلات رسمية متبادلة",
                "channel": "سجل المراسلات الرسمية — فبراير 2026",
                "messages": [
                    {"sender": "رئاسة الوزراء", "side": "right", "time": "19 فبراير", "text": "نطالب بوقف تمويل مشاريع 2026 مؤقتاً حتى ضبط المخصصات."},
                    {"sender": "المصرف المركزي", "side": "left", "time": "11 أبريل", "text": "تم التوصل لاتفاق أول ميزانية موحدة منذ أكثر من 13 عاماً."},
                    {"sender": "ديوان المحاسبة", "side": "right", "time": "24 نوفمبر", "text": "ما زالت فجوة النقد الأجنبي تتجاوز 6.15 مليار دولار."},
                ],
                "narration": "e4.wav",
                "text": "تسلسل المراسلات الرسمية خلال عام 2026 يوضح حجم التحدي.",
            },
        ]
        spec = {
            "id": "evidence_kit_v370",
            "palette": "editorial",
            "format": "vertical",
            "look": "investigative_noir",
            "tilt_3d": True,
            "scenes": scenes,
        }
        ok, errs = flat_reels.validate_reel_spec(spec)
        self.assertTrue(ok, f"Validation failed: {errs}")

        html = flat_reels.build_flat_reels_html(spec, _timings(scenes), embed_font=False)
        self.assertNotIn("@keyframes", html)
        self.assertNotIn("transition:", html)
        self.assertNotIn("animation:", html)

        for cls in ("ed-pdf-stage", "ed-pdf-hl", "ed-board-wrap", "ed-board-link", "ed-wipe-stage", "ed-wipe-bar", "ed-chat-shell", "ed-chat-msg"):
            self.assertIn(cls, html)

        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.S)
        proc = subprocess.run(["node", "--check"], input=scripts[-1], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
