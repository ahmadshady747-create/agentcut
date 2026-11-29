"""Interactive Timeline Web Studio for AgentCut v4.8.0.

Built strictly with Python's standard library (`http.server`, `json`, `os`).
Provides a responsive RTL Arabic single-page studio with:
- Proportional visual Scene Timeline with HTML5 Drag-and-Drop reordering
- Live Scene Inspector (edit title, text, type, icon, transition, j_cut)
- Real-time `window.setTime(t)` iframe scrubber & playback preview
- Integrated Visual QA (`getBoundingClientRect`), Auto-Heal, SRT/OTIO export,
  and non-blocking background MP4 rendering
- Hardened API security (2 MiB request cap, strict workspace-root Path Traversal guard,
  `ThreadingHTTPServer`)
"""
from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import __version__
from .autopilot import export_spec_srt
from .bundle import export_project_bundle, import_project_bundle
from .brand_kits import list_brand_kits
from .director_browser import script_to_spec
from .flat_reels import (
    FORMATS,
    PALETTES,
    SCENE_TYPES,
    TRANSITIONS,
    build_video_html,
    even_word_timings,
    render_video,
    resolve_dimensions,
)
from .icons import list_icons, list_illustrations
from .multi_export import render_thumbnail_html
from .otio import export_otio_timeline
from .preflight import doctor_environment, preflight_audit
from .scene_patch import patch_scene
from .visual_qc import auto_heal_spec, inspect_dom_layout

MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024  # 2 MiB hard request body limit
_RENDER_JOBS: dict[str, dict[str, Any]] = {}
_RENDER_LOCK = threading.Lock()


def _safe_resolve_path(user_path: str, workspace_root: str | None = None) -> tuple[bool, str]:
    """Resolve a user-supplied path strictly inside workspace_root (blocks Path Traversal)."""
    root_real = os.path.realpath(workspace_root or os.environ.get("AGENTCUT_STUDIO_ROOT") or os.getcwd())
    raw = str(user_path or ".").strip() or "."
    cand = os.path.realpath(raw if os.path.isabs(raw) else os.path.join(root_real, raw))
    try:
        common = os.path.commonpath([root_real, cand])
    except ValueError:
        return False, "path outside workspace root"
    if common != root_real:
        return False, "path outside workspace root"
    return True, cand


def _compute_preview_timings(spec: dict[str, Any]) -> tuple[list[dict[str, Any]], float]:
    """Compute synthetic j_cut-aware preview timings (1.85 wps Arabic pace)."""
    global_j = float(spec.get("j_cut", 0.0) or 0.0)
    timings: list[dict[str, Any]] = []
    cursor = 0.0
    for idx, sc in enumerate(spec.get("scenes") or []):
        words = str(sc.get("text") or "").split()
        dur = round(max(1.8, len(words) / 1.85), 3)
        j_sec = max(0.0, min(0.35, float(sc.get("j_cut", global_j) or 0.0))) if idx > 0 else 0.0
        audio_start = max(0.0, round(cursor - j_sec, 3))
        timings.append({
            "id": sc["id"],
            "start": round(cursor, 3),
            "audio_start": audio_start,
            "j_cut": round(j_sec, 3),
            "duration": dur,
            "words": even_word_timings(words, audio_start, audio_start + dur),
        })
        cursor += dur
    return timings, round(cursor, 3)


def _build_preview_bundle(spec: dict[str, Any]) -> dict[str, Any]:
    """Build synchronized spec + timings + live setTime(t) HTML bundle."""
    timings, total = _compute_preview_timings(spec)
    html = build_video_html(spec, timings, embed_font=False)
    rw, rh, _ = resolve_dimensions(spec)
    return {
        "spec": spec,
        "timings": timings,
        "width": rw,
        "height": rh,
        "total_duration": total,
        "html": html,
    }


def build_studio_ui_html() -> str:
    """Return the responsive RTL Arabic Interactive Timeline Studio single-page app."""
    type_opts = "".join(f'<option value="{t}">{t}</option>' for t in SCENE_TYPES)
    trans_opts = "".join(f'<option value="{t}">{t}</option>' for t in TRANSITIONS)
    icon_opts = "".join(f'<option value="{ic}"></option>' for ic in list_icons())
    return f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>استوديو أجينت كات v{__version__}</title>
