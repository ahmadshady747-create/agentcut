"""Smart Media Resolver & Local Asset Cache for AgentCut v3.8.0.

Resolves local images/videos, rasterizes PDF pages (via pypdfium2 or pdftoppm)
into cached PNGs for `pdf_highlight_zoom`, optionally embeds small local assets
as data URIs, and provides an offline-safe Wikimedia/Pexels stock media lookup
hook (`allow_network=False` by default).
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import mimetypes
import os
import pathlib
import shutil
import subprocess
import urllib.parse
import urllib.request


def _sha_key(parts: list[str]) -> str:
    h = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return h[:16]


def file_to_data_uri(path: str) -> str | None:
    """Convert an existing local image file into a base64 data URI."""
    p = pathlib.Path(path)
    if not p.is_file():
        return None
    mime, _ = mimetypes.guess_type(str(p))
    mime = mime or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def rasterize_pdf_page(
    pdf_path: str,
    page: int = 1,
    cache_dir: str | None = None,
    dpi: int = 150,
) -> tuple[bool, str]:
    """Render a 1-indexed PDF page to a cached PNG using pypdfium2 or pdftoppm."""
    src = pathlib.Path(pdf_path)
    if not src.is_file():
        return False, f"PDF not found: {pdf_path}"
    cdir = pathlib.Path(cache_dir or (src.parent / ".agentcut_media_cache"))
    cdir.mkdir(parents=True, exist_ok=True)
    key = _sha_key([str(src.resolve()), str(src.stat().st_mtime_ns), str(page), str(dpi)])
    out_png = cdir / f"pdf_{key}_p{page}.png"
    if out_png.is_file():
        return True, str(out_png)

    # Attempt 1: pypdfium2
    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(str(src))
        idx = max(0, min(len(doc) - 1, int(page) - 1))
        bmp = doc[idx].render(scale=dpi / 72.0)
        pil_img = bmp.to_pil()
        pil_img.save(str(out_png), format="PNG")
        return True, str(out_png)
    except Exception:
        pass

    # Attempt 2: pdftoppm CLI
    if shutil.which("pdftoppm"):
        prefix = cdir / f"pdf_{key}"
        res = subprocess.run(
            ["pdftoppm", "-png", "-r", str(dpi), "-f", str(page), "-l", str(page), str(src), str(prefix)],
            capture_output=True, text=True,
        )
        if res.returncode == 0:
            matches = sorted(cdir.glob(f"pdf_{key}-*.png"))
            if matches:
                matches[0].rename(out_png)
                return True, str(out_png)

    return False, "No PDF rasterizer (pypdfium2 or pdftoppm) available"


def search_wikimedia_image(query: str, timeout: float = 8.0) -> str | None:
    """Query Wikimedia Commons API for a free-licensed image URL (network-only)."""
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": "3",
        "prop": "imageinfo",
        "iiprop": "url",
        "format": "json",
    })
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AgentCut/3.8.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    pages = (data.get("query") or {}).get("pages") or {}
    for page in pages.values():
        info = page.get("imageinfo") or []
        if info and info[0].get("url"):
            return str(info[0]["url"])
    return None



_WIKIMEDIA_USER_AGENT = "AgentCut/3.8.0"
_WIKIMEDIA_DOWNLOAD_TIMEOUT = 15.0
_WIKIMEDIA_MAX_BYTES = 8 * 1024 * 1024
_WIKIMEDIA_VALID_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"})


def _download_wikimedia_image(
    url: str,
    cache_dir: pathlib.Path,
    timeout: float = _WIKIMEDIA_DOWNLOAD_TIMEOUT,
    max_bytes: int = _WIKIMEDIA_MAX_BYTES,
) -> str | None:
    """Download a Wikimedia image URL into cache_dir/wikimedia/<sha16>.<ext>.

    Returns the local path string on success, or None if the download fails or
    exceeds max_bytes (8 MB). Never raises.
    """
    try:
        parsed = urllib.parse.urlparse(url)
        ext = pathlib.Path(parsed.path).suffix.lower()
        if ext not in _WIKIMEDIA_VALID_EXTS:
            ext = ".jpg"
        wm_dir = cache_dir / "wikimedia"
        wm_dir.mkdir(parents=True, exist_ok=True)
        dest = wm_dir / f"{_sha_key([url])}{ext}"
        if dest.is_file() and dest.stat().st_size > 0:
            return str(dest)

        req = urllib.request.Request(url, headers={"User-Agent": _WIKIMEDIA_USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            cl_hdr = resp.headers.get("Content-Length") if getattr(resp, "headers", None) else None
            if cl_hdr:
                try:
                    if int(cl_hdr) > max_bytes:
                        return None
                except ValueError:
                    pass
            data = resp.read(max_bytes + 1)
        if not data or len(data) > max_bytes:
            return None
        dest.write_bytes(data)
        return str(dest)
    except Exception:
        return None


def resolve_spec_media(
    spec: dict,
    base_dir: str = ".",
    cache_dir: str | None = None,
    embed_local: bool = False,
    allow_network: bool = False,
) -> tuple[dict, dict]:
    """Resolve local paths, PDF page sources, and optional media_query fields across a spec."""
    out = copy.deepcopy(spec)
    report: dict = {"resolved": [], "missing": [], "pdf_pages": [], "network_queries": []}
    base = pathlib.Path(base_dir)

    def _resolve_ref(val: str) -> str:
        if not val or val.startswith(("http://", "https://", "data:")):
            return val
        cand = pathlib.Path(val) if os.path.isabs(val) else (base / val)
        if cand.is_file():
            if embed_local and cand.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
                uri = file_to_data_uri(str(cand))
                if uri:
                    report["resolved"].append(str(cand))
                    return uri
            report["resolved"].append(str(cand))
            return str(cand)
        report["missing"].append(val)
        return val

    for sc in out.get("scenes") or []:
        # 1. PDF page source -> cached PNG
        pdf_src = sc.get("pdf_source")
        if isinstance(pdf_src, dict) and pdf_src.get("file"):
            pdf_file = str(pdf_src["file"])
            abs_pdf = pdf_file if os.path.isabs(pdf_file) else str(base / pdf_file)
            ok, result = rasterize_pdf_page(
                abs_pdf,
                page=int(pdf_src.get("page", 1)),
                cache_dir=cache_dir,
                dpi=int(pdf_src.get("dpi", 150)),
            )
            if ok:
                sc["image"] = _resolve_ref(result)
                report["pdf_pages"].append({"scene": sc.get("id"), "png": result})
            else:
                report["missing"].append(result)

        # 2. Optional stock media_query (offline-safe)
        mq = sc.get("media_query")
        if isinstance(mq, str) and mq.strip() and not sc.get("image"):
            q_clean = mq.strip()
            if allow_network:
                try:
                    found = search_wikimedia_image(q_clean)
                    if found:
                        cdir = pathlib.Path(cache_dir) if cache_dir else (base / ".agentcut_media_cache")
                        local_path = _download_wikimedia_image(found, cdir)
                        if local_path:
                            sc["image"] = local_path
                            report["network_queries"].append({
                                "scene": sc.get("id"),
                                "query": q_clean,
                                "url": found,
                                "local_path": local_path,
                            })
                        else:
                            sc["image"] = found
                            report["network_queries"].append({
                                "scene": sc.get("id"),
                                "query": q_clean,
                                "url": found,
                                "download_skipped": True,
                            })
                    else:
                        report["missing"].append(f"media_query:{q_clean}")
                        report["network_queries"].append({
                            "scene": sc.get("id"),
                            "query": q_clean,
                            "not_found": True,
                        })
                except Exception as exc:
                    report["missing"].append(f"media_query:{q_clean}")
                    report["network_queries"].append({
                        "scene": sc.get("id"),
                        "query": q_clean,
                        "error": str(exc),
                    })
            else:
                report["network_queries"].append({"query": q_clean, "skipped_offline": True})

        # 3. Direct image / video / backdrop / broll_cuts
        for key in ("image", "video", "avatar_image", "media_image"):
            if isinstance(sc.get(key), str) and sc[key].strip():
                sc[key] = _resolve_ref(sc[key].strip())

        pip = sc.get("person_pip")
        if isinstance(pip, dict):
            for key in ("image", "video"):
                if isinstance(pip.get(key), str) and pip[key].strip():
                    pip[key] = _resolve_ref(pip[key].strip())

        bd = sc.get("backdrop")
        if isinstance(bd, dict):
            for key in ("image", "video"):
                if isinstance(bd.get(key), str) and bd[key].strip():
                    bd[key] = _resolve_ref(bd[key].strip())

        cuts = sc.get("broll_cuts")
        if isinstance(cuts, list):
            for c in cuts:
                if isinstance(c, dict):
                    for key in ("image", "video"):
                        if isinstance(c.get(key), str) and c[key].strip():
                            c[key] = _resolve_ref(c[key].strip())

    return out, report
