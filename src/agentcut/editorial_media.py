"""Editorial Hybrid Media layer for AgentCut v3.5.0.

Provides Vox / AJ+ / documentary-grade browser scene components driven
100% deterministically by window.setTime(t) (zero CSS @keyframes,
transition, or animation):

1. news_clipping  — Paper/report clipping with progressive yellow highlighter sweep
2. social_post    — Verified official statement / social post card with quote sweep
3. broll_overlay  — Full-bleed photo/video B-roll layer with Ken Burns + editorial scrim
4. map_spotlight  — Stylized vector regional map (libya, mena, mediterranean, world)
                    with deterministic camera zoom, animated routes, and pulsing pins
5. document_zoom  — Official document / evidence sheet with animated spotlight callout
"""
from __future__ import annotations

import html as _html
import math
import re


def _esc(text: str) -> str:
    return _html.escape(str(text), quote=False)


def _attr(text: str) -> str:
    return _html.escape(str(text), quote=True)


# Stylized editorial SVG map paths on a clean 560x360 coordinate grid.
MAP_REGIONS: dict[str, dict] = {
    "libya": {
        "label": "ليبيا",
        "viewBox": "0 0 560 360",
        "default_focus": {"x": 270, "y": 130, "zoom": 1.28},
        "land_paths": [
            # Stylized Libya silhouette (Tripoli NW, Gulf of Sirte curve, Cyrenaica NE, Fezzan SW, Kufra SE)
            "M 118,92 L 152,86 L 195,94 L 222,116 L 260,130 L 306,126 L 348,104 "
            "L 386,86 L 428,90 L 456,102 L 452,168 L 448,256 L 430,278 L 352,292 "
            "L 292,318 L 228,296 L 170,294 L 136,262 L 128,218 L 114,174 L 118,128 Z",
        ],
        "water_label": {"x": 280, "y": 54, "text": "البحر الأبيض المتوسط"},
        "default_pins": [
            {"id": "tripoli", "x": 168, "y": 92, "label": "طرابلس", "value": "المصرف المركزي"},
            {"id": "sirte", "x": 272, "y": 130, "label": "الهلال النفطي", "value": "عائدات النفط"},
            {"id": "benghazi", "x": 366, "y": 98, "label": "بنغازي", "value": "شرق البلاد"},
        ],
    },
    "mena": {
        "label": "الشرق الأوسط وشمال أفريقيا",
        "viewBox": "0 0 560 360",
        "default_focus": {"x": 290, "y": 175, "zoom": 1.24},
        "land_paths": [
            # North Africa landmass
            "M 36,120 L 112,102 L 188,118 L 246,136 L 308,130 L 326,184 L 316,264 "
            "L 220,282 L 122,276 L 46,246 L 28,184 Z",
            # Levant & Arabian Peninsula
            "M 338,112 L 392,98 L 444,122 L 494,162 L 518,208 L 468,266 L 402,282 "
            "L 354,244 L 336,178 Z",
        ],
        "water_label": {"x": 215, "y": 82, "text": "المتوسط"},
        "default_pins": [
            {"id": "tripoli", "x": 182, "y": 132, "label": "طرابلس", "value": "شمال أفريقيا"},
            {"id": "cairo", "x": 292, "y": 146, "label": "القاهرة", "value": "شرق المتوسط"},
            {"id": "riyadh", "x": 424, "y": 196, "label": "الرياض", "value": "الخليج العربي"},
        ],
    },
    "mediterranean": {
        "label": "حوض المتوسط",
        "viewBox": "0 0 560 360",
        "default_focus": {"x": 280, "y": 185, "zoom": 1.25},
        "land_paths": [
            # Southern Europe rim
            "M 24,24 L 536,24 L 536,124 L 464,136 L 398,108 L 322,126 L 268,94 L 182,112 L 96,130 L 24,116 Z",
            # North Africa rim
            "M 24,228 L 128,214 L 222,226 L 294,254 L 386,232 L 474,238 L 536,222 L 536,336 L 24,336 Z",
        ],
        "water_label": {"x": 280, "y": 182, "text": "حوض البحر المتوسط"},
        "default_pins": [
            {"id": "south", "x": 248, "y": 242, "label": "الساحل الليبي", "value": "نقطة انطلاق"},
            {"id": "north", "x": 286, "y": 112, "label": "جنوب أوروبا", "value": "وجهة بحرية"},
        ],
    },
    "world": {
        "label": "العالم",
        "viewBox": "0 0 560 360",
        "default_focus": {"x": 295, "y": 165, "zoom": 1.22},
        "land_paths": [
            # Americas
            "M 52,66 L 138,56 L 166,118 L 134,166 L 154,218 L 126,298 L 96,272 L 104,198 L 72,150 Z",
            # Europe + Africa
            "M 232,68 L 318,58 L 336,116 L 298,136 L 334,186 L 306,290 L 262,286 L 244,202 L 222,146 Z",
            # Asia + Oceania
            "M 332,62 L 486,66 L 516,128 L 468,184 L 412,196 L 352,156 Z",
            "M 442,232 L 512,238 L 516,288 L 448,292 Z",
        ],
        "water_label": {"x": 200, "y": 208, "text": "المحيط الأطلسي"},
        "default_pins": [
            {"id": "mena", "x": 292, "y": 146, "label": "المنطقة العربية", "value": "محور الحدث"},
            {"id": "eu", "x": 274, "y": 98, "label": "أوروبا", "value": "شريك تجاري"},
        ],
    },
}


def list_map_regions() -> list[str]:
    """Return all built-in stylized vector map region keys."""
    return sorted(MAP_REGIONS.keys())


def _inject_highlights(text: str, highlights: list[str] | None = None) -> str:
    """Wrap [[marked]] spans or listed highlight phrases in deterministic .ed-hl spans."""
    raw = str(text or "")
    hl_idx = 0

    def _wrap_match(phrase: str) -> str:
        nonlocal hl_idx
        delay = round(0.28 + hl_idx * 0.28, 2)
        hl_idx += 1
        return (
            f'<span class="ed-hl" data-delay="{delay}">'
            f'<span class="ed-hl-bg"></span>'
            f'<span class="ed-hl-txt">{_esc(phrase)}</span>'
            f"</span>"
        )

    if "[[" in raw and "]]" in raw:
        parts = re.split(r"(\[\[.*?\]\])", raw)
        out: list[str] = []
        for part in parts:
            if part.startswith("[[") and part.endswith("]]") and len(part) > 4:
                out.append(_wrap_match(part[2:-2]))
            else:
                out.append(_esc(part))
        return "".join(out)

    if not highlights:
        return _esc(raw)

    # Sequential non-overlapping phrase highlighting on escaped text
    escaped = _esc(raw)
    for phrase in highlights:
        p = str(phrase or "").strip()
        if not p:
            continue
        ep = _esc(p)
        if ep in escaped:
            escaped = escaped.replace(ep, _wrap_match(p), 1)
    return escaped


def build_news_clipping_html(scene: dict) -> str:
    """Build a newspaper / official report clipping card with animated marker highlights."""
    pub = _esc(str(scene.get("publication") or scene.get("source") or "تقرير رسمي"))
    date = _esc(str(scene.get("date") or "2026"))
    headline = _esc(str(scene.get("headline") or scene.get("title") or ""))
    excerpt = str(scene.get("excerpt") or scene.get("body") or "")
    highlights = scene.get("highlights") or []
    if isinstance(highlights, str):
        highlights = [highlights]
    stamp = _esc(str(scene.get("stamp") or scene.get("badge") or ""))
    ref_code = _esc(str(scene.get("ref") or scene.get("source_url_label") or ""))

    excerpt_html = _inject_highlights(excerpt, highlights)
    return (
        '<div class="ed-clip-stage">'
        '<div class="ed-clip-card anim" data-delay="0.10">'
        '<div class="ed-clip-masthead">'
        f'<span class="ed-clip-pub">{pub}</span>'
        f'<span class="ed-clip-date" dir="ltr">{date}</span>'
        '</div>'
        '<div class="ed-clip-rule"></div>'
        f'<div class="ed-clip-headline">{headline}</div>'
        f'<div class="ed-clip-excerpt">{excerpt_html}</div>'
        + (f'<div class="ed-clip-stamp anim" data-delay="0.45">{stamp}</div>' if stamp else "")
        + (f'<div class="ed-clip-footer">{ref_code}</div>' if ref_code else "")
        + "</div></div>"
    )