<style>
:root{{--bg:#F7F0DC;--card:#FFFDF5;--ink:#221E17;--accent:#E4572E;--blue:#2E86AB;--marker:#FFD23F;--line:#E3D9BE;--green:#2B9348}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--bg);color:var(--ink);font-family:'Cairo',system-ui,sans-serif;padding:16px;line-height:1.5}}
.wrap{{max-width:1120px;margin:0 auto;display:flex;flex-direction:column;gap:16px}}
.hdr{{display:flex;justify-content:space-between;align-items:center;background:var(--card);border:3px solid var(--ink);border-radius:22px;padding:14px 20px;box-shadow:6px 6px 0 var(--ink)}}
.badge{{background:var(--accent);color:var(--bg);border:2.5px solid var(--ink);border-radius:999px;padding:4px 16px;font-weight:900;font-size:14px}}
.card{{background:var(--card);border:3px solid var(--ink);border-radius:24px;padding:18px;box-shadow:6px 6px 0 var(--ink);display:flex;flex-direction:column;gap:12px}}
label{{font-weight:800;font-size:14px;display:block;margin-bottom:4px}}
input,select,textarea{{width:100%;padding:10px 12px;border:2.5px solid var(--ink);border-radius:12px;background:#fff;font-family:inherit;font-size:14px;font-weight:700}}
textarea{{min-height:96px;resize:vertical}}
.row{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
.row3{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}}
.workspace{{display:grid;grid-template-columns:1.05fr 0.95fr;gap:16px;align-items:start}}
@media(max-width:860px){{.workspace{{grid-template-columns:1fr}}.row3{{grid-template-columns:1fr}}}}
.btns{{display:flex;flex-wrap:wrap;gap:8px}}
button{{flex:1;min-width:125px;padding:10px 14px;border:3px solid var(--ink);border-radius:14px;font-family:inherit;font-size:14px;font-weight:900;cursor:pointer;box-shadow:3px 3px 0 var(--ink)}}
.btn-primary{{background:var(--accent);color:#fff}}
.btn-sec{{background:var(--marker);color:var(--ink)}}
.btn-blue{{background:var(--blue);color:#fff}}
.btn-green{{background:var(--green);color:#fff}}
.timeline-track{{display:flex;gap:8px;overflow-x:auto;padding:10px;background:var(--bg);border:2.5px solid var(--ink);border-radius:16px;min-height:86px;align-items:stretch}}
.tl-clip{{display:flex;flex-direction:column;justify-content:space-between;min-width:110px;padding:8px 10px;border:2.5px solid var(--ink);border-radius:12px;background:#fff;cursor:grab;user-select:none;box-shadow:3px 3px 0 var(--ink);transition:none}}
.tl-clip.selected{{background:var(--marker)}}
.tl-clip.drag-over{{outline:3px dashed var(--accent)}}
.tl-clip-head{{display:flex;justify-content:space-between;align-items:center;font-size:12px;font-weight:900}}
.tl-clip-title{{font-size:12px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:4px}}
.preview-box{{width:100%;min-height:520px;border:3px solid var(--ink);border-radius:20px;overflow:hidden;background:#14120F;display:flex;align-items:center;justify-content:center;padding:12px}}
.stage-shell{{position:relative;direction:ltr;overflow:hidden;border-radius:16px;background:#F7F0DC}}
iframe{{position:absolute;top:0;left:0;border:0;transform-origin:top left}}
.status-bar{{padding:8px 12px;border-radius:12px;background:var(--bg);border:2px solid var(--ink);font-size:13px;font-weight:800}}
pre{{background:#18181B;color:#F4F4F5;padding:14px;border-radius:16px;overflow:auto;max-height:240px;direction:ltr;text-align:left;font-size:12.5px}}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <h2>استوديو أجينت كات — محرر الجدول الزمني</h2>
    <span class="badge">v{__version__} — Timeline Studio</span>
  </div>

  <div class="card">
    <div class="row3">
      <div>
        <label>عنوان الفيديو</label>
        <input id="title" value="ليه بنحس بالبرد في الشتاء؟"/>
      </div>
      <div>
        <label>حزمة الهوية (Brand Kit)</label>
        <select id="brand_kit">
          <option value="tab_ezzay">طب ازاي؟ (Cream Paper)</option>
          <option value="reel_studio_dark">Reel Studio Dark</option>
          <option value="arabic_documentary">وثائقي عربي تحريري</option>
          <option value="midnight_tech">Midnight Tech & AI</option>
        </select>
      </div>
      <div>
        <label>الأبعاد (Format)</label>
        <select id="format">
          <option value="vertical">ريل عمودي (9:16)</option>
          <option value="landscape">شرح أفقي (16:9)</option>
          <option value="square">مربع (1:1)</option>
        </select>
      </div>
    </div>
    <label>السكريبت العربي</label>
    <textarea id="script">جسمك درجة حرارته 37 طول السنة حتى في عز البرد.
طب ازاي؟
الجلد فيه مستقبلات حرارة بترسل إنذار فوري للمخ قبل ما حرارة الأعضاء تنزل.
الارتجاف يضاعف إنتاج الحرارة 5 مرات في دقائق.
إحساسك بالبرد مش ضعف، ده نظام إنذار مبكر بيحمي قلبك ومخك.</textarea>
    <div class="btns">
      <button class="btn-primary" onclick="generatePreview()">توليد ومعاينة حية</button>
      <button class="btn-blue" onclick="runVisualQA()">فحص بصري (Visual QA)</button>
      <button class="btn-green" onclick="runAutoHeal()">إصلاح تلقائي (Auto-Heal)</button>
      <button class="btn-sec" onclick="exportSRT()">تصدير SRT</button>
      <button class="btn-sec" onclick="exportOTIO()">تصدير OTIO</button>
      <button class="btn-blue" onclick="exportBundle()">تصدير حزمة ZIP</button>
      <button class="btn-sec" onclick="importBundle()">استيراد حزمة ZIP</button>
      <button class="btn-primary" onclick="startAsyncRender()">ريندر MP4 بالخلفية</button>
    </div>
    <div id="status_bar" class="status-bar">جاهز — اضغط «توليد ومعاينة حية» لفتح الجدول الزمني التفاعلي.</div>
  </div>

  <div class="card">
    <label>الجدول الزمني للمشاهد (اسحب وأفلت لإعادة الترتيب، واضغط على أي مشهد لتحريره)</label>
    <div id="timeline_track" class="timeline-track"></div>
    <div style="display:flex;align-items:center;gap:12px">
      <button class="btn-sec" style="flex:0 0 110px" id="play_btn" onclick="togglePlay()">تشغيل ▶</button>
      <div style="flex:1">
        <label>الزمن: <span id="t_lbl">0.8</span> / <span id="dur_lbl">0.0</span> ثانية</label>
        <input type="range" id="scrubber" min="0" max="15" step="0.05" value="0.8" oninput="scrubTime(this.value)"/>
      </div>
    </div>
  </div>

  <div class="workspace">
    <div class="card" id="scene_inspector">
      <label>محرر المشهد المحدد: <span id="sel_scene_lbl">—</span></label>
      <div class="row">
        <div>
          <label>العنوان</label>
          <input id="ed_title" placeholder="عنوان المشهد"/>
        </div>
        <div>
          <label>القالب (Type)</label>
          <select id="ed_type">{type_opts}</select>
        </div>
      </div>
      <div class="row3">
        <div>
          <label>الأيقونة (Icon)</label>
          <input id="ed_icon" list="icons_datalist" placeholder="bulb"/>
          <datalist id="icons_datalist">{icon_opts}</datalist>
        </div>
        <div>
          <label>الانتقال (Transition)</label>
          <select id="ed_transition">{trans_opts}</select>
        </div>
        <div>
          <label>تداخل الصوت j_cut (ثانية)</label>
          <input id="ed_jcut" type="number" min="0" max="0.35" step="0.02" value="0.12"/>
        </div>
      </div>
      <div>
        <label>نص المشهد</label>
        <textarea id="ed_text" placeholder="النص المنطوق للمشهد..."></textarea>
      </div>
      <div class="btns">
        <button class="btn-primary" onclick="saveSceneEdits()">حفظ تعديلات المشهد وتحديث المعاينة</button>
        <button class="btn-blue" onclick="runPreflight()">فحص ما قبل الرندر</button>
        <button class="btn-sec" onclick="previewThumb()">معاينة الصورة المصغّرة</button>
      </div>
    </div>

    <div class="card">
      <label>المعاينة الحية عبر window.setTime(t)</label>
      <div class="preview-box"><div class="stage-shell" id="stage_shell"><iframe id="stage_frame"></iframe></div></div>
    </div>
  </div>

  <div class="card">
    <label>مخرجات JSON والتقارير</label>
    <pre id="json_out">اضغط "توليد ومعاينة حية" لعرض المواصفات...</pre>
  </div>
</div>

<script>
let LAST_SPEC = null;
let LAST_BASE_DIR = '.';
let LAST_TIMINGS = [];
let SELECTED_SCENE_ID = null;
let DRAG_SCENE_ID = null;
let PLAYING = false;
let PLAY_RAF = null;
let PLAY_LAST_TS = 0;

function setStatus(msg){{ document.getElementById('status_bar').textContent = msg; }}

function applyPreviewBundle(data){{
  LAST_SPEC = data.spec;
  if (data.base_dir) LAST_BASE_DIR = data.base_dir;
  LAST_TIMINGS = data.timings || [];
  const dur = data.total_duration || 12;
  document.getElementById('scrubber').max = dur;
  document.getElementById('dur_lbl').textContent = dur.toFixed(2);
  document.getElementById('json_out').textContent = JSON.stringify(data.spec, null, 2);

  const shell = document.getElementById('stage_shell');
  const frame = document.getElementById('stage_frame');
  const w = data.width || 720, h = data.height || 1280;
  const sc = Math.min(340 / w, 500 / h);
  shell.style.width = Math.round(w * sc) + 'px';
  shell.style.height = Math.round(h * sc) + 'px';
  frame.style.width = w + 'px';
  frame.style.height = h + 'px';
  frame.style.transform = 'scale(' + sc.toFixed(4) + ')';
  frame.srcdoc = data.html;
  frame.onload = () => scrubTime(document.getElementById('scrubber').value);

  renderTimeline();
  if (!SELECTED_SCENE_ID && LAST_SPEC && LAST_SPEC.scenes.length) {{
    selectScene(LAST_SPEC.scenes[0].id);
  }} else if (SELECTED_SCENE_ID) {{
    selectScene(SELECTED_SCENE_ID, false);
  }}
}}

function renderTimeline(){{
  const track = document.getElementById('timeline_track');
  track.innerHTML = '';
  if (!LAST_SPEC || !LAST_SPEC.scenes) return;
  const tById = Object.fromEntries((LAST_TIMINGS || []).map(t => [t.id, t]));
  LAST_SPEC.scenes.forEach((sc, idx) => {{
    const tm = tById[sc.id] || {{duration: 3.0, start: idx * 3.0}};
    const clip = document.createElement('div');
    clip.className = 'tl-clip' + (sc.id === SELECTED_SCENE_ID ? ' selected' : '');
    clip.style.flexGrow = Math.max(1, tm.duration).toFixed(2);
    clip.draggable = true;
    clip.dataset.sceneId = sc.id;
    clip.innerHTML = `<div class="tl-clip-head"><span>${{sc.id}} · ${{sc.type}}</span><span>${{tm.duration.toFixed(1)}}s</span></div><div class="tl-clip-title">${{(sc.title || sc.text || '').slice(0, 36)}}</div>`;
    clip.onclick = () => selectScene(sc.id, true);
    clip.ondragstart = (e) => {{ DRAG_SCENE_ID = sc.id; e.dataTransfer.setData('text/plain', sc.id); }};
    clip.ondragover = (e) => {{ e.preventDefault(); clip.classList.add('drag-over'); }};
    clip.ondragleave = () => clip.classList.remove('drag-over');
    clip.ondrop = async (e) => {{
      e.preventDefault();
      clip.classList.remove('drag-over');
      const fromId = DRAG_SCENE_ID || e.dataTransfer.getData('text/plain');
      const toId = sc.id;
      if (!fromId || fromId === toId) return;
      const ids = LAST_SPEC.scenes.map(s => s.id);
      const fi = ids.indexOf(fromId), ti = ids.indexOf(toId);
      if (fi < 0 || ti < 0) return;
      ids.splice(ti, 0, ids.splice(fi, 1)[0]);
      await reorderScenes(ids);
    }};
    track.appendChild(clip);
  }});
}}

function selectScene(sceneId, jumpTime=true){{
  SELECTED_SCENE_ID = sceneId;
  const sc = (LAST_SPEC && LAST_SPEC.scenes || []).find(s => s.id === sceneId);
  if (!sc) return;
  document.getElementById('sel_scene_lbl').textContent = sc.id;
  document.getElementById('ed_title').value = sc.title || '';
  document.getElementById('ed_text').value = sc.text || '';
  document.getElementById('ed_type').value = sc.type || 'concept';
  document.getElementById('ed_icon').value = sc.icon || 'bulb';
  document.getElementById('ed_transition').value = sc.transition || LAST_SPEC.transition || 'fade';
  document.getElementById('ed_jcut').value = (sc.j_cut !== undefined ? sc.j_cut : (LAST_SPEC.j_cut || 0.12));
  renderTimeline();
  if (jumpTime) {{
    const tm = (LAST_TIMINGS || []).find(t => t.id === sceneId);
    if (tm) {{
      const mid = Math.min(parseFloat(document.getElementById('scrubber').max), tm.start + tm.duration * 0.45);
      document.getElementById('scrubber').value = mid.toFixed(2);
      scrubTime(mid);
    }}
  }}
}}

async function generatePreview(){{
  setStatus('جاري توليد المشاهد والجدول الزمني...');
  const payload = {{
    title: document.getElementById('title').value,
    brand_kit: document.getElementById('brand_kit').value,
    format: document.getElementById('format').value,
    script: document.getElementById('script').value
  }};
  const r = await fetch('/api/script-to-spec', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(payload)}});
  const data = await r.json();
  SELECTED_SCENE_ID = null;
  applyPreviewBundle(data);
  setStatus(`تم توليد ${{data.spec.scenes.length}} مشاهد بمدة إجمالية ${{data.total_duration}} ثانية.`);
}}

async function reorderScenes(sceneIds){{
  const r = await fetch('/api/scenes/reorder', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{spec: LAST_SPEC, scene_ids: sceneIds}})
  }});
  const data = await r.json();
  if (data.ok) {{ applyPreviewBundle(data); setStatus('تم تحديث ترتيب المشاهد في الجدول الزمني.'); }}
}}

async function saveSceneEdits(){{
  if (!LAST_SPEC || !SELECTED_SCENE_ID) return;
  const updates = {{
    title: document.getElementById('ed_title').value,
    text: document.getElementById('ed_text').value,
    type: document.getElementById('ed_type').value,
    icon: document.getElementById('ed_icon').value,
    transition: document.getElementById('ed_transition').value,
    j_cut: parseFloat(document.getElementById('ed_jcut').value || '0')
  }};
  const r = await fetch('/api/scene/update', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{spec: LAST_SPEC, scene_id: SELECTED_SCENE_ID, updates}})
  }});
  const data = await r.json();
  if (data.ok) {{ applyPreviewBundle(data); setStatus(`تم حفظ تعديلات المشهد ${{SELECTED_SCENE_ID}} وتحديث المعاينة.`); }}
}}

async function runVisualQA(){{
  if (!LAST_SPEC) await generatePreview();
  setStatus('جاري تشغيل الفحص البصري (Visual QA)...');
  const r = await fetch('/api/qa', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC}})}});
  const data = await r.json();
  document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
  setStatus(data.ok ? `الفحص البصري سليم (${{data.mode}} — صفر عيوب).` : `رصد ${{data.defect_count}} عيب بصري (${{data.mode}}).`);
}}

async function runAutoHeal(){{
  if (!LAST_SPEC) await generatePreview();
  setStatus('جاري تشغيل الإصلاح التلقائي (Auto-Heal)...');
  const r = await fetch('/api/auto-heal', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC}})}});
  const data = await r.json();
  if (data.ok && data.spec) {{
    applyPreviewBundle(data);
    document.getElementById('json_out').textContent = JSON.stringify({{healed: data.healed, actions: data.actions, defects_before: data.defects_before, defects_after: data.defects_after}}, null, 2);
    setStatus(`Auto-Heal: العيوب من ${{data.defects_before}} إلى ${{data.defects_after}}.`);
  }}
}}

