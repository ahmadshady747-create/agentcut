#!/usr/bin/env python3
"""Verify cinematic hybrid-media reel generation on the AgentCut v4.3.0 browser engine."""
from __future__ import annotations

import argparse
import json
import sys

from agentcut.director_browser import script_to_spec
from agentcut.flat_reels import build_flat_reels_html, even_word_timings, validate_reel_spec
from agentcut.preflight import doctor_environment, preflight_audit
from agentcut.visual_qc import audit_html_motion_continuity


DEFAULT_SCRIPT = (
    "لماذا تشعر بجفاف شديد داخل الطائرة؟ "
    "لأن رطوبة المقصورة تهبط إلى 15% فقط مقابل 25% في الصحراء الكبرى، "
    "فيفقد جسمك الماء بسرعة دون أن تنتبه، وشرب كوب ماء كل ساعة يحميك."
)


def verify_cinematic_reel(script: str = DEFAULT_SCRIPT) -> dict:
    spec = script_to_spec(script, spec_id="verify-cinematic", brand_kit="tab_ezzay", format_name="vertical")
    spec["look"] = "vox_paper"
    spec["tilt_3d"] = True
    ok, errs = validate_reel_spec(spec)
    pf = preflight_audit(spec, require_audio_files=False)
    doc = doctor_environment(probe_browser=False)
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
        "doctor_ok": doc.get("ok"),
        "visual_qc_ok": qc.get("ok"),
        "html_bytes": len(html),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify AgentCut cinematic reel pipeline")
    parser.parse_args()
    report = verify_cinematic_reel()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