def build_social_post_html(scene: dict) -> str:
    """Build a platform-authentic social post card (X/Twitter, Facebook, Instagram, LinkedIn, Telegram, Official)."""
    style = str(scene.get("platform_style") or "").strip().lower()
    if style not in ("x", "twitter", "facebook", "instagram", "linkedin", "telegram", "official"):
        plat_raw = str(scene.get("platform") or "").lower()
        if "x" in plat_raw or "تويتر" in plat_raw or "تغريد" in plat_raw:
            style = "x"
        elif "face" in plat_raw or "فيسبوك" in plat_raw:
            style = "facebook"
        elif "insta" in plat_raw or "إنستغرام" in plat_raw or "انستغرام" in plat_raw:
            style = "instagram"
        elif "tele" in plat_raw or "تيليغرام" in plat_raw:
            style = "telegram"
        else:
            style = "official"
    if style == "twitter":
        style = "x"

    author = _esc(str(scene.get("author") or "جهة رسمية"))
    handle = _esc(str(scene.get("handle") or "@official"))
    date = _esc(str(scene.get("date") or "2026"))
    default_plats = {
        "x": "𝕏", "facebook": "Facebook", "instagram": "Instagram",
        "linkedin": "LinkedIn", "telegram": "Telegram", "official": "بيان رسمي",
    }
    platform = _esc(str(scene.get("platform") or default_plats.get(style, "بيان رسمي")))
    verified = bool(scene.get("verified", True))
    post_text = str(scene.get("post_text") or scene.get("quote") or scene.get("body") or "")
    highlights = scene.get("highlights") or scene.get("highlight") or []
    if isinstance(highlights, str):
        highlights = [highlights]
    metrics = scene.get("metrics") or []
    avatar_img = str(scene.get("avatar_image") or "").strip()
    media_img = str(scene.get("media_image") or "").strip()
    quoted = scene.get("quoted_post")
    reactions = _esc(str(scene.get("reactions") or ""))
    initials = _esc((str(scene.get("author") or "ر").strip()[:2]).upper())

    verify_color = "#1D9BF0" if style == "x" else ("#1877F2" if style == "facebook" else "var(--blue)")
    verify_svg = (
        f'<svg class="ed-verified" viewBox="0 0 24 24" width="22" height="22">'
        f'<circle cx="12" cy="12" r="10" fill="{verify_color}"/>'
        '<path d="M7.5 12.2 L10.6 15.2 L16.8 9" fill="none" stroke="#fff" '
        'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        if verified else ""
    )

    avatar_html = (
        f'<img class="ed-soc-avatar-img" src="{_attr(avatar_img)}" alt=""/>'
        if avatar_img else f'<div class="ed-soc-avatar">{initials}</div>'
    )
    media_html = (
        f'<div class="ed-soc-media"><img src="{_attr(media_img)}" alt=""/></div>'
        if media_img else ""
    )
    quoted_html = ""
    if isinstance(quoted, dict) and quoted.get("text"):
        quoted_html = (
            '<div class="ed-soc-quoted">'
            f'<div class="ed-soc-q-author">{_esc(str(quoted.get("author") or ""))}</div>'
            f'<div class="ed-soc-q-txt">{_esc(str(quoted.get("text") or ""))}</div></div>'
        )

    reactions_html = (
        f'<div class="ed-soc-reacts">👍 ❤️ 😮 <span>{reactions}</span></div>'
        if (style == "facebook" and reactions) else ""
    )

    metrics_html = ""
    if metrics:
        m_items = []
        for m in metrics[:4]:
            if isinstance(m, dict):
                m_items.append(
                    f'<span class="ed-soc-metric"><b>{_esc(m.get("value", ""))}</b> '
                    f'{_esc(m.get("label", ""))}</span>'
                )
            else:
                m_items.append(f'<span class="ed-soc-metric">{_esc(str(m))}</span>')
        metrics_html = '<div class="ed-soc-metrics">' + "".join(m_items) + "</div>"

    return (
        '<div class="ed-soc-stage">'
        f'<div class="ed-soc-card ed-soc-style-{_attr(style)} anim" data-delay="0.10">'
        '<div class="ed-soc-hdr">'
        + avatar_html
        + '<div class="ed-soc-meta">'
        f'<div class="ed-soc-author">{author} {verify_svg}</div>'
        f'<div class="ed-soc-handle" dir="ltr">{handle}</div>'
        '</div>'
        f'<span class="ed-soc-plat">{platform}</span>'
        '</div>'
        f'<div class="ed-soc-body">{_inject_highlights(post_text, highlights)}</div>'
        + media_html
        + quoted_html
        + f'<div class="ed-soc-date" dir="ltr">{date}</div>'
        + reactions_html
        + metrics_html
        + "</div></div>"
    )


def build_broll_overlay_html(scene: dict) -> str:
    """Build a full-bleed photo/video B-roll layer with deterministic Ken Burns & editorial scrim."""
    video_src = str(scene.get("video") or "").strip()
    image_src = str(scene.get("image") or "").strip()
    kb_mode = str(scene.get("ken_burns") or "zoom_in").strip().lower()
    if kb_mode not in ("zoom_in", "zoom_out", "pan_left", "pan_right", "tilt_up"):
        kb_mode = "zoom_in"
    vid_offset = float(scene.get("video_offset") or 0.0)
    location = _esc(str(scene.get("location") or ""))
    source = _esc(str(scene.get("source") or ""))
    stat = _esc(str(scene.get("stat") or scene.get("value") or ""))
    headline = _esc(str(scene.get("headline") or scene.get("title") or ""))
    sub = _esc(str(scene.get("subtitle") or scene.get("body") or ""))

    if video_src:
        media_el = (
            f'<video class="ed-broll-media ed-broll-vid" data-kb="{kb_mode}" '
            f'data-offset="{vid_offset:.2f}" src="{_attr(video_src)}" '
            'muted playsinline preload="auto"></video>'
        )
    elif image_src:
        media_el = (
            f'<img class="ed-broll-media" data-kb="{kb_mode}" '
            f'src="{_attr(image_src)}" alt=""/>'
        )
    else:
        # Rich themed documentary atmospheric backdrop when no external file is supplied
        theme = str(scene.get("theme") or "geopolitics").strip().lower()
        if theme not in ("geopolitics", "finance_ticker", "oil_economy", "editorial_studio"):
            theme = "geopolitics"
        theme_svg = (
            '<svg class="ed-broll-art" viewBox="0 0 720 500" preserveAspectRatio="xMidYMid slice">'
            '<circle class="ed-parallax-slow" cx="560" cy="120" r="170" fill="none" stroke="rgba(255,255,255,0.10)" stroke-width="1.5" stroke-dasharray="6 8"/>'
            '<circle class="ed-parallax-slow" cx="560" cy="120" r="115" fill="none" stroke="rgba(250,204,21,0.16)" stroke-width="1.4"/>'
            '<circle class="ed-parallax-slow" cx="560" cy="120" r="62" fill="none" stroke="rgba(214,40,40,0.28)" stroke-width="1.6"/>'
            '<path class="ed-parallax-mid" d="M 0,340 Q 180,290 360,330 T 720,270" fill="none" stroke="rgba(56,189,248,0.28)" stroke-width="2.4"/>'
            '<path class="ed-parallax-mid" d="M 0,380 Q 210,330 410,365 T 720,315" fill="none" stroke="rgba(250,204,21,0.20)" stroke-width="1.8" stroke-dasharray="5 6"/>'
            '</svg>'
        )
        media_el = (
            f'<div class="ed-broll-media ed-broll-synth ed-broll-theme-{_attr(theme)}" data-kb="{kb_mode}">'
            '<div class="ed-broll-orb ed-broll-orb-1"></div>'
            '<div class="ed-broll-orb ed-broll-orb-2"></div>'
            '<div class="ed-broll-grid"></div>'
            + theme_svg
            + "</div>"
        )

    return (
        '<div class="ed-broll-frame anim" data-delay="0.06">'
        + media_el
        + '<div class="ed-broll-scrim"></div>'
        + (f'<div class="ed-broll-loc anim" data-delay="0.16">● {location}</div>' if location else "")
        + '<div class="ed-broll-lower">'
        + (f'<div class="ed-broll-stat anim" data-delay="0.18" dir="ltr">{stat}</div>' if stat else "")
        + f'<div class="ed-broll-headline anim" data-delay="0.22">{headline}</div>'
        + (f'<div class="ed-broll-sub anim" data-delay="0.30">{sub}</div>' if sub else "")
        + (f'<div class="ed-broll-src">{source}</div>' if source else "")
        + "</div></div>"
    )


def build_map_svg(scene: dict) -> str:
    """Build a stylized or real GeoJSON vector map SVG with deterministic camera zoom, routes & pins."""
    if scene.get("geojson") or scene.get("countries") or scene.get("camera_path"):
        from .geo_maps import build_geojson_map_svg
        return build_geojson_map_svg(scene)
    region_key = str(scene.get("region") or "libya").strip().lower()
    region = MAP_REGIONS.get(region_key, MAP_REGIONS["libya"])
    pins = scene.get("pins") or region["default_pins"]
    routes = scene.get("routes") or []
    focus = scene.get("focus") or region["default_focus"]
    fx = float(focus.get("x", 280))
    fy = float(focus.get("y", 180))
    fzoom = float(focus.get("zoom", 1.25))

    # Subtle lat/lon editorial grid
    grid_lines = []
    for gx in range(70, 560, 70):
        grid_lines.append(
            f'<line x1="{gx}" y1="0" x2="{gx}" y2="360" '
            'stroke="var(--line)" stroke-width="1" stroke-dasharray="4 6" opacity="0.65"/>'
        )
    for gy in range(60, 360, 60):
        grid_lines.append(
            f'<line x1="0" y1="{gy}" x2="560" y2="{gy}" '
            'stroke="var(--line)" stroke-width="1" stroke-dasharray="4 6" opacity="0.65"/>'
        )

    lands = "".join(
        f'<path class="map-land" d="{d}" fill="var(--card)" '
        'stroke="var(--ink)" stroke-width="2.4" stroke-linejoin="round"/>'
        for d in region["land_paths"]
    )

    wl = region.get("water_label")
    water_txt = (
        f'<text x="{wl["x"]}" y="{wl["y"]}" text-anchor="middle" '
        'fill="var(--muted)" font-size="14" font-weight="700" opacity="0.75">'
        f'{_esc(wl["text"])}</text>'
        if wl else ""
    )

    # Index pins by id for route resolution
    pin_by_id: dict[str, dict] = {}
    for idx, pin in enumerate(pins):
        pid = str(pin.get("id") or f"p{idx}")
        pin_by_id[pid] = pin

    route_els: list[str] = []
    for ridx, rt in enumerate(routes):
        p_from = pin_by_id.get(str(rt.get("from", "")))
        p_to = pin_by_id.get(str(rt.get("to", "")))
        if not (p_from and p_to):
            continue
        x1, y1 = float(p_from["x"]), float(p_from["y"])
        x2, y2 = float(p_to["x"]), float(p_to["y"])
        mx = (x1 + x2) / 2.0
        my = min(y1, y2) - 34.0
        est_len = math.hypot(x2 - x1, y2 - y1) * 1.25
        delay = round(0.28 + ridx * 0.24, 2)
        route_els.append(
            f'<path class="map-route" d="M {x1:.1f},{y1:.1f} Q {mx:.1f},{my:.1f} {x2:.1f},{y2:.1f}" '
            'fill="none" stroke="var(--accent)" stroke-width="3.2" stroke-linecap="round" '
            f'stroke-dasharray="{est_len:.1f}" stroke-dashoffset="{est_len:.1f}" '
            f'data-len="{est_len:.1f}" data-delay="{delay}"/>'
        )

    pin_els: list[str] = []
    for idx, pin in enumerate(pins):
        px = float(pin.get("x", 280))
        py = float(pin.get("y", 180))
        lbl = _esc(str(pin.get("label") or ""))
        val = _esc(str(pin.get("value") or ""))
        color = _attr(str(pin.get("color") or ("var(--accent)" if idx == 0 else "var(--blue)")))
        delay = round(0.18 + idx * 0.22, 2)
        # Position callout box above pin (or below if near top)
        box_y = py - 52 if py > 95 else py + 18
        box_x = max(72.0, min(488.0, px))
        pin_els.append(
            f'<g class="map-pin" data-delay="{delay}">'
            f'<circle class="map-ping" cx="{px:.1f}" cy="{py:.1f}" r="14" '
            f'fill="none" stroke="{color}" stroke-width="2.4" opacity="0.5"/>'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6.5" fill="{color}" '
            'stroke="var(--card)" stroke-width="2.2"/>'
            f'<g class="map-callout" transform="translate({box_x:.1f},{box_y:.1f})">'
            '<rect x="-66" y="-20" width="132" height="38" rx="10" '
            'fill="var(--ink)" opacity="0.93"/>'
            f'<text x="0" y="-3" text-anchor="middle" fill="var(--card)" '
            f'font-size="12.5" font-weight="800">{lbl}</text>'
            + (
                f'<text x="0" y="12" text-anchor="middle" fill="var(--marker)" '
                f'font-size="10.5" font-weight="700">{val}</text>'
                if val else ""
            )
            + "</g></g>"
        )

    return (
        f'<svg class="ed-map-svg" viewBox="{region["viewBox"]}" '
        f'data-fx="{fx:.1f}" data-fy="{fy:.1f}" data-fzoom="{fzoom:.2f}">'
        '<rect x="0" y="0" width="560" height="360" rx="16" fill="var(--paper)"/>'
        + "".join(grid_lines)
        + '<g class="map-cam">'
        + lands
        + water_txt
        + "".join(route_els)
        + "".join(pin_els)
        + "</g></svg>"
    )