async function exportSRT(){{
  if (!LAST_SPEC) await generatePreview();
  const r = await fetch('/api/export/srt', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC, output_path: 'studio_subtitles.srt'}})}});
  const data = await r.json();
  document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
  setStatus(data.ok ? `تم تصدير SRT (${{data.cues}} سطر).` : `فشل تصدير SRT: ${{data.error || data.message}}`);
}}

async function importBundle(){{
  const p = prompt('أدخل مسار حزمة المشروع داخل مجلد العمل (مثال: studio_project.bundle.zip):', 'studio_project.bundle.zip');
  if (!p) return;
  const r = await fetch('/api/import/bundle', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{bundle_path: p}})}});
  const data = await r.json();
  if (data.ok && data.spec) {{
    SELECTED_SCENE_ID = null;
    applyPreviewBundle(data);
    setStatus(`تم استيراد الحزمة بنجاح (${{data.spec.scenes.length}} مشاهد).`);
  }} else {{
    document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
    setStatus(`فشل استيراد الحزمة: ${{data.error || data.message}}`);
  }}
}}

async function exportBundle(){{
  if (!LAST_SPEC) await generatePreview();
  const r = await fetch('/api/export/bundle', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC, output_path: 'studio_project.bundle.zip', base_dir: LAST_BASE_DIR}})}});
  const data = await r.json();
  document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
  setStatus(data.ok ? `تم تصدير حزمة المشروع (${{data.file_count}} ملفات).` : `فشل تصدير الحزمة: ${{data.error || data.message}}`);
}}

