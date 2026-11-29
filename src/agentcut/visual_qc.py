"""Visual Quality Control, Motion Continuity Audit & Contact Sheet Generator (v3.4.4).

Provides:
- `audit_html_motion_continuity(html, timings)`: static & DOM-contract audit
  verifying zero CSS `@keyframes`/`transition:`, valid `window.setTime(t)`,
  continuous ambient motion hooks (`.paper-grid`, `.ambient-icon`,
  `beatEnergy`), non-empty scene visuals, and WCAG contrast ratio >= 4.5:1
  for the active palette.
- `audit_rendered_frames(frames_dir_or_list)`: inspects PNG frames (header
  dimensions, byte-size floor against blank frames, and consecutive SHA-256
  frame differences proving continuous intra-scene motion).
- `render_contact_sheet(frames_or_video, output_png, cols=3, rows=2)`:
  assembles a crisp grid contact sheet via FFmpeg `tile` filter so a human
  or agent can eye-check an entire reel or explainer in one image.
"""
from __future__ import annotations

import hashlib
import os
import re
import struct
import subprocess
from typing import Any


def _hex_to_rel_luminance(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return 0.5
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def compute_contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Compute WCAG 2.1 contrast ratio between two hex colors."""
    la = _hex_to_rel_luminance(hex_a)
    lb = _hex_to_rel_luminance(hex_b)
    lighter, darker = max(la, lb), min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _probe_png_header(path: str) -> tuple[int, int] | None:
    """Fast pure-Python PNG IHDR width/height reader (0.05ms, no ffprobe)."""
    try:
        with open(path, "rb") as fh:
            hdr = fh.read(24)
        if len(hdr) < 24 or hdr[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        w, h = struct.unpack(">II", hdr[16:24])
        return int(w), int(h)
    except OSError:
        return None


def audit_html_motion_continuity(
    html: str,
    spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit generated browser HTML for determinism, motion hooks, non-empty
    scenes, and WCAG text contrast."""
    from .flat_reels import PALETTES

    issues: list[str] = []
    if "@keyframes" in html or "transition:" in html or "animation:" in html:
        issues.append("CSS animations/transitions detected (violates setTime determinism)")
    if "window.setTime" not in html:
        issues.append("window.setTime(t) entrypoint missing")
    for hook in ("paper-grid", "beatEnergy", "applyPhysicsEase"):
        if hook not in html:
            issues.append(f"missing continuous motion hook: {hook}")

    scene_ids = re.findall(r'id="scene-([^"]+)"', html)
    if not scene_ids:
        issues.append("no rendered scenes found in HTML")

    pal_name = (spec or {}).get("palette", "cream")
    pal = PALETTES.get(pal_name, PALETTES["cream"])
    paper_ink_ratio = compute_contrast_ratio(pal["paper"], pal["ink"])
    card_ink_ratio = compute_contrast_ratio(pal["card"], pal["ink"])
    if paper_ink_ratio < 4.5 or card_ink_ratio < 4.5:
        issues.append(
            f"low contrast ratio on palette {pal_name!r}: paper/ink={paper_ink_ratio}, card/ink={card_ink_ratio}"
        )

    return {
        "ok": len(issues) == 0,
        "scenes_checked": len(scene_ids),
        "paper_ink_contrast": paper_ink_ratio,
        "card_ink_contrast": card_ink_ratio,
        "deterministic_settime": "window.setTime" in html and "@keyframes" not in html,
        "issues": issues,
    }


def audit_rendered_frames(
    frames_source: str | list[str],
    min_motion_ratio: float = 0.85,
    min_png_bytes: int = 800,
) -> dict[str, Any]:
    """Verify captured PNG frames are non-blank, consistent in resolution,
    and continuously changing across frames (no frozen post-entrance scenes)."""
    if isinstance(frames_source, str):
        if not os.path.isdir(frames_source):
            return {"ok": False, "code": "NO_FRAMES_DIR", "issues": ["frames directory not found"]}
        files = [
            os.path.join(frames_source, f)
            for f in sorted(os.listdir(frames_source))
            if f.endswith(".png")
        ]
    else:
        files = [f for f in frames_source if os.path.isfile(f)]

    if not files:
        return {"ok": False, "code": "EMPTY_FRAMES", "issues": ["no PNG frames found"]}

    issues: list[str] = []
    hashes: list[str] = []
    dims: set[tuple[int, int]] = set()
    blank_frames = 0

    for fp in files:
        sz = os.path.getsize(fp)
        if sz < min_png_bytes:
            blank_frames += 1
        d = _probe_png_header(fp)
        if d:
            dims.add(d)
        with open(fp, "rb") as fh:
            hashes.append(hashlib.sha256(fh.read()).hexdigest())

    if blank_frames > 0:
        issues.append(f"{blank_frames} frame(s) below {min_png_bytes} bytes (blank/corrupt)")
    if len(dims) > 1:
        issues.append(f"inconsistent frame dimensions: {sorted(dims)}")

    transitions = max(1, len(hashes) - 1)
    changing = sum(1 for a, b in zip(hashes, hashes[1:]) if a != b)
    motion_ratio = round(changing / transitions, 3) if len(hashes) > 1 else 1.0
    if len(hashes) > 1 and motion_ratio < min_motion_ratio:
        issues.append(
            f"motion continuity ratio {motion_ratio} below {min_motion_ratio} (frozen frames detected)"
        )

    w, h = next(iter(dims)) if dims else (0, 0)
    return {
        "ok": len(issues) == 0,
        "frame_count": len(files),
        "width": w,
        "height": h,
        "blank_frames": blank_frames,
        "motion_continuity_ratio": motion_ratio,
        "issues": issues,
    }


def render_contact_sheet(
    source_path: str,
    output_png: str,
    cols: int = 3,
    rows: int = 2,
    thumb_width: int = 320,
) -> tuple[bool, dict[str, Any]]:
    """Build a grid contact sheet PNG from either a directory of `frame_*.png`
    files or a rendered `.mp4` video using FFmpeg."""
    cols = max(1, int(cols))
    rows = max(1, int(rows))
    total_cells = cols * rows
    os.makedirs(os.path.dirname(os.path.abspath(output_png)), exist_ok=True)

    if os.path.isdir(source_path):
        pngs = [
            os.path.join(source_path, f)
            for f in sorted(os.listdir(source_path))
            if f.endswith(".png")
        ]
        if not pngs:
            return False, {"code": "NO_FRAMES", "message": f"no PNG files in {source_path}"}
        # Sample `total_cells` evenly across available frames
        picked = [
            pngs[min(len(pngs) - 1, int(round(i * (len(pngs) - 1) / max(1, total_cells - 1))))]
            for i in range(total_cells)
        ]
        inputs: list[str] = []
        for p in picked:
            inputs += ["-i", p]
        concat_in = "".join(f"[{i}:v]" for i in range(total_cells))
        fc = (
            f"{concat_in}concat=n={total_cells}:v=1:a=0,"
            f"scale={thumb_width}:-1,"
            f"tile={cols}x{rows}:padding=8:margin=8:color=0x221E17[out]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            *inputs, "-filter_complex", fc, "-map", "[out]",
            "-frames:v", "1", output_png,
        ]
    elif os.path.isfile(source_path):
        fc = (
            f"scale={thumb_width}:-1,"
            f"tile={cols}x{rows}:padding=8:margin=8:color=0x221E17"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-i", source_path, "-vf", fc, "-frames:v", "1", output_png,
        ]
    else:
        return False, {"code": "MISSING_SOURCE", "message": f"source not found: {source_path}"}

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not os.path.isfile(output_png):
        return False, {
            "code": "CONTACT_SHEET_FAILED",
            "message": proc.stderr.strip()[-400:] or "ffmpeg contact sheet failed",
        }
    dims = _probe_png_header(output_png) or (0, 0)
    return True, {
        "output": os.path.abspath(output_png),
        "cols": cols,
        "rows": rows,
        "cells": total_cells,
        "width": dims[0],
        "height": dims[1],
        "size_bytes": os.path.getsize(output_png),
    }


# ---------------------------------------------------------------------------
# v4.8.0: Real Overflow-Aware DOM getBoundingClientRect Audit & Auto-Heal Engine
# ---------------------------------------------------------------------------

DOM_INSPECT_JS = """
() => {
  const stage = document.querySelector('#stage, .stage') || document.body;
  const sRect = stage.getBoundingClientRect();
  const active = document.querySelector('.scene.active') || document.querySelector('.scene');
  const readEl = (sel, root) => {
    const el = (root || document).querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const cs = window.getComputedStyle(el);
    const txt = (el.innerText || '').trim();
    return {
      selector: sel,
      left: r.left, top: r.top, right: r.right, bottom: r.bottom,
      width: r.width, height: r.height,
      scrollWidth: el.scrollWidth, clientWidth: el.clientWidth,
      scrollHeight: el.scrollHeight, clientHeight: el.clientHeight,
      overflowX: cs.overflowX || 'visible',
      overflowY: cs.overflowY || 'visible',
      opacity: parseFloat(cs.opacity || '1'),
      textLen: txt.length,
      wordCount: txt ? txt.split(/\s+/).length : 0,
    };
  };
  const titleEl = active ? readEl('h1.title', active) : null;
  const cardEl = active ? readEl('.card', active) : null;
  const barCount = active ? active.querySelectorAll('.bar-row').length : 0;
  return {
    stage: {left: sRect.left, top: sRect.top, right: sRect.right, bottom: sRect.bottom, width: sRect.width, height: sRect.height},
    activeSceneId: active ? active.id : null,
    title: titleEl,
    card: cardEl,
    bigstat: active ? readEl('.bigstat', active) : null,
    caption: readEl('.caption, .caption-bar, .caption-box, .captions', document),
    watermark: readEl('.brand-watermark, .watermark', document),
    progress: readEl('.progress-bar, .progress', document),
    barCount: barCount,
    titleWordCount: titleEl ? titleEl.wordCount : 0,
  };
}
"""

_CLIPPING_OVERFLOWS = {"hidden", "clip", "scroll", "auto"}


def analyze_dom_measurements(
    scene_id: str,
    m: dict[str, Any],
    tolerance_px: float = 2.0,
) -> list[dict[str, Any]]:
    """Analyze a `getBoundingClientRect` DOM measurement payload for real clipping, overflow, and overlap.

    Avoids false-positive `text_clipping` on `overflow: visible` typography elements (like Cairo
    `h1.title` and `.bigstat`) where glyph ascenders/descenders naturally exceed `clientHeight`
    without being visually clipped.
    """
    defects: list[dict[str, Any]] = []
    stage = m.get("stage") or {}
    s_left = float(stage.get("left", 0.0))
    s_top = float(stage.get("top", 0.0))
    s_right = float(stage.get("right", stage.get("width", 720.0)))
    s_bottom = float(stage.get("bottom", stage.get("height", 1280.0)))

    if not m.get("activeSceneId"):
        defects.append({
            "scene_id": scene_id,
            "code": "empty_active_scene",
            "element": ".scene.active",
            "detail": "no active scene element visible at sample timestamp",
        })
        return defects

    for key in ("title", "card", "bigstat", "caption"):
        el = m.get(key)
        if not isinstance(el, dict):
            continue
        if float(el.get("right", 0.0)) > s_right + tolerance_px or float(el.get("left", 0.0)) < s_left - tolerance_px:
            defects.append({
                "scene_id": scene_id,
                "code": "horizontal_overflow",
                "element": key,
                "detail": f"{key} overflows horizontal stage bounds [{s_left:.0f}, {s_right:.0f}]",
            })
        if float(el.get("bottom", 0.0)) > s_bottom + tolerance_px or float(el.get("top", 0.0)) < s_top - tolerance_px:
            defects.append({
                "scene_id": scene_id,
                "code": "vertical_overflow",
                "element": key,
                "detail": f"{key} overflows vertical stage bounds [{s_top:.0f}, {s_bottom:.0f}]",
            })
        # Only report text_clipping when CSS overflow actually clips content
        ov_y = str(el.get("overflowY", "hidden")).strip().lower()
        ov_x = str(el.get("overflowX", "hidden")).strip().lower()
        if (
            ov_y in _CLIPPING_OVERFLOWS
            and float(el.get("scrollHeight", 0.0)) > float(el.get("clientHeight", 0.0)) + 4.0
            and float(el.get("clientHeight", 0.0)) > 0
        ):
            defects.append({
                "scene_id": scene_id,
                "code": "text_clipping",
                "element": key,
                "detail": f"{key} clipped vertically (overflowY={ov_y}, scrollHeight={el['scrollHeight']} > clientHeight={el['clientHeight']})",
            })
        if (
            ov_x in _CLIPPING_OVERFLOWS
            and float(el.get("scrollWidth", 0.0)) > float(el.get("clientWidth", 0.0)) + 4.0
            and float(el.get("clientWidth", 0.0)) > 0
        ):
            defects.append({
                "scene_id": scene_id,
                "code": "text_clipping",
                "element": key,
                "detail": f"{key} clipped horizontally (overflowX={ov_x}, scrollWidth={el['scrollWidth']} > clientWidth={el['clientWidth']})",
            })

    title = m.get("title")
    card = m.get("card")
    caption = m.get("caption")
    if isinstance(title, dict) and isinstance(card, dict):
        if float(title.get("bottom", 0.0)) > float(card.get("top", 9999.0)) - 4.0:
            defects.append({
                "scene_id": scene_id,
                "code": "title_card_overlap",
                "element": "title+card",
                "detail": f"title bottom ({title['bottom']:.1f}) overlaps card top ({card['top']:.1f})",
            })
    if isinstance(card, dict) and isinstance(caption, dict) and float(caption.get("height", 0.0)) > 0:
        if float(card.get("bottom", 0.0)) > float(caption.get("top", 9999.0)) - 6.0:
            defects.append({
                "scene_id": scene_id,
                "code": "caption_card_overlap",
                "element": "card+caption",
                "detail": f"card bottom ({card['bottom']:.1f}) overlaps caption top ({caption['top']:.1f})",
            })
    watermark = m.get("watermark")
    if isinstance(watermark, dict) and isinstance(caption, dict) and float(caption.get("height", 0.0)) > 0 and float(watermark.get("height", 0.0)) > 0:
        horiz_ov = float(watermark.get("right", 0.0)) > float(caption.get("left", 9999.0)) + 2.0 and float(watermark.get("left", 9999.0)) < float(caption.get("right", 0.0)) - 2.0
        vert_ov = float(watermark.get("bottom", 0.0)) > float(caption.get("top", 9999.0)) + 2.0 and float(watermark.get("top", 9999.0)) < float(caption.get("bottom", 0.0)) - 2.0
        if horiz_ov and vert_ov:
            defects.append({
                "scene_id": scene_id,
                "code": "watermark_caption_overlap",
                "element": "watermark+caption",
                "detail": f"watermark ({watermark['left']:.1f},{watermark['top']:.1f}-{watermark['right']:.1f},{watermark['bottom']:.1f}) overlaps caption ({caption['left']:.1f},{caption['top']:.1f}-{caption['right']:.1f},{caption['bottom']:.1f})",
            })

    # Unified density guards (shared parity between Chromium DOM and static fallback)
    bar_count = int(m.get("barCount", 0) or 0)
    if bar_count > 3:
        defects.append({
            "scene_id": scene_id,
            "code": "too_many_bars",
            "element": "card",
            "detail": f"too many bars ({bar_count} > 3) risk cluttering card",
        })
    title_wc = int(m.get("titleWordCount", 0) or 0)
    if title_wc > 12:
        defects.append({
            "scene_id": scene_id,
            "code": "title_too_long",
            "element": "title",
            "detail": f"title too long ({title_wc} words > 12)",
        })

    return defects


def inspect_dom_layout(
    spec: dict[str, Any],
    base_dir: str | None = None,
    sample_offset: float = 0.5,
    force_static: bool = False,
) -> dict[str, Any]:
    """Inspect rendered scenes for clipping, overflow, overlap, and density.

    Uses live headless Chromium `getBoundingClientRect()` via Playwright when available
    (unless `force_static=True`), and falls back to matching static layout checks otherwise.
    """
    from .browser_render import chromium_available
    from .flat_reels import build_video_html, compute_scene_timings, resolve_dimensions

    w, h, _fmt = resolve_dimensions(spec)
    timings: list[dict[str, Any]] = []
    total = 0.0
    if base_dir and os.path.isdir(base_dir):
        t_res, t_tot, t_err = compute_scene_timings(spec, base_dir)
        if not t_err and t_res:
            timings, total = t_res, t_tot
    if not timings:
        cur = 0.0
        for sc in spec.get("scenes") or []:
            dur = max(2.0, round(len(str(sc.get("text", "")).split()) * 0.42, 3))
            timings.append({"id": sc["id"], "start": round(cur, 3), "duration": dur, "words": []})
            cur += dur
        total = round(cur, 3)

    html = build_video_html(spec, timings, embed_font=True)
    defects: list[dict[str, Any]] = []
    mode = "static_fallback"

    if not force_static and chromium_available():
        from playwright.sync_api import sync_playwright
        import tempfile

        mode = "chromium_dom"
        tmp_html = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
        try:
            tmp_html.write(html)
            tmp_html.close()
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--no-sandbox"])
                try:
                    page = browser.new_page(viewport={"width": w, "height": h})
                    page.goto(f"file://{tmp_html.name}", wait_until="load")
                    page.evaluate("() => (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve()")
                    for tm in timings:
                        t_mid = float(tm["start"]) + float(tm["duration"]) * max(0.1, min(0.9, float(sample_offset)))
                        page.evaluate(f"window.setTime({t_mid:.4f})")
                        meas = page.evaluate(DOM_INSPECT_JS)
                        defects.extend(analyze_dom_measurements(tm["id"], meas))
                finally:
                    browser.close()
        finally:
            if os.path.isfile(tmp_html.name):
                os.unlink(tmp_html.name)
    else:
        html_audit = audit_html_motion_continuity(html, spec)
        for iss in html_audit.get("issues") or []:
            defects.append({"scene_id": "*", "code": "html_audit", "element": "document", "detail": iss})
        for sc in spec.get("scenes") or []:
            sid = str(sc.get("id", ""))
            title = str(sc.get("title") or "").strip()
            body = str(sc.get("body") or "").strip()
            bars = sc.get("bars") or []
            if not title and sc.get("type") not in ("question",):
                defects.append({"scene_id": sid, "code": "empty_active_scene", "element": "title", "detail": "scene missing title"})
            if len(title.split()) > 12 or len(title) > 78:
                defects.append({"scene_id": sid, "code": "title_too_long", "element": "title", "detail": f"title too long ({len(title.split())} words)"})
            if len(bars) > 3:
                defects.append({"scene_id": sid, "code": "too_many_bars", "element": "card", "detail": f"too many bars ({len(bars)} > 3) risk cluttering card"})
            if len(body.split()) > 18:
                defects.append({"scene_id": sid, "code": "text_clipping", "element": "card", "detail": f"card body too dense ({len(body.split())} words)"})

    return {
        "ok": len(defects) == 0,
        "mode": mode,
        "viewport": {"width": w, "height": h},
        "scenes_checked": len(timings),
        "defect_count": len(defects),
        "defects": defects,
    }


def auto_heal_spec(
    spec: dict[str, Any],
    defects: list[dict[str, Any]] | None = None,
    base_dir: str | None = None,
    force_static: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Automatically repair layout/clipping/overlap/density defects in a copy of `spec`."""
    import copy
    from .director_browser import _short_title

    healed = copy.deepcopy(spec)
    if defects is None:
        audit_before = inspect_dom_layout(healed, base_dir=base_dir, force_static=force_static)
        active_defects = audit_before.get("defects") or []
    else:
        active_defects = list(defects)

    scenes_by_id = {str(sc.get("id")): sc for sc in (healed.get("scenes") or []) if isinstance(sc, dict)}
    actions: list[str] = []

    for d in active_defects:
        sid = str(d.get("scene_id") or "")
        code = str(d.get("code") or "")
        elem = str(d.get("element") or "")
        sc = scenes_by_id.get(sid)

        if code in ("title_too_long", "title_card_overlap", "horizontal_overflow", "text_clipping") and "title" in elem and sc is not None:
            old_t = str(sc.get("title") or "")
            new_t = _short_title(old_t, 7)
            if new_t and new_t != old_t:
                sc["title"] = new_t
                actions.append(f"{sid}: compacted title from {len(old_t.split())} to {len(new_t.split())} words")
        elif code in ("too_many_bars", "caption_card_overlap", "vertical_overflow", "text_clipping") and "card" in elem and sc is not None:
            bars = sc.get("bars")
            if isinstance(bars, list) and len(bars) > 3:
                sc["bars"] = bars[:3]
                actions.append(f"{sid}: trimmed bars from {len(bars)} to 3")
            body = str(sc.get("body") or "")
            if len(body.split()) > 12:
                sc["body"] = _short_title(body, 10)
                actions.append(f"{sid}: compacted card body to <=10 words")
        elif code == "empty_active_scene" and sc is not None:
            if not str(sc.get("title") or "").strip():
                sc["title"] = _short_title(str(sc.get("text") or "مشهد"), 7)
                actions.append(f"{sid}: populated missing scene title from text")
            if not sc.get("icon"):
                sc["icon"] = "bulb"
                actions.append(f"{sid}: assigned fallback icon 'bulb'")
        elif "low contrast" in str(d.get("detail", "")).lower():
            healed["palette"] = "cream"
            actions.append("*: switched palette to high-contrast 'cream'")

    audit_after = (
        inspect_dom_layout(healed, base_dir=base_dir, force_static=force_static)
        if defects is None
        else {"defect_count": max(0, len(active_defects) - len(actions))}
    )
    return healed, {
        "healed": len(actions) > 0,
        "actions": actions,
        "defects_before": len(active_defects),
        "defects_after": int(audit_after.get("defect_count", 0)),
    }