def build_document_zoom_html(scene: dict) -> str:
    """Build an official document / evidence sheet with an animated spotlight magnifier."""
    doc_title = _esc(str(scene.get("doc_title") or scene.get("source") or "وثيقة رسمية"))
    doc_ref = _esc(str(scene.get("ref") or "DOC-2026"))
    lines = scene.get("lines") or [
        "البند الأول: مراجعة حسابات الإيرادات والإنفاق العام",
        "البند الثاني: رصد فجوة تمويلية وتجاوزات في المخصصات",
        "البند الثالث: توصية بتوحيد الميزانية وتعزيز الرقابة",
    ]
    focus_idx = int(scene.get("focus_line", min(1, max(0, len(lines) - 1))))
    callout_title = _esc(str(scene.get("callout_title") or "البند المحوري"))
    callout_value = _esc(str(scene.get("callout_value") or scene.get("stat") or ""))
    callout_note = _esc(str(scene.get("callout_note") or scene.get("body") or ""))

    line_divs = []
    for i, ln in enumerate(lines[:6]):
        is_focus = (i == focus_idx)
        cls = "ed-doc-line is-focus" if is_focus else "ed-doc-line"
        line_divs.append(f'<div class="{cls}">{_esc(str(ln))}</div>')

    return (
        '<div class="ed-doc-stage">'
        '<div class="ed-doc-sheet anim" data-delay="0.08">'
        '<div class="ed-doc-hdr">'
        f'<span class="ed-doc-title">{doc_title}</span>'
        f'<span class="ed-doc-ref" dir="ltr">{doc_ref}</span>'
        '</div>'
        '<div class="ed-doc-lines">' + "".join(line_divs) + "</div>"
        "</div>"
        '<div class="ed-doc-lens anim" data-delay="0.34">'
        f'<div class="ed-doc-lens-tag">{callout_title}</div>'
        + (f'<div class="ed-doc-lens-val" dir="ltr">{callout_value}</div>' if callout_value else "")
        + (f'<div class="ed-doc-lens-note">{callout_note}</div>' if callout_note else "")
        + "</div></div>"
    )




EDITORIAL_LOOKS: dict[str, dict] = {
    "clean_broadcast": {"grain": 0.0, "vignette": 0.08, "tilt_deg": 0.0},
    "vox_paper": {"grain": 0.045, "vignette": 0.14, "tilt_deg": 3.5},
    "investigative_noir": {"grain": 0.075, "vignette": 0.34, "tilt_deg": 4.2},
    "archive_vhs": {"grain": 0.095, "vignette": 0.28, "tilt_deg": 2.4},
}


def list_editorial_looks() -> list[str]:
    """Return all built-in deterministic editorial look presets."""
    return sorted(EDITORIAL_LOOKS.keys())


def build_scene_backdrop_html(scene: dict, scene_duration: float = 5.0) -> str:
    """Build an optional full-scene hybrid backdrop (single image/video or multi-beat broll_cuts)."""
    cuts = scene.get("broll_cuts")
    bd = scene.get("backdrop")
    if not cuts and not bd:
        return ""
    bd_cfg = bd if isinstance(bd, dict) else {}
    scrim = float(bd_cfg.get("scrim", 0.58))
    blur = float(bd_cfg.get("blur", 3.0))
    focus_rack = "1" if bd_cfg.get("focus_rack", True) else "0"
    tint = _attr(str(bd_cfg.get("tint") or "rgba(10,14,22,1)"))

    items = []
    if isinstance(cuts, list) and cuts:
        n = len(cuts)
        default_d = max(0.5, float(scene_duration) / n)
        cursor = 0.0
        for c in cuts:
            if isinstance(c, str):
                c = {"image": c}
            dur = float(c.get("duration") or default_d)
            kb = str(c.get("ken_burns") or "zoom_in").strip().lower()
            vid = str(c.get("video") or "").strip()
            img = str(c.get("image") or "").strip()
            off = float(c.get("video_offset") or 0.0)
            if vid:
                inner = (
                    f'<video class="ed-broll-media ed-broll-vid" data-kb="{_attr(kb)}" '
                    f'data-offset="{off:.2f}" src="{_attr(vid)}" muted playsinline preload="auto"></video>'
                )
            elif img:
                inner = f'<img class="ed-broll-media" data-kb="{_attr(kb)}" src="{_attr(img)}" alt=""/>'
            else:
                inner = (
                    f'<div class="ed-broll-media ed-broll-synth" data-kb="{_attr(kb)}">'
                    '<div class="ed-broll-orb ed-broll-orb-1"></div>'
                    '<div class="ed-broll-orb ed-broll-orb-2"></div></div>'
                )
            items.append(
                f'<div class="ed-bcut" data-cs="{cursor:.3f}" data-ce="{cursor + dur:.3f}">{inner}</div>'
            )
            cursor += dur
    else:
        kb = str(bd_cfg.get("ken_burns") or "zoom_in").strip().lower()
        vid = str(bd_cfg.get("video") or "").strip()
        img = str(bd_cfg.get("image") or "").strip()
        off = float(bd_cfg.get("video_offset") or 0.0)
        if vid:
            inner = (
                f'<video class="ed-broll-media ed-broll-vid" data-kb="{_attr(kb)}" '
                f'data-offset="{off:.2f}" src="{_attr(vid)}" muted playsinline preload="auto"></video>'
            )
        elif img:
            inner = f'<img class="ed-broll-media" data-kb="{_attr(kb)}" src="{_attr(img)}" alt=""/>'
        else:
            inner = (
                f'<div class="ed-broll-media ed-broll-synth" data-kb="{_attr(kb)}">'
                '<div class="ed-broll-orb ed-broll-orb-1"></div>'
                '<div class="ed-broll-orb ed-broll-orb-2"></div></div>'
            )
        items.append(f'<div class="ed-bcut" data-cs="0.000" data-ce="{scene_duration + 1.0:.3f}">{inner}</div>')

    return (
        f'<div class="ed-backdrop-layer" data-blur="{blur:.1f}" data-focus-rack="{focus_rack}">'
        + "".join(items)
        + f'<div class="ed-backdrop-scrim" style="opacity:{scrim:.2f};background:{tint}"></div>'
        + "</div>"
    )



def build_pdf_highlight_zoom_html(scene: dict) -> str:
    """Build a real PDF/screenshot (or stylized page) with animated camera zoom + yellow highlighter box."""
    src = _esc(str(scene.get("source") or "وثيقة رسمية"))
    img = str(scene.get("image") or "").strip()
    page_lines = scene.get("page_lines") or [
        "البند الأول: ملخص الحسابات والتقارير الدورية",
        "البند الثاني: رصد الفجوة التمويلية والتجاوزات المسجلة",
        "البند الثالث: التوصيات الرقابية والإجراءات التصحيحية",
    ]
    tb = scene.get("target_box") or {"x": 8, "y": 38, "w": 84, "h": 18, "zoom": 1.35}
    tx = float(tb.get("x", 8))
    ty = float(tb.get("y", 38))
    tw = float(tb.get("w", 84))
    th = float(tb.get("h", 18))
    tz = float(tb.get("zoom", 1.35))
    note = _esc(str(scene.get("caption_note") or scene.get("body") or ""))

    focus_idx = int(scene.get("focus_line", min(1, max(0, len(page_lines) - 1))))
    if img:
        page_inner = (
            f'<img class="ed-pdf-img" src="{_attr(img)}" alt=""/>'
            f'<div class="ed-pdf-hl" style="left:{tx:.1f}%;top:{ty:.1f}%;width:{tw:.1f}%;height:{th:.1f}%">'
            '<div class="ed-pdf-hl-fill"></div></div>'
        )
    else:
        rows_list = []
        for idx_l, ln in enumerate(page_lines[:8]):
            if idx_l == focus_idx:
                rows_list.append(
                    '<div class="ed-pdf-pline is-target">'
                    '<div class="ed-pdf-hl-fill"></div>'
                    f'<span class="ed-pdf-pline-txt">{_esc(str(ln))}</span></div>'
                )
            else:
                rows_list.append(f'<div class="ed-pdf-pline">{_esc(str(ln))}</div>')
        page_inner = f'<div class="ed-pdf-synth"><div class="ed-pdf-hdr">{src}</div>{"".join(rows_list)}</div>'

    return (
        '<div class="ed-pdf-stage">'
        f'<div class="ed-pdf-viewport anim" data-delay="0.08">'
        f'<div class="ed-pdf-cam" data-tx="{tx:.1f}" data-ty="{ty:.1f}" data-tw="{tw:.1f}" data-th="{th:.1f}" data-tz="{tz:.2f}">'
        + page_inner
        + "</div></div>"
        + (f'<div class="ed-pdf-note anim" data-delay="0.45">{note}</div>' if note else "")
        + "</div>"
    )