async function exportOTIO(){{
  if (!LAST_SPEC) await generatePreview();
  const r = await fetch('/api/export/otio', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC, output_path: 'studio_timeline.otio'}})}});
  const data = await r.json();
  document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
  setStatus(data.ok ? `تم تصدير OTIO بنجاح.` : `فشل تصدير OTIO: ${{data.error || data.message}}`);
}}

async function startAsyncRender(){{
  if (!LAST_SPEC) await generatePreview();
  setStatus('جاري بدء الريندر في الخلفية...');
  const r = await fetch('/api/render', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC, output_path: 'studio_output.mp4', async: true}})}});
  const data = await r.json();
  document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
  if (data.job_id) {{
    setStatus(`بدأ الريندر بالخلفية (مهمة ${{data.job_id}})...`);
    const timer = setInterval(async () => {{
      const st = await (await fetch('/api/render-status/' + data.job_id)).json();
      if (st.status !== 'running') {{
        clearInterval(timer);
        document.getElementById('json_out').textContent = JSON.stringify(st, null, 2);
        setStatus(`حالة الريندر (${{data.job_id}}): ${{st.status}}`);
      }}
    }}, 1500);
  }}
}}

async function previewThumb(){{
  if (!LAST_SPEC) await generatePreview();
  const r = await fetch('/api/thumbnail-html', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC}})}});
  const data = await r.json();
  document.getElementById('stage_frame').srcdoc = data.html;
}}

