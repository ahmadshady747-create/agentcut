#!/usr/bin/env python3
"""Verify an Arabic editorial video essay end-to-end on the AgentCut v4.3.0 browser engine."""
from __future__ import annotations

import argparse
import json
import sys

from agentcut.director_browser import script_to_spec
from agentcut.flat_reels import build_flat_reels_html, even_word_timings, validate_reel_spec
from agentcut.preflight import preflight_audit
from agentcut.visual_qc import audit_html_motion_continuity


DEFAULT_ESSAY = (
    "هل تظن أن الإنترنت يصلك عبر الأقمار الصناعية؟ "
    "الحقيقة أن 99% من بيانات العالم تمر عبر كابلات بحرية في قاع المحيط، "
    "بسرعة الضوء وتحت ضغط يطحن الغواصات، لتصلك الرسالة في لحظة."
)


def verify_editorial_essay(script: str = DEFAULT_ESSAY, format_name: str = "landscape") -> dict:
    spec = script_to_spec(script, spec_id="verify-editorial", brand_kit="arabic_documentary", format_name=format_name)
    ok, errs = validate_reel_spec(spec)
    pf = preflight_audit(spec, require_audio_files=False)
    timings = []
    cur = 0.0
    for sc in spec["scenes"]:
        words = sc["text"].split()
        dur = round(max(2.2, len(words) / 1.85), 3)
        timings.append({"id": sc["id"], "start": round(cur, 3), "duration": dur, "words": even_word_timings(words, cur, cur + dur)})
        cur += dur
    html = build_flat_reels_html(spec, timings, embed_font=False)
    qc = audit_html_motion_continuity(html, spec)
    return {
        "ok": bool(ok and pf.get("ok") and qc.get("ok")),
        "scenes": len(spec["scenes"]),
        "validation_errors": errs,
        "preflight_ok": pf.get("ok"),
        "visual_qc_ok": qc.get("ok"),
        "html_bytes": len(html),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify AgentCut editorial essay pipeline")
    parser.add_argument("--format", default="landscape", choices=("vertical", "landscape", "square"))
    args = parser.parse_args()
    report = verify_editorial_essay(format_name=args.format)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