def build_evidence_board_html(scene: dict) -> str:
    """Build an investigative evidence board with pinned cards connected by animated red strings."""
    cards = scene.get("cards") or []
    links = scene.get("links") or []
    card_by_id: dict[str, dict] = {}
    card_divs: list[str] = []
    for i, c in enumerate(cards[:6]):
        if isinstance(c, str):
            c = {"id": f"c{i+1}", "title": c}
        cid = str(c.get("id") or f"c{i+1}")
        cx = max(2.0, min(64.0, float(c.get("x", 10 + (i % 2) * 48))))
        cy = max(4.0, min(68.0, float(c.get("y", 12 + (i // 2) * 34))))
        card_by_id[cid] = {"x": cx, "y": cy}
        rot = -2.2 if i % 2 == 0 else 2.0
        delay = round(0.12 + i * 0.18, 2)
        tag = _esc(str(c.get("tag") or ""))
        title = _esc(str(c.get("title") or ""))
        val = _esc(str(c.get("value") or ""))
        card_divs.append(
            f'<div class="ed-board-card anim" data-delay="{delay}" '
            f'style="left:{cx:.1f}%;top:{cy:.1f}%;--rot:{rot:.1f}deg">'
            '<div class="ed-board-pin"></div>'
            + (f'<div class="ed-board-tag">{tag}</div>' if tag else "")
            + f'<div class="ed-board-title">{title}</div>'
            + (f'<div class="ed-board-val" dir="ltr">{val}</div>' if val else "")
            + "</div>"
        )

    link_lines: list[str] = []
    for li, lk in enumerate(links):
        a = card_by_id.get(str(lk.get("from", "")))
        b = card_by_id.get(str(lk.get("to", "")))
        if not (a and b):
            continue
        x1, y1 = (a["x"] / 100.0) * 620.0 + 105.0, (a["y"] / 100.0) * 440.0 + 19.0
        x2, y2 = (b["x"] / 100.0) * 620.0 + 105.0, (b["y"] / 100.0) * 440.0 + 19.0
        dist = math.hypot(x2 - x1, y2 - y1)
        delay = round(0.32 + li * 0.25, 2)
        link_lines.append(
            f'<line class="ed-board-link" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            'stroke="var(--accent)" stroke-width="3.5" stroke-linecap="round" '
            f'stroke-dasharray="{dist:.1f}" stroke-dashoffset="{dist:.1f}" '
            f'data-len="{dist:.1f}" data-delay="{delay}"/>'
        )

    return (
        '<div class="ed-board-wrap anim" data-delay="0.06">'
        '<svg class="ed-board-svg" viewBox="0 0 620 440">'
        + "".join(link_lines)
        + "</svg>"
        + "".join(card_divs)
        + "</div>"
    )


def build_media_split_wipe_html(scene: dict) -> str:
    """Build a deterministic vertical-wiper comparison between two media/editorial panels."""
    left = scene.get("left") or scene.get("before") or {"badge": "قبل", "title": "الحالة الأولى"}
    right = scene.get("right") or scene.get("after") or {"badge": "بعد", "title": "الحالة الثانية"}

    def _side_inner(cfg: dict, cls: str) -> str:
        img = str(cfg.get("image") or "").strip()
        bg = (
            f'<img class="ed-wipe-img" src="{_attr(img)}" alt=""/>'
            if img else f'<div class="ed-wipe-synth {cls}"></div>'
        )
        badge = _esc(str(cfg.get("badge") or ""))
        title = _esc(str(cfg.get("title") or ""))
        stat = _esc(str(cfg.get("stat") or ""))
        return (
            bg
            + '<div class="ed-wipe-scrim"></div>'
            + '<div class="ed-wipe-copy">'
            + (f'<span class="ed-wipe-badge">{badge}</span>' if badge else "")
            + (f'<div class="ed-wipe-stat" dir="ltr">{stat}</div>' if stat else "")
            + f'<div class="ed-wipe-title">{title}</div>'
            + "</div>"
        )

    return (
        '<div class="ed-wipe-stage anim" data-delay="0.08">'
        '<div class="ed-wipe-layer ed-wipe-right">' + _side_inner(right, "ed-wipe-synth-r") + "</div>"
        '<div class="ed-wipe-layer ed-wipe-left">' + _side_inner(left, "ed-wipe-synth-l") + "</div>"
        '<div class="ed-wipe-bar"><div class="ed-wipe-knob">⇄</div></div>'
        "</div>"
    )


def build_chat_evidence_html(scene: dict) -> str:
    """Build a progressive documentary chat / official correspondence thread synced to setTime."""
    channel = _esc(str(scene.get("channel") or scene.get("source") or "سجل المراسلات"))
    messages = scene.get("messages") or []
    bubbles: list[str] = []
    for i, m in enumerate(messages[:6]):
        if isinstance(m, str):
            m = {"sender": "مرسل", "text": m, "side": "right" if i % 2 == 0 else "left"}
        side = "right" if str(m.get("side", "right")).lower() == "right" else "left"
        sender = _esc(str(m.get("sender") or ""))
        tm_lbl = _esc(str(m.get("time") or ""))
        txt = _esc(str(m.get("text") or ""))
        delay = round(0.16 + i * 0.45, 2)
        bubbles.append(
            f'<div class="ed-chat-msg ed-chat-{side}" data-delay="{delay}">'
            '<div class="ed-chat-meta">'
            f'<span class="ed-chat-sender">{sender}</span>'
            + (f'<span class="ed-chat-time">{tm_lbl}</span>' if tm_lbl else "")
            + "</div>"
            f'<div class="ed-chat-txt">{txt}</div></div>'
        )
    return (
        '<div class="ed-chat-shell anim" data-delay="0.08">'
        f'<div class="ed-chat-hdr"><span class="ed-chat-dot"></span>{channel}</div>'
        '<div class="ed-chat-body">' + "".join(bubbles) + "</div></div>"
    )



def build_annotations_html(scene: dict) -> str:
    """Build hand-drawn SVG documentary annotations (circle_draw, arrow_draw, underline_draw)."""
    annots = scene.get("annotations") or []
    if not isinstance(annots, list) or not annots:
        return ""
    items: list[str] = []
    for i, an in enumerate(annots[:4]):
        if not isinstance(an, dict):
            continue
        kind = str(an.get("type") or "circle_draw").strip().lower()
        ax = max(6.0, min(82.0, float(an.get("x", 22))))
        ay = max(12.0, min(76.0, float(an.get("y", 35))))
        delay = round(float(an.get("delay", 0.42 + i * 0.35)), 2)
        lbl = _esc(str(an.get("label") or ""))
        if kind == "arrow_draw":
            svg_in = (
                '<svg viewBox="0 0 120 70" width="110" height="64">'
                '<path class="ed-annot-path" d="M 10,56 Q 52,14 104,24" fill="none" stroke="var(--accent)" '
                'stroke-width="4" stroke-linecap="round" stroke-dasharray="140" stroke-dashoffset="140" '
                f'data-len="140" data-delay="{delay}"/>'
                '<path class="ed-annot-path" d="M 92,14 L 106,24 L 93,35" fill="none" stroke="var(--accent)" '
                'stroke-width="4" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="45" stroke-dashoffset="45" '
                f'data-len="45" data-delay="{delay + 0.25:.2f}"/></svg>'
            )
        elif kind == "underline_draw":
            svg_in = (
                '<svg viewBox="0 0 160 28" width="150" height="26">'
                '<path class="ed-annot-path" d="M 6,14 Q 80,6 154,15" fill="none" stroke="var(--accent)" '
                'stroke-width="4.5" stroke-linecap="round" stroke-dasharray="160" stroke-dashoffset="160" '
                f'data-len="160" data-delay="{delay}"/>'
                '<path class="ed-annot-path" d="M 14,22 Q 82,16 146,23" fill="none" stroke="var(--marker)" '
                'stroke-width="3.5" stroke-linecap="round" stroke-dasharray="145" stroke-dashoffset="145" '
                f'data-len="145" data-delay="{delay + 0.18:.2f}"/></svg>'
            )
        else:
            svg_in = (
                '<svg viewBox="0 0 140 84" width="132" height="78">'
                '<path class="ed-annot-path" d="M 22,42 C 18,12 122,10 124,42 C 126,74 16,74 26,38" '
                'fill="none" stroke="var(--accent)" stroke-width="4" stroke-linecap="round" '
                f'stroke-dasharray="310" stroke-dashoffset="310" data-len="310" data-delay="{delay}"/></svg>'
            )
        items.append(
            f'<div class="ed-annot-item" style="left:{ax:.1f}%;top:{ay:.1f}%">'
            + svg_in
            + (f'<span class="ed-annot-lbl" data-delay="{delay + 0.2:.2f}">{lbl}</span>' if lbl else "")
            + "</div>"
        )
    return '<div class="ed-annot-layer">' + "".join(items) + "</div>"


def build_source_ribbon_html(scene: dict) -> str:
    """Build a sleek broadcast source verification ribbon when scene.source_ribbon is provided."""
    src = str(scene.get("source_ribbon") or "").strip()
    if not src:
        return ""
    return (
        '<div class="ed-src-ribbon anim" data-delay="0.24">'
        '<span class="ed-src-dot"></span>'
        f'<span class="ed-src-txt">{_esc(src)}</span>'
        "</div>"
    )



def build_person_spotlight_html(scene: dict) -> str:
    """Build a documentary character/public-figure short video cutaway or portrait spotlight."""
    name = _esc(str(scene.get("name") or scene.get("author") or "الشخصية"))
    role = _esc(str(scene.get("role") or scene.get("subtitle") or ""))
    org = _esc(str(scene.get("organization") or ""))
    archive = _esc(str(scene.get("archive_year") or scene.get("badge") or ""))
    video_src = str(scene.get("video") or "").strip()
    image_src = str(scene.get("image") or "").strip()
    vid_offset = float(scene.get("video_offset") or 0.0)
    clip_dur = float(scene.get("clip_duration") or 0.0)
    quote = str(scene.get("quote") or "")
    highlights = scene.get("highlights") or []
    facts = scene.get("facts") or []
    initials = _esc((str(scene.get("name") or "ش").strip()[:2]).upper())

    if video_src:
        media_el = (
            f'<video class="ed-person-media ed-broll-vid" data-kb="zoom_in" '
            f'data-offset="{vid_offset:.2f}" data-clip-dur="{clip_dur:.2f}" '
            f'src="{_attr(video_src)}" muted playsinline preload="auto"></video>'
        )
    elif image_src:
        media_el = f'<img class="ed-person-media ed-broll-media" data-kb="zoom_in" src="{_attr(image_src)}" alt=""/>'
    else:
        media_el = (
            '<div class="ed-person-media ed-person-synth">'
            f'<div class="ed-person-monogram">{initials}</div>'
            '<div class="ed-person-ring"></div></div>'
        )

    facts_html = ""
    if facts:
        f_items = "".join(
            f'<div class="ed-person-fact anim" data-delay="{0.34 + 0.16 * i:.2f}">• {_esc(str(f))}</div>'
            for i, f in enumerate(facts[:3])
        )
        facts_html = f'<div class="ed-person-facts">{f_items}</div>'

    quote_html = (
        f'<div class="ed-person-quote anim" data-delay="0.28">«{_inject_highlights(quote, highlights)}»</div>'
        if quote else ""
    )

    return (
        '<div class="ed-person-stage">'
        '<div class="ed-person-frame anim" data-delay="0.08">'
        + media_el
        + '<div class="ed-person-scrim"></div>'
        + (f'<div class="ed-person-arch">● {archive}</div>' if archive else "")
        + '<div class="ed-person-lower anim" data-delay="0.18">'
        f'<div class="ed-person-name">{name}</div>'
        + (f'<div class="ed-person-role">{role}{(" — " + org) if org else ""}</div>' if (role or org) else "")
        + "</div></div>"
        + quote_html
        + facts_html
        + "</div>"
    )


def build_person_pip_html(scene: dict) -> str:
    """Build an optional Picture-in-Picture short video/portrait cutaway overlay for ANY scene."""
    pip = scene.get("person_pip")
    if not isinstance(pip, dict):
        return ""
    name = _esc(str(pip.get("name") or ""))
    role = _esc(str(pip.get("role") or ""))
    video_src = str(pip.get("video") or "").strip()
    image_src = str(pip.get("image") or "").strip()
    vid_offset = float(pip.get("video_offset") or 0.0)
    clip_dur = float(pip.get("clip_duration") or 0.0)
    start = float(pip.get("start", 0.6))
    end = float(pip.get("end", 4.2))
    pos = str(pip.get("position") or "top_left").strip().lower()
    if pos not in ("top_left", "top_right", "bottom_left", "bottom_right"):
        pos = "top_left"

    if video_src:
        media_el = (
            f'<video class="ed-pip-media ed-broll-vid" data-offset="{vid_offset:.2f}" '
            f'data-clip-dur="{clip_dur:.2f}" src="{_attr(video_src)}" muted playsinline preload="auto"></video>'
        )
    elif image_src:
        media_el = f'<img class="ed-pip-media" src="{_attr(image_src)}" alt=""/>'
    else:
        initials = _esc((str(pip.get("name") or "ش").strip()[:2]).upper())
        media_el = f'<div class="ed-pip-media ed-person-synth"><div class="ed-person-monogram sm">{initials}</div></div>'

    return (
        f'<div class="ed-pip-box ed-pip-{_attr(pos)}" data-ps="{start:.2f}" data-pe="{end:.2f}">'
        '<div class="ed-pip-vidwrap">' + media_el + "</div>"
        '<div class="ed-pip-bar">'
        f'<div class="ed-pip-name">{name}</div>'
        + (f'<div class="ed-pip-role">{role}</div>' if role else "")
        + "</div></div>"
    )

def editorial_media_css() -> str:
    """Return CSS rules for all 5 hybrid editorial media scenes (zero @keyframes/transition)."""
    return """
/* --- v3.5.0 Editorial Hybrid Media Scenes (deterministic setTime-driven) --- */
.ed-hl{position:relative;display:inline;padding:1px 6px;border-radius:6px;z-index:1}
.ed-hl-bg{position:absolute;top:2px;bottom:2px;right:0;width:0%;background:var(--marker);opacity:0.78;border-radius:5px;z-index:-1}
.ed-hl-txt{position:relative;z-index:1;color:var(--ink);font-weight:900}

/* news_clipping */
.ed-clip-stage{width:100%;display:flex;justify-content:center;align-items:center}
.ed-clip-card{width:100%;max-width:610px;background:var(--card);border:2.5px solid var(--ink);border-radius:14px;padding:22px 24px;box-shadow:7px 7px 0 var(--ink);position:relative;text-align:right}
.ed-clip-masthead{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:8px}
.ed-clip-pub{font-size:17px;font-weight:900;color:var(--accent);letter-spacing:0.3px}
.ed-clip-date{font-size:15px;font-weight:800;color:var(--muted);background:var(--paper);padding:3px 10px;border-radius:999px;border:1.5px solid var(--line)}
.ed-clip-rule{height:3px;background:var(--ink);margin-bottom:14px;border-radius:2px}
.ed-clip-headline{font-size:26px;font-weight:900;line-height:1.35;color:var(--ink);margin-bottom:12px}
.ed-clip-excerpt{font-size:20px;font-weight:600;line-height:1.68;color:var(--ink);opacity:0.94}
.ed-clip-stamp{display:inline-block;margin-top:14px;padding:4px 14px;border:2.5px solid var(--accent);color:var(--accent);font-size:16px;font-weight:900;border-radius:8px;transform:rotate(-2deg)}
.ed-clip-footer{margin-top:12px;padding-top:10px;border-top:1.5px dashed var(--line);font-size:14px;font-weight:700;color:var(--muted)}

/* social_post */
.ed-soc-stage{width:100%;display:flex;justify-content:center;align-items:center}
.ed-soc-card{width:100%;max-width:600px;background:var(--card);border:2.5px solid var(--line);border-radius:20px;padding:22px 24px;box-shadow:0 14px 36px rgba(0,0,0,0.10);text-align:right}
.ed-soc-hdr{display:flex;align-items:center;gap:12px;margin-bottom:14px}
.ed-soc-avatar{width:48px;height:48px;border-radius:50%;background:var(--accent);color:#fff;font-size:18px;font-weight:900;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.ed-soc-meta{flex:1;min-width:0}
.ed-soc-author{font-size:20px;font-weight:900;color:var(--ink);display:flex;align-items:center;gap:6px}
.ed-verified{flex-shrink:0}
.ed-soc-handle{font-size:15px;font-weight:700;color:var(--muted)}
.ed-soc-plat{font-size:14px;font-weight:800;color:var(--blue);background:var(--paper);padding:4px 12px;border-radius:999px;border:1.5px solid var(--line)}
.ed-soc-body{font-size:22px;font-weight:700;line-height:1.65;color:var(--ink);margin-bottom:14px}
.ed-soc-date{font-size:14px;font-weight:700;color:var(--muted);padding-bottom:10px;border-bottom:1.5px solid var(--line)}
.ed-soc-metrics{display:flex;gap:18px;flex-wrap:wrap;margin-top:10px;font-size:15px;color:var(--muted);font-weight:700}
.ed-soc-metric b{color:var(--ink);font-weight:900}

/* broll_overlay */
.ed-broll-frame{position:relative;width:100%;height:500px;border-radius:22px;overflow:hidden;border:2.5px solid var(--ink);box-shadow:0 16px 40px rgba(0,0,0,0.16);background:#0F172A}
.fmt-landscape .ed-broll-frame{height:380px}
.ed-broll-media{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform-origin:center center}
.ed-broll-synth{background:radial-gradient(circle at 25% 25%, rgba(228,87,46,0.42), transparent 55%),radial-gradient(circle at 80% 75%, rgba(46,134,171,0.45), transparent 55%),linear-gradient(135deg,#0B1120 0%,#1E293B 100%)}
.ed-broll-orb{position:absolute;border-radius:50%;filter:blur(28px);opacity:0.45}
.ed-broll-orb-1{width:240px;height:240px;top:-40px;right:-30px;background:var(--accent)}
.ed-broll-orb-2{width:260px;height:260px;bottom:-60px;left:-40px;background:var(--blue)}
.ed-broll-grid{position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,0.06) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,0.06) 1px,transparent 1px);background-size:36px 36px}
.ed-broll-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,14,22,0.18) 0%,rgba(10,14,22,0.52) 48%,rgba(10,14,22,0.92) 100%)}
.ed-broll-loc{position:absolute;top:18px;right:18px;background:rgba(15,23,42,0.82);color:#F8FAFC;border:1.5px solid rgba(255,255,255,0.22);padding:6px 14px;border-radius:999px;font-size:15px;font-weight:800}
.ed-broll-lower{position:absolute;left:22px;right:22px;bottom:22px;text-align:right;color:#F8FAFC}
.ed-broll-stat{display:inline-block;font-size:44px;font-weight:900;color:var(--marker);line-height:1.1;margin-bottom:6px}
.ed-broll-headline{font-size:28px;font-weight:900;line-height:1.32;color:#FFFFFF;margin-bottom:6px}
.ed-broll-sub{font-size:18px;font-weight:600;line-height:1.5;color:rgba(248,250,252,0.88)}
.ed-broll-src{margin-top:8px;font-size:13px;font-weight:700;color:rgba(248,250,252,0.65)}

/* map_spotlight */
.ed-map-card{width:100%;max-width:620px;background:var(--card);border:2.5px solid var(--ink);border-radius:20px;padding:14px;box-shadow:6px 6px 0 var(--ink)}
.ed-map-svg{width:100%;height:auto;display:block;border-radius:14px;overflow:hidden}

/* document_zoom */
.ed-doc-stage{position:relative;width:100%;max-width:610px;display:flex;flex-direction:column;gap:14px;align-items:center}
.ed-doc-sheet{width:100%;background:var(--card);border:2px solid var(--line);border-radius:16px;padding:18px 20px;text-align:right;box-shadow:0 8px 24px rgba(0,0,0,0.06)}
.ed-doc-hdr{display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;margin-bottom:12px;border-bottom:2px solid var(--ink)}
.ed-doc-title{font-size:18px;font-weight:900;color:var(--ink)}
.ed-doc-ref{font-size:14px;font-weight:800;color:var(--muted)}
.ed-doc-lines{display:flex;flex-direction:column;gap:8px}
.ed-doc-line{font-size:16px;font-weight:600;color:var(--muted);padding:7px 10px;border-radius:8px;background:var(--paper);opacity:0.65}
.ed-doc-line.is-focus{color:var(--ink);font-weight:900;opacity:1;border:2px solid var(--accent);background:var(--card)}
.ed-doc-lens{width:92%;background:var(--ink);color:var(--card);border-radius:16px;padding:16px 20px;text-align:right;box-shadow:0 14px 32px rgba(0,0,0,0.22);border:2.5px solid var(--marker)}
.ed-doc-lens-tag{font-size:14px;font-weight:800;color:var(--marker);margin-bottom:4px}
.ed-doc-lens-val{display:inline-block;font-size:34px;font-weight:900;color:#FFFFFF;line-height:1.15;margin-bottom:4px}
.ed-doc-lens-note{font-size:17px;font-weight:700;line-height:1.45;color:var(--card);opacity:0.94}

/* --- v3.6.0 Universal Backdrop, Multi-Beat B-Roll Cuts & Editorial Look Stack --- */
.ed-backdrop-layer{position:absolute;inset:0;z-index:0;overflow:hidden;pointer-events:none}
.ed-bcut{position:absolute;inset:0;opacity:0;overflow:hidden}
.ed-backdrop-scrim{position:absolute;inset:0;pointer-events:none}
.scene.has-backdrop > *:not(.ed-backdrop-layer){position:relative;z-index:2}
.scene.has-backdrop .title{color:#FFFFFF;text-shadow:0 3px 16px rgba(0,0,0,0.55)}
.scene.has-backdrop .subtitle{color:rgba(248,250,252,0.92);text-shadow:0 2px 10px rgba(0,0,0,0.45)}
.scene.has-backdrop .tag{background:rgba(15,23,42,0.82);color:#F8FAFC;border-color:rgba(255,255,255,0.22)}
.scene.has-backdrop .scenenum{color:rgba(248,250,252,0.85)}
.scene.has-backdrop .caption{color:#FFFFFF;text-shadow:0 2px 12px rgba(0,0,0,0.65)}
.scene.has-backdrop .w{color:#F8FAFC}
.scene.has-backdrop .cap-style-highlighter_bar .w.lit{color:var(--ink);text-shadow:none}
.ed-grain-overlay{position:absolute;inset:0;pointer-events:none;z-index:80;opacity:0;background-image:radial-gradient(rgba(255,255,255,0.28) 1px,transparent 0),radial-gradient(rgba(0,0,0,0.22) 1px,transparent 0);background-size:6px 6px,9px 9px;mix-blend-mode:overlay}
.ed-vignette-overlay{position:absolute;inset:0;pointer-events:none;z-index:79;background:radial-gradient(circle at 50% 45%,transparent 52%,rgba(0,0,0,0.65) 100%);opacity:0}
body[data-look="vox_paper"] .ed-grain-overlay{opacity:0.06}
body[data-look="vox_paper"] .ed-vignette-overlay{opacity:0.16}
body[data-look="investigative_noir"] .ed-grain-overlay{opacity:0.10}
body[data-look="investigative_noir"] .ed-vignette-overlay{opacity:0.38}
body[data-look="archive_vhs"] .ed-grain-overlay{opacity:0.12}
body[data-look="archive_vhs"] .ed-vignette-overlay{opacity:0.30}

/* --- v3.7.0 Documentary Evidence Kit (pdf_highlight_zoom, evidence_board, media_split_wipe, chat_evidence) --- */
.ed-pdf-stage{width:100%;max-width:610px;display:flex;flex-direction:column;gap:12px;align-items:center}
.ed-pdf-viewport{width:100%;height:420px;border-radius:16px;overflow:hidden;border:2.5px solid var(--ink);background:var(--card);box-shadow:7px 7px 0 var(--ink);position:relative}
.ed-pdf-cam{position:absolute;inset:0;transform-origin:center center}
.ed-pdf-img{width:100%;height:100%;object-fit:cover;display:block}
.ed-pdf-synth{padding:22px 24px;display:flex;flex-direction:column;gap:12px;text-align:right}
.ed-pdf-hdr{font-size:16px;font-weight:900;color:var(--accent);padding-bottom:8px;border-bottom:2px solid var(--ink)}
.ed-pdf-pline{position:relative;font-size:17px;font-weight:700;line-height:1.5;color:var(--ink);padding:8px 10px;background:var(--paper);border-radius:8px;overflow:hidden}
.ed-pdf-pline.is-target{border:2.5px solid var(--accent);font-weight:900;background:var(--card)}
.ed-pdf-pline-txt{position:relative;z-index:2}
.ed-pdf-hl{position:absolute;border:2.5px solid var(--accent);border-radius:8px;overflow:hidden;pointer-events:none}
.ed-pdf-hl-fill{position:absolute;top:0;bottom:0;right:0;width:0%;background:var(--marker);opacity:0.42}
.ed-pdf-note{font-size:17px;font-weight:800;color:var(--ink);background:var(--marker);padding:6px 16px;border-radius:999px;border:2px solid var(--ink)}

.ed-board-wrap{position:relative;direction:ltr;width:100%;max-width:620px;height:440px;background:var(--paper);border:2.5px solid var(--ink);border-radius:20px;box-shadow:7px 7px 0 var(--ink);overflow:hidden;background-image:radial-gradient(var(--line) 1.5px,transparent 1.5px);background-size:20px 20px}
.ed-board-svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:2}
.ed-board-card{position:absolute;direction:rtl;width:210px;background:var(--card);border:2.5px solid var(--ink);border-radius:14px;padding:12px 14px;box-shadow:4px 4px 0 var(--ink);text-align:right;z-index:3}
.ed-board-pin{width:14px;height:14px;border-radius:50%;background:var(--accent);border:2px solid var(--ink);margin:0 auto 6px}
.ed-board-tag{font-size:12px;font-weight:900;color:var(--blue);margin-bottom:2px}
.ed-board-title{font-size:17px;font-weight:900;color:var(--ink);line-height:1.3}
.ed-board-val{font-size:19px;font-weight:900;color:var(--accent);margin-top:4px}

.ed-wipe-stage{position:relative;direction:ltr;width:100%;max-width:620px;height:430px;border-radius:20px;overflow:hidden;border:2.5px solid var(--ink);box-shadow:7px 7px 0 var(--ink);background:#0F172A}
.ed-wipe-layer{position:absolute;inset:0;overflow:hidden}
.ed-wipe-img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.ed-wipe-synth{position:absolute;inset:0}
.ed-wipe-synth-l{background:linear-gradient(135deg,#1D4ED8 0%,#0F172A 100%)}
.ed-wipe-synth-r{background:linear-gradient(135deg,#B91C1C 0%,#18181B 100%)}
.ed-wipe-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0.22),rgba(0,0,0,0.72))}
.ed-wipe-copy{position:absolute;direction:rtl;bottom:24px;width:44%;text-align:right;color:#FFFFFF}
.ed-wipe-left .ed-wipe-copy{left:22px;right:auto}
.ed-wipe-right .ed-wipe-copy{right:22px;left:auto}
.ed-wipe-badge{display:inline-block;padding:4px 12px;border-radius:999px;background:var(--marker);color:#111827;font-size:14px;font-weight:900;margin-bottom:6px}
.ed-wipe-stat{font-size:38px;font-weight:900;color:#FFFFFF;line-height:1.1;margin-bottom:4px}
.ed-wipe-title{font-size:24px;font-weight:800;color:rgba(255,255,255,0.92)}
.ed-wipe-bar{position:absolute;top:0;bottom:0;left:50%;width:4px;background:#FFFFFF;z-index:10;box-shadow:0 0 14px rgba(0,0,0,0.6)}
.ed-wipe-knob{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:40px;height:40px;border-radius:50%;background:var(--marker);color:#111827;border:2.5px solid var(--ink);display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:900}

.ed-chat-shell{width:100%;max-width:600px;background:var(--card);border:2.5px solid var(--ink);border-radius:22px;overflow:hidden;box-shadow:7px 7px 0 var(--ink);text-align:right}
.ed-chat-hdr{display:flex;align-items:center;gap:8px;padding:12px 18px;background:var(--ink);color:var(--card);font-size:16px;font-weight:900}
.ed-chat-dot{width:10px;height:10px;border-radius:50%;background:#10B981}
.ed-chat-body{padding:16px;display:flex;flex-direction:column;gap:12px}
.ed-chat-msg{max-width:86%;padding:12px 16px;border-radius:16px;border:2px solid var(--ink);opacity:0}
.ed-chat-right{align-self:flex-start;background:var(--paper)}
.ed-chat-left{align-self:flex-end;background:var(--marker)}
.ed-chat-meta{display:flex;justify-content:space-between;gap:12px;font-size:13px;font-weight:800;color:var(--muted);margin-bottom:4px}
.ed-chat-left .ed-chat-meta{color:var(--ink);opacity:0.75}
.ed-chat-txt{font-size:18px;font-weight:800;line-height:1.45;color:var(--ink)}

/* --- v3.9.0 Precision Cartography & High-Craft Broadcast Polish --- */
.ed-broll-art{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.ed-broll-theme-finance_ticker{background:radial-gradient(circle at 20% 20%,rgba(16,185,129,0.32),transparent 52%),radial-gradient(circle at 80% 80%,rgba(56,189,248,0.34),transparent 54%),linear-gradient(135deg,#07131E 0%,#0F172A 100%)}
.ed-broll-theme-oil_economy{background:radial-gradient(circle at 25% 25%,rgba(245,158,11,0.36),transparent 52%),radial-gradient(circle at 75% 75%,rgba(214,40,40,0.35),transparent 55%),linear-gradient(135deg,#18120B 0%,#1F2937 100%)}
.ed-annot-layer{position:absolute;inset:0;pointer-events:none;z-index:18;direction:ltr}
.ed-annot-item{position:absolute;display:flex;flex-direction:column;align-items:center;gap:2px}
.ed-annot-lbl{direction:rtl;background:var(--accent);color:#FFFFFF;font-size:13px;font-weight:900;padding:3px 10px;border-radius:999px;box-shadow:0 4px 12px rgba(0,0,0,0.28);opacity:0}
.ed-src-ribbon{align-self:flex-start;display:inline-flex;align-items:center;gap:8px;background:rgba(15,23,42,0.88);color:#F8FAFC;border:1.5px solid rgba(255,255,255,0.22);border-right:4px solid var(--marker);padding:5px 14px;border-radius:10px;font-size:14px;font-weight:800;margin-top:8px;z-index:8;box-shadow:0 6px 16px rgba(0,0,0,0.18)}
.ed-src-dot{width:8px;height:8px;border-radius:50%;background:#10B981;flex-shrink:0}
.ed-seg-progress{position:absolute;top:12px;left:22px;right:22px;display:flex;gap:6px;z-index:55;direction:ltr}
.ed-seg-track{flex:1;height:5px;border-radius:999px;background:rgba(100,116,139,0.34);overflow:hidden}
.ed-seg-fill{height:100%;width:0%;background:var(--accent);border-radius:999px}

/* --- v4.0.0 Multi-Platform Social Styles + Person Spotlight + Picture-in-Picture Cutaway --- */
.ed-soc-avatar-img{width:48px;height:48px;border-radius:50%;object-fit:cover;border:2px solid var(--line);flex-shrink:0}
.ed-soc-media{margin-bottom:12px;border-radius:14px;overflow:hidden;border:1.5px solid var(--line);max-height:210px}
.ed-soc-media img{width:100%;height:100%;object-fit:cover;display:block}
.ed-soc-quoted{border:1.5px solid var(--line);border-radius:12px;padding:10px 14px;margin-bottom:12px;background:var(--paper)}
.ed-soc-q-author{font-size:14px;font-weight:900;color:var(--ink);margin-bottom:3px}
.ed-soc-q-txt{font-size:16px;font-weight:600;color:var(--muted);line-height:1.45}
.ed-soc-reacts{font-size:15px;font-weight:800;color:var(--ink);margin-top:8px}
.ed-soc-style-x{background:#0F1419;border-color:#2F3336;color:#E7E9EA}
.ed-soc-style-x .ed-soc-author,.ed-soc-style-x .ed-soc-body,.ed-soc-style-x .ed-soc-metric b{color:#E7E9EA}
.ed-soc-style-x .ed-soc-handle,.ed-soc-style-x .ed-soc-date,.ed-soc-style-x .ed-soc-metric{color:#71767B}
.ed-soc-style-x .ed-soc-plat{background:#16181C;color:#FFFFFF;border-color:#2F3336;font-size:18px}
.ed-soc-style-x .ed-soc-quoted{background:#16181C;border-color:#2F3336}
.ed-soc-style-x .ed-soc-q-author{color:#E7E9EA}
.ed-soc-style-x .ed-soc-q-txt{color:#8B98A5}
.ed-soc-style-x .ed-hl-txt{color:#0F1419}
.ed-soc-style-facebook{border-top:5px solid #1877F2}
.ed-soc-style-facebook .ed-soc-plat{background:#E7F3FF;color:#1877F2;border-color:#BFDFFF}
.ed-soc-style-instagram .ed-soc-avatar,.ed-soc-style-instagram .ed-soc-avatar-img{border:3px solid #E1306C}
.ed-soc-style-instagram .ed-soc-plat{background:#FCE7F3;color:#BE185D;border-color:#FBCFE8}

.ed-person-stage{width:100%;max-width:610px;display:flex;flex-direction:column;gap:12px;align-items:center}
.ed-person-frame{position:relative;width:100%;height:340px;border-radius:20px;overflow:hidden;border:2.5px solid var(--ink);box-shadow:7px 7px 0 var(--ink);background:#0F172A}
.ed-person-media{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.ed-person-synth{display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 50% 40%,#1E3A5F 0%,#0B1120 100%)}
.ed-person-monogram{width:110px;height:110px;border-radius:50%;background:var(--accent);color:#FFFFFF;font-size:40px;font-weight:900;display:flex;align-items:center;justify-content:center;border:3px solid #FFFFFF;z-index:2}
.ed-person-monogram.sm{width:54px;height:54px;font-size:20px}
.ed-person-ring{position:absolute;width:160px;height:160px;border-radius:50%;border:2px dashed rgba(255,255,255,0.28)}
.ed-person-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,14,22,0.12) 0%,rgba(10,14,22,0.88) 100%)}
.ed-person-arch{position:absolute;top:14px;right:14px;background:rgba(214,40,40,0.92);color:#FFFFFF;padding:4px 12px;border-radius:999px;font-size:13px;font-weight:900}
.ed-person-lower{position:absolute;left:18px;right:18px;bottom:16px;text-align:right;border-right:4px solid var(--marker);padding-right:12px}
.ed-person-name{font-size:28px;font-weight:900;color:#FFFFFF;line-height:1.2}
.ed-person-role{font-size:16px;font-weight:700;color:rgba(248,250,252,0.86);margin-top:3px}
.ed-person-quote{width:100%;background:var(--card);border:2px solid var(--ink);border-radius:14px;padding:12px 16px;font-size:19px;font-weight:800;line-height:1.5;color:var(--ink);text-align:right}
.ed-person-facts{width:100%;display:flex;flex-direction:column;gap:6px;text-align:right}
.ed-person-fact{background:var(--paper);border:1.5px solid var(--line);border-radius:10px;padding:7px 12px;font-size:16px;font-weight:700;color:var(--ink)}

.ed-pip-box{position:absolute;width:186px;border-radius:16px;overflow:hidden;border:2.5px solid #FFFFFF;box-shadow:0 14px 34px rgba(0,0,0,0.45);background:#0F172A;z-index:25;opacity:0;pointer-events:none}
.ed-pip-top_left{top:92px;left:22px}
.ed-pip-top_right{top:92px;right:22px}
.ed-pip-bottom_left{bottom:175px;left:22px}
.ed-pip-bottom_right{bottom:175px;right:22px}
.ed-pip-vidwrap{position:relative;width:100%;height:122px;overflow:hidden}
.ed-pip-media{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.ed-pip-bar{padding:6px 10px;background:rgba(15,23,42,0.94);text-align:right;border-top:2px solid var(--marker)}
.ed-pip-name{font-size:13px;font-weight:900;color:#FFFFFF;line-height:1.2}
.ed-pip-role{font-size:11px;font-weight:700;color:#CBD5E1}
"""


def editorial_media_js() -> str:
    """Return deterministic setTime(t) JS snippet for all 5 hybrid editorial media scenes."""
    return """
  // --- v3.5.0 Editorial Hybrid Media deterministic animations ---
  // 1) Progressive marker highlighter sweep (.ed-hl-bg)
  root.querySelectorAll('.ed-hl').forEach(el => {
    const d = parseFloat(el.dataset.delay || '0.28');
    const p = Math.min(1, Math.max(0, (local - d) / 0.55));
    const bg = el.querySelector('.ed-hl-bg');
    if (bg) bg.style.width = (easeOutCubic(p) * 100).toFixed(1) + '%';
  });

  // 2) Documentary zoom & 3D tilt unified cleanly below (zero transform overwrite)

  // 3) Full-bleed B-Roll Ken Burns + deterministic video scrubbing
  root.querySelectorAll('.ed-broll-media').forEach(el => {
    const mode = el.dataset.kb || 'zoom_in';
    let s = 1.0, tx = 0, ty = 0;
    if (mode === 'zoom_in') { s = 1.0 + 0.10 * scProg; }
    else if (mode === 'zoom_out') { s = 1.10 - 0.10 * scProg; }
    else if (mode === 'pan_left') { s = 1.10; tx = (0.5 - scProg) * 32; }
    else if (mode === 'pan_right') { s = 1.10; tx = (scProg - 0.5) * 32; }
    else if (mode === 'tilt_up') { s = 1.10; ty = (0.5 - scProg) * 26; }
    el.style.transform = 'scale(' + s.toFixed(4) + ') translate(' + tx.toFixed(1) + 'px,' + ty.toFixed(1) + 'px)';
    if (el.tagName === 'VIDEO' && el.readyState >= 1) {
      const off = parseFloat(el.dataset.offset || '0');
      const targetT = off + Math.max(0, local);
      if (Math.abs((el.currentTime || 0) - targetT) > 0.02) {
        try { el.currentTime = targetT; } catch (_) {}
      }
    }
  });

  // 4) Animated vector map camera zoom + route draw + pulsing pins
  root.querySelectorAll('.ed-map-svg').forEach(svg => {
    const fx = parseFloat(svg.dataset.fx || '280');
    const fy = parseFloat(svg.dataset.fy || '180');
    const fz = parseFloat(svg.dataset.fzoom || '1.25');
    const cam = svg.querySelector('.map-cam');
    if (cam) {
      const rawPath = svg.dataset.camPath || '';
      let curX = fx, curY = fy, curZ = 1.0 + (fz - 1.0) * easeOutCubic(Math.min(1, Math.max(0, local / 1.4)));
      if (rawPath) {
        try {
          const stops = JSON.parse(rawPath);
          if (Array.isArray(stops) && stops.length >= 2) {
            let a = stops[0], b = stops[stops.length - 1];
            for (let si = 0; si < stops.length - 1; si++) {
              if (local >= stops[si].t && local <= stops[si + 1].t) { a = stops[si]; b = stops[si + 1]; break; }
              if (local < stops[0].t) { a = stops[0]; b = stops[0]; break; }
            }
            const span = Math.max(0.001, b.t - a.t);
            const u = easeOutCubic(Math.min(1, Math.max(0, (local - a.t) / span)));
            curX = a.x + (b.x - a.x) * u;
            curY = a.y + (b.y - a.y) * u;
            curZ = a.z + (b.z - a.z) * u;
          }
        } catch (_) {}
      }
      const dx = 280 - curX * curZ;
      const dy = 180 - curY * curZ;
      cam.setAttribute('transform', 'translate(' + dx.toFixed(2) + ',' + dy.toFixed(2) + ') scale(' + curZ.toFixed(4) + ')');
    }
    svg.querySelectorAll('.map-route').forEach(rt => {
      const len = parseFloat(rt.dataset.len || '200');
      const d = parseFloat(rt.dataset.delay || '0.28');
      const p = Math.min(1, Math.max(0, (local - d) / 0.85));
      rt.style.strokeDashoffset = ((1 - easeOutCubic(p)) * len).toFixed(2);
    });
    svg.querySelectorAll('.map-pin').forEach((pin, pi) => {
      const d = parseFloat(pin.dataset.delay || '0.18');
      const p = Math.min(1, Math.max(0, (local - d) / 0.35));
      pin.style.opacity = p.toFixed(3);
      const ping = pin.querySelector('.map-ping');
      if (ping) {
        const pulse = (local * 1.4 + pi * 0.45) % 1.0;
        ping.setAttribute('r', (8 + pulse * 14).toFixed(2));
        ping.setAttribute('opacity', (0.75 * (1 - pulse)).toFixed(3));
      }
    });
  });


  // --- v3.6.0 Universal Backdrop Multi-Beat Cuts, Focus Rack, 3D Tilt & Deterministic Grain ---
  root.querySelectorAll('.ed-backdrop-layer').forEach(layer => {
    const baseBlur = parseFloat(layer.dataset.blur || '3');
    const rack = layer.dataset.focusRack === '1';
    const rackP = rack ? easeOutCubic(Math.min(1, Math.max(0, (local - 0.15) / 0.55))) : 0;
    const curBlur = rack ? (baseBlur * (0.25 + 0.75 * rackP)) : baseBlur;
    layer.style.filter = curBlur > 0.1 ? ('blur(' + curBlur.toFixed(2) + 'px)') : '';

    const cuts = Array.from(layer.querySelectorAll('.ed-bcut'));
    cuts.forEach((cut, ci) => {
      const cs = parseFloat(cut.dataset.cs || '0');
      const ce = parseFloat(cut.dataset.ce || '999');
      const isLast = (ci === cuts.length - 1);
      const active = (local >= cs && (local < ce || isLast)) || (ci === 0 && local < cs);
      let op = 0;
      if (active) {
        const fadeIn = ci === 0 ? 1 : Math.min(1, Math.max(0, (local - cs) / 0.25));
        op = fadeIn;
      }
      cut.style.opacity = op.toFixed(3);
    });
  });

  // Unified smoothstep documentary zoom + 3D perspective card tilt (zero snap/overwrite)
  const useTilt = !!(document.body && document.body.dataset && document.body.dataset.tilt3d === '1');
  root.querySelectorAll('.ed-clip-card, .ed-soc-card, .ed-doc-sheet, .ed-map-card').forEach((card, ci) => {
    const d = parseFloat(card.dataset.delay || '0.10');
    const aft = local - d - 0.45;
    if (aft > 0) {
      const b = Math.min(1, aft / 0.35);
      const sb = b * b * (3 - 2 * b);
      const isClip = card.classList.contains('ed-clip-card');
      const z = isClip ? (1.0 + sb * 0.028 * scProg) : 1.0;
      const rz = isClip ? (sb * (-0.9 + 0.5 * scProg)) : 0;
      if (useTilt) {
        const ry = sb * Math.sin(aft * 0.9 + ci) * 3.0 * ms;
        const rx = sb * Math.cos(aft * 0.7 + ci) * 1.6 * ms;
        card.style.transform =
          'perspective(1100px) scale(' + z.toFixed(4) + ') rotateZ(' + rz.toFixed(2) +
          'deg) rotateY(' + ry.toFixed(2) + 'deg) rotateX(' + rx.toFixed(2) + 'deg)';
      } else if (isClip) {
        card.style.transform = 'scale(' + z.toFixed(4) + ') rotate(' + rz.toFixed(2) + 'deg)';
      }
    }
  });

  // Deterministic frame-seeded grain drift
  const grainEl = document.getElementById('edGrain');
  if (grainEl) {
    const gx = Math.round(((Math.sin(t * 71.3) * 43758.5453) % 1) * 18);
    const gy = Math.round(((Math.cos(t * 53.7) * 29431.1234) % 1) * 18);
    grainEl.style.backgroundPosition = gx + 'px ' + gy + 'px, ' + (-gy) + 'px ' + gx + 'px';
  }


  // --- v3.7.0 Documentary Evidence Kit deterministic animations ---
  // pdf_highlight_zoom: zoom onto target box + sweep yellow highlight
  root.querySelectorAll('.ed-pdf-cam').forEach(cam => {
    const tx = parseFloat(cam.dataset.tx || '8');
    const ty = parseFloat(cam.dataset.ty || '38');
    const tw = parseFloat(cam.dataset.tw || '84');
    const th = parseFloat(cam.dataset.th || '18');
    const tz = parseFloat(cam.dataset.tz || '1.35');
    const zp = easeOutCubic(Math.min(1, Math.max(0, (local - 0.15) / 0.85)));
    const curZ = 1.0 + (tz - 1.0) * zp;
    const cx = tx + tw / 2, cy = ty + th / 2;
    const ox = (50 - cx) * (curZ - 1.0) * 0.7;
    const oy = (50 - cy) * (curZ - 1.0) * 0.7;
    cam.style.transform = 'translate(' + ox.toFixed(2) + '%,' + oy.toFixed(2) + '%) scale(' + curZ.toFixed(4) + ')';
    const fill = cam.querySelector('.ed-pdf-hl-fill');
    if (fill) {
      const hp = easeOutCubic(Math.min(1, Math.max(0, (local - 0.55) / 0.65)));
      fill.style.width = (hp * 100).toFixed(1) + '%';
    }
  });

  // evidence_board: progressive red string drawing
  root.querySelectorAll('.ed-board-link').forEach(ln => {
    const len = parseFloat(ln.dataset.len || '200');
    const d = parseFloat(ln.dataset.delay || '0.32');
    const p = Math.min(1, Math.max(0, (local - d) / 0.75));
    ln.style.strokeDashoffset = ((1 - easeOutCubic(p)) * len).toFixed(2);
  });

  // media_split_wipe: deterministic animated vertical wiper
  root.querySelectorAll('.ed-wipe-stage').forEach(st => {
    const wp = 20 + 60 * (0.5 - 0.5 * Math.cos(Math.min(1, Math.max(0, (local - 0.2) / Math.max(1.2, scDur - 0.6))) * Math.PI));
    const leftLayer = st.querySelector('.ed-wipe-left');
    const bar = st.querySelector('.ed-wipe-bar');
    if (leftLayer) leftLayer.style.clipPath = 'inset(0 ' + (100 - wp).toFixed(1) + '% 0 0)';
    if (bar) bar.style.left = wp.toFixed(1) + '%';
  });

  // chat_evidence: progressive message bubble reveal
  root.querySelectorAll('.ed-chat-msg').forEach(msg => {
    const d = parseFloat(msg.dataset.delay || '0.16');
    const p = Math.min(1, Math.max(0, (local - d) / 0.32));
    const e = easeOutCubic(p);
    msg.style.opacity = e.toFixed(3);
    msg.style.transform = 'translateY(' + ((1 - e) * 16).toFixed(1) + 'px)';
  });


  // --- v3.9.0 Precision Map Beacons, Live Coord HUD, Hand-Drawn Annotations & Segmented Progress ---
  root.querySelectorAll('.map-beacon').forEach(bc => {
    const d = parseFloat(bc.dataset.delay || '0.28');
    const p = Math.min(1, Math.max(0, (local - d) / 0.85));
    if (p > 0.02) {
      const u = (local >= d + 0.85) ? ((local * 0.55) % 1.0) : easeOutCubic(p);
      const x1 = parseFloat(bc.dataset.x1), y1 = parseFloat(bc.dataset.y1);
      const mx = parseFloat(bc.dataset.mx), my = parseFloat(bc.dataset.my);
      const x2 = parseFloat(bc.dataset.x2), y2 = parseFloat(bc.dataset.y2);
      const inv = 1 - u;
      const bx = inv * inv * x1 + 2 * inv * u * mx + u * u * x2;
      const by = inv * inv * y1 + 2 * inv * u * my + u * u * y2;
      bc.setAttribute('cx', bx.toFixed(1));
      bc.setAttribute('cy', by.toFixed(1));
      bc.setAttribute('opacity', '1');
    } else {
      bc.setAttribute('opacity', '0');
    }
  });

  // Live lat/lon coordinate HUD updates along camera_path
  root.querySelectorAll('.ed-geojson-map').forEach(svg => {
    const hud = svg.querySelector('.map-coord-hud');
    const rawPath = svg.dataset.camPath || '';
    if (hud && rawPath) {
      try {
        const stops = JSON.parse(rawPath);
        if (Array.isArray(stops) && stops.length >= 2) {
          let a = stops[0], b = stops[stops.length - 1];
          for (let si = 0; si < stops.length - 1; si++) {
            if (local >= stops[si].t && local <= stops[si + 1].t) { a = stops[si]; b = stops[si + 1]; break; }
            if (local < stops[0].t) { a = stops[0]; b = stops[0]; break; }
          }
          const span = Math.max(0.001, b.t - a.t);
          const u = easeOutCubic(Math.min(1, Math.max(0, (local - a.t) / span)));
          const lat = (a.lat || 0) + ((b.lat || 0) - (a.lat || 0)) * u;
          const lon = (a.lon || 0) + ((b.lon || 0) - (a.lon || 0)) * u;
          hud.textContent = Math.abs(lat).toFixed(2) + '°' + (lat >= 0 ? 'N ' : 'S ') + Math.abs(lon).toFixed(2) + '°' + (lon >= 0 ? 'E' : 'W');
        }
      } catch (_) {}
    }
  });

  // Hand-drawn SVG annotation stroke draw + label pop
  root.querySelectorAll('.ed-annot-path').forEach(pEl => {
    const len = parseFloat(pEl.dataset.len || '150');
    const d = parseFloat(pEl.dataset.delay || '0.42');
    const p = Math.min(1, Math.max(0, (local - d) / 0.55));
    pEl.style.strokeDashoffset = ((1 - easeOutCubic(p)) * len).toFixed(1);
  });
  root.querySelectorAll('.ed-annot-lbl').forEach(lb => {
    const d = parseFloat(lb.dataset.delay || '0.62');
    const p = Math.min(1, Math.max(0, (local - d) / 0.28));
    lb.style.opacity = easeOutCubic(p).toFixed(3);
  });

  // Subtle multi-layer parallax on themed atmospheric B-Roll SVG art
  root.querySelectorAll('.ed-parallax-slow').forEach(el => {
    el.setAttribute('transform', 'translate(' + ((scProg - 0.5) * 14).toFixed(1) + ',' + ((scProg - 0.5) * 8).toFixed(1) + ')');
  });
  root.querySelectorAll('.ed-parallax-mid').forEach(el => {
    el.setAttribute('transform', 'translate(' + ((0.5 - scProg) * 24).toFixed(1) + ',0)');
  });

  // Segmented story progress bar (when enabled)
  document.querySelectorAll('.ed-seg-fill').forEach((seg, si) => {
    if (si < SCENES.length) {
      const s = SCENES[si];
      const sp = clamped <= s.start ? 0 : (clamped >= s.end ? 1 : (clamped - s.start) / Math.max(0.001, s.end - s.start));
      seg.style.width = (sp * 100).toFixed(1) + '%';
    }
  });


  // --- v4.0.0 Character Video Cutaways (person_spotlight + universal person_pip) ---
  root.querySelectorAll('.ed-broll-vid').forEach(vid => {
    if (vid.readyState >= 1) {
      const off = parseFloat(vid.dataset.offset || '0');
      const clipDur = parseFloat(vid.dataset.clipDur || '0');
      const rel = clipDur > 0 ? (Math.max(0, local) % clipDur) : Math.max(0, local);
      const targetT = off + rel;
      if (Math.abs((vid.currentTime || 0) - targetT) > 0.02) {
        try { vid.currentTime = targetT; } catch (_) {}
      }
    }
  });
  root.querySelectorAll('.ed-pip-box').forEach(pip => {
    const ps = parseFloat(pip.dataset.ps || '0.6');
    const pe = parseFloat(pip.dataset.pe || '4.2');
    let op = 0, ty = 14;
    if (local >= ps && local <= pe) {
      const inP = Math.min(1, (local - ps) / 0.28);
      const outP = Math.min(1, (pe - local) / 0.28);
      const e = easeOutCubic(Math.min(inP, outP));
      op = e;
      ty = (1 - e) * 14;
    }
    pip.style.opacity = op.toFixed(3);
    pip.style.transform = 'translateY(' + ty.toFixed(1) + 'px)';
  });

  // 5) Document magnifier subtle lift
  root.querySelectorAll('.ed-doc-lens').forEach(el => {
    if (local >= 0.75) {
      const s = 1.0 + 0.018 * ms * Math.sin((local - 0.75) * 2.2 * ms);
      el.style.transform = 'scale(' + s.toFixed(4) + ')';
    }
  });
"""