async function runPreflight(){{
  if (!LAST_SPEC) await generatePreview();
  const r = await fetch('/api/preflight', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{spec: LAST_SPEC}})}});
  const data = await r.json();
  document.getElementById('json_out').textContent = JSON.stringify(data, null, 2);
}}

function scrubTime(v){{
  const tv = parseFloat(v);
  document.getElementById('t_lbl').textContent = tv.toFixed(2);
  const win = document.getElementById('stage_frame').contentWindow;
  if (win && typeof win.setTime === 'function') win.setTime(tv);
}}

function togglePlay(){{
  PLAYING = !PLAYING;
  document.getElementById('play_btn').textContent = PLAYING ? 'إيقاف ⏸' : 'تشغيل ▶';
  if (PLAYING) {{
    PLAY_LAST_TS = performance.now();
    const step = (now) => {{
      if (!PLAYING) return;
      const dt = (now - PLAY_LAST_TS) / 1000.0;
      PLAY_LAST_TS = now;
      const scr = document.getElementById('scrubber');
      let nxt = parseFloat(scr.value) + dt;
      if (nxt > parseFloat(scr.max)) nxt = 0;
      scr.value = nxt.toFixed(2);
      scrubTime(nxt);
      PLAY_RAF = requestAnimationFrame(step);
    }};
    PLAY_RAF = requestAnimationFrame(step);
  }} else if (PLAY_RAF) {{
    cancelAnimationFrame(PLAY_RAF);
  }}
}}
</script>
</body>
</html>"""


def handle_studio_api(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """Pure function API router for Studio HTTP endpoints (testable without opening sockets)."""
    data = body or {}
    if method == "GET" and path == "/api/status":
        return 200, {
            "ok": True,
            "version": __version__,
            "brand_kits": list_brand_kits(),
            "palettes": sorted(PALETTES),
            "formats": {k: list(v) for k, v in FORMATS.items()},
            "scene_types": list(SCENE_TYPES),
            "transitions": list(TRANSITIONS),
            "icon_count": len(list_icons()),
            "illustrations": list_illustrations(),
            "doctor": doctor_environment(probe_browser=False),
        }

    if method == "POST" and path == "/api/script-to-spec":
        script = str(data.get("script") or "")
        title = str(data.get("title") or "")
        brand_kit = str(data.get("brand_kit") or "tab_ezzay")
        fmt = str(data.get("format") or "vertical")
        spec = script_to_spec(script, title=title, brand_kit=brand_kit, format_name=fmt)
        return 200, {"ok": True, **_build_preview_bundle(spec)}

    if method == "POST" and path == "/api/scenes/reorder":
        spec = copy.deepcopy(data.get("spec") or {})
        scene_ids = data.get("scene_ids")
        scenes = spec.get("scenes") or []
        if not isinstance(scene_ids, list) or len(scene_ids) != len(scenes):
            return 400, {"ok": False, "code": "INVALID_SCENE_ORDER", "error": "scene_ids must match all scene IDs in spec"}
        by_id = {sc["id"]: sc for sc in scenes if isinstance(sc, dict) and "id" in sc}
        if set(scene_ids) != set(by_id.keys()):
            return 400, {"ok": False, "code": "INVALID_SCENE_ORDER", "error": "scene_ids contains unknown or duplicate IDs"}
        spec["scenes"] = [by_id[sid] for sid in scene_ids]
        return 200, {"ok": True, **_build_preview_bundle(spec)}

    if method == "POST" and path == "/api/scene/update":
        spec = data.get("spec") or {}
        scene_id = str(data.get("scene_id") or "").strip()
        updates = data.get("updates") or {}
        if not scene_id or not isinstance(updates, dict):
            return 400, {"ok": False, "code": "INVALID_UPDATE", "error": "scene_id and updates object are required"}
        ok_p, p_info = patch_scene(spec, scene_id, updates)
        patched_spec = p_info.get("patched_spec") if isinstance(p_info, dict) else None
        if not ok_p or not patched_spec:
            return 404, {"ok": False, "code": "SCENE_NOT_FOUND", "error": str((p_info or {}).get("message") or (p_info or {}).get("error") or "scene not found")}
        return 200, {
            "ok": True,
            "cache_diff": {
                "unchanged_scenes": p_info.get("unchanged_scenes", []),
                "invalidated_scenes": p_info.get("invalidated_scenes", []),
                "saved_render_percent": p_info.get("saved_render_percent", 0.0),
            },
            **_build_preview_bundle(patched_spec),
        }

    if method == "POST" and path == "/api/qa":
        spec = data.get("spec") or {}
        ok_b, safe_base = _safe_resolve_path(str(data.get("base_dir") or "."))
        if not ok_b:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "base_dir escapes workspace root"}
        report = inspect_dom_layout(spec, base_dir=safe_base, force_static=bool(data.get("force_static", False)))
        return 200, report

    if method == "POST" and path == "/api/auto-heal":
        spec = data.get("spec") or {}
        ok_b, safe_base = _safe_resolve_path(str(data.get("base_dir") or "."))
        if not ok_b:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "base_dir escapes workspace root"}
        healed, heal_info = auto_heal_spec(spec, base_dir=safe_base, force_static=bool(data.get("force_static", False)))
        return 200, {"ok": True, **heal_info, **_build_preview_bundle(healed)}

    if method == "POST" and path == "/api/export/srt":
        spec = data.get("spec") or {}
        ok_o, safe_out = _safe_resolve_path(str(data.get("output_path") or "studio_subtitles.srt"))
        if not ok_o:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "output_path escapes workspace root"}
        timings, _tot = _compute_preview_timings(spec)
        ok_s, info_s = export_spec_srt(spec, timings, safe_out)
        return (200 if ok_s else 400), {"ok": ok_s, **info_s}

    if method == "POST" and path == "/api/export/bundle":
        spec = data.get("spec") or {}
        ok_o, safe_out = _safe_resolve_path(str(data.get("output_path") or "studio_project.bundle.zip"))
        if not ok_o:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "output_path escapes workspace root"}
        ok_b, safe_base = _safe_resolve_path(str(data.get("base_dir") or "."))
        if not ok_b:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "base_dir escapes workspace root"}
        ok_z, info_z = export_project_bundle(spec, safe_out, base_dir=safe_base)
        return (200 if ok_z else 400), {"ok": ok_z, **info_z}

    if method == "POST" and path == "/api/import/bundle":
        raw_path = str(data.get("bundle_path") or data.get("path") or "").strip()
        if not raw_path:
            return 400, {"ok": False, "code": "MISSING_BUNDLE_PATH", "error": "bundle_path is required"}
        ok_p, safe_zip = _safe_resolve_path(raw_path)
        if not ok_p:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "bundle_path escapes workspace root"}
        ok_imp, imp_info = import_project_bundle(safe_zip, max_bytes=MAX_REQUEST_BODY_BYTES * 10)
        if not ok_imp:
            return 400, {"ok": False, **imp_info}
        return 200, {
            "ok": True,
            "manifest": imp_info.get("manifest"),
            "file_count": imp_info.get("file_count"),
            **_build_preview_bundle(imp_info["spec"]),
        }

    if method == "POST" and path == "/api/export/otio":
        spec = data.get("spec") or {}
        ok_o, safe_out = _safe_resolve_path(str(data.get("output_path") or "studio_timeline.otio"))
        if not ok_o:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "output_path escapes workspace root"}
        ok_b, safe_base = _safe_resolve_path(str(data.get("base_dir") or "."))
        if not ok_b:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "base_dir escapes workspace root"}
        timings, _tot = _compute_preview_timings(spec)
        ok_t, info_t = export_otio_timeline(spec, timings, safe_out, base_dir=safe_base)
        return (200 if ok_t else 400), {"ok": ok_t, **info_t}

    if method == "POST" and path == "/api/thumbnail-html":
        spec = data.get("spec") or {}
        fmt = str(data.get("format") or "landscape")
        html = render_thumbnail_html(spec, format_name=fmt, embed_font=False)
        return 200, {"ok": True, "format": fmt, "html": html}

    if method == "GET" and path.startswith("/api/render-status/"):
        job_id = path.split("/api/render-status/", 1)[1].strip()
        with _RENDER_LOCK:
            job = _RENDER_JOBS.get(job_id)
        if not job:
            return 404, {"ok": False, "code": "JOB_NOT_FOUND", "error": f"Unknown job: {job_id}"}
        return 200, {"ok": True, **job}

    if method == "POST" and path == "/api/preflight":
        spec = data.get("spec") or {}
        ok_b, safe_base = _safe_resolve_path(str(data.get("base_dir") or "."))
        if not ok_b:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "base_dir escapes workspace root"}
        res = preflight_audit(spec, base_dir=safe_base, require_audio_files=False)
        return 200, res

    if method == "POST" and path == "/api/render":
        spec = data.get("spec") or {}
        ok_o, safe_out = _safe_resolve_path(str(data.get("output_path") or "studio_output.mp4"))
        if not ok_o:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "output_path escapes workspace root"}
        ok_b, safe_base = _safe_resolve_path(str(data.get("base_dir") or "."))
        if not ok_b:
            return 400, {"ok": False, "code": "PATH_TRAVERSAL_BLOCKED", "error": "base_dir escapes workspace root"}
        if data.get("async", False):
            job_id = uuid.uuid4().hex[:12]
            with _RENDER_LOCK:
                _RENDER_JOBS[job_id] = {"job_id": job_id, "status": "running", "output_path": safe_out}

            def _bg_render() -> None:
                try:
                    ok_r, info_r = render_video(spec, safe_out, base_dir=safe_base)
                    with _RENDER_LOCK:
                        _RENDER_JOBS[job_id] = {
                            "job_id": job_id,
                            "status": "completed" if ok_r else "failed",
                            "result": info_r,
                        }
                except Exception as exc:  # noqa: BLE001
                    with _RENDER_LOCK:
                        _RENDER_JOBS[job_id] = {
                            "job_id": job_id,
                            "status": "failed",
                            "result": {"code": "RENDER_EXCEPTION", "message": str(exc)},
                        }

            threading.Thread(target=_bg_render, daemon=True).start()
            return 202, {"ok": True, "status": "running", "job_id": job_id}
        ok, info = render_video(spec, safe_out, base_dir=safe_base)
        return (200 if ok else 400), {"ok": ok, **info}

    return 404, {"ok": False, "error": f"Unknown endpoint: {method} {path}"}


class _StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return  # Quiet studio server logs

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            raw = build_studio_ui_html().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        status, payload = handle_studio_api("GET", self.path)
        self._send_json(status, payload)

    def do_POST(self) -> None:  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            self._send_json(400, {"ok": False, "code": "BAD_CONTENT_LENGTH", "error": "Invalid Content-Length"})
            return
        if length < 0 or length > MAX_REQUEST_BODY_BYTES:
            self._send_json(413, {"ok": False, "code": "PAYLOAD_TOO_LARGE", "error": f"Body exceeds {MAX_REQUEST_BODY_BYTES} bytes"})
            return
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._send_json(400, {"ok": False, "code": "INVALID_JSON", "error": "Malformed JSON payload"})
            return
        if not isinstance(body, dict):
            self._send_json(400, {"ok": False, "code": "INVALID_JSON", "error": "JSON body must be an object"})
            return
        if self.path == "/api/render" and "async" not in body:
            body["async"] = True
        status, payload = handle_studio_api("POST", self.path, body)
        self._send_json(status, payload)


def run_studio_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the local AgentCut Studio HTTP server."""
    srv = ThreadingHTTPServer((host, int(port)), _StudioHandler)
    srv.daemon_threads = True
    print(json.dumps({
        "studio": "running",
        "url": f"http://{host}:{port}",
        "version": __version__,
    }, ensure_ascii=False))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
