# AgentCut v5.0.0

**100% Browser-Rendered Deterministic Arabic & English Documentary / Reel Video Engine.**

AgentCut renders every visual element — typography, Arabic RTL kinetic captions, 33 scene templates, 104 vector icons, 42 built-in GeoJSON country maps, charts, and smooth Cross-Over transitions — inside headless Chromium via a deterministic `window.setTime(t)` clock (zero CSS `@keyframes` or `transition:` drift). FFmpeg is used strictly for fast video encoding (`-c:v libx264`, `-14 LUFS` EBU R128 loudness normalization, and sidechain audio ducking).

---

## Key Capabilities in v5.0.0

* **One-Command Autopilot (`autopilot`)**: Chains script polishing, Smart Director scene routing, multi-provider TTS or pre-recorded audio import, word alignment, overlap-free `.srt` export, optional `.otio` timeline export, soundscape mixing, pre-render `--auto-heal`, and fast cached MP4 rendering.
* **Multi-Provider TTS & Loud Diagnostics**: Supports `--tts-provider` (`auto`, `edge`, `espeak`, `audio-dir`) and `--audio-dir` to import pre-recorded `.wav`/`.mp3` narration tracks per scene. Unavailable providers or missing files fail loudly with explicit warnings and error codes, and `--strict-tts` forbids silent fallback to procedural audio.
* **One-Command Multi-Platform Publish Kit (`--publish-kit`)**: Generates an organized `<name>_publish_kit/` directory containing:
  * `vertical_9x16.mp4` (720×1280) and `landscape_16x9.mp4` (1280×720) with unified duration
  * `thumbnail.png` (high-contrast editorial poster) and `contact_sheet.png` (3×2 preview grid)
  * `subtitles.srt` (j_cut-safe, zero-overlap 10ms gap) and `timeline.otio` (standards-compliant `Timeline.1` JSON for DaVinci Resolve / Premiere)
  * `metadata.json` (title, description, chapter timestamps, and clean clause-scoped Arabic noun-phrase tags)
  * `project.bundle.zip` (self-contained portable archive with `spec.json`, `preview.html`, `manifest.json`, all scene audio assets in `assets/` with zero `missing_assets`, and all 6+ outputs in `exports/`)
* **Rich Smart Director (`director_browser.py`)**: Automatically routes scripts across `intro`, `question`, `statistic` (flexible `من X% ... إلى Y%` homogeneous bars), `map_spotlight` (42 built-in GeoJSON countries), `timeline` (real event-text extraction per year without requiring commas), `before_after`, `chart_donut`, `comparison`, `process`, and `conclusion`.
* **Interactive Timeline Web Studio (`studio_web.py`)**: Zero-dependency RTL Arabic web studio (`http://127.0.0.1:8765`) featuring a proportional visual scene timeline with HTML5 Drag-and-Drop reordering, live Scene Inspector (`title`, `text`, `type`, `icon`, `transition`, `j_cut`), real-time `window.setTime(t)` scrubber & playback toggle, Visual QA / Auto-Heal buttons, SRT/OTIO export (with inline `srt_preview`), full `.bundle.zip` export & import round-trip (`/api/export/bundle` and `/api/import/bundle`), background async MP4 rendering, and strict Path Traversal + 2 MiB request body guards.
* **Overflow-Aware DOM Visual QA & Auto-Heal (`visual_qc.py`)**: Runs live Chromium `getBoundingClientRect()` inspection (`visual-qa`) checking horizontal/vertical overflow, real `overflow: hidden/clip` text clipping, card/title/caption/watermark overlaps, and card density, with automatic layout repair (`auto_heal_spec`).
* **Fast Constrained-Hardware Rendering**: CDP `Page.captureScreenshot` (`--capture-format jpeg --preset fast`), live per-scene incremental caching (`--use-scene-cache` with FFmpeg `-c:v copy` concat), multi-worker Playwright pool (`--workers`), and guaranteed `try/finally` cleanup leaving zero temporary files in `/tmp` or `/dev/shm`.
* **Extensibility & Batch Production**: Declarative JSON plugin loader (`plugins.py`), portable SHA-256 project bundler (`bundle.py`), and sequential multi-video batch runner (`batch.py` with `batch_report.json`).

---

## Quick Start (CLI)

```bash
# 1. Check runtime environment (Python, FFmpeg, Chromium, bundled Cairo fonts, /dev/shm)
python -m agentcut doctor

# 2. One-command Autopilot with pre-recorded WAVs, soundscape (-14 LUFS), auto-heal & full Publish Kit
python -m agentcut autopilot script.txt output.mp4 \
  --tts-provider audio-dir --audio-dir ./voiceovers \
  --with-soundscape --auto-heal --publish-kit \
  --capture-format jpeg --preset fast

# 3. Strict TTS mode (aborts cleanly if edge-tts is unavailable — never falls back silently)
python -m agentcut autopilot script.txt output.mp4 --strict-tts

# 4. Run live Chromium DOM Visual QA (with optional automatic repair)
python -m agentcut visual-qa output.spec.json --auto-heal --out-spec output.healed.spec.json

# 5. Launch the Interactive Timeline Web Studio on http://127.0.0.1:8765
python -m agentcut studio --port 8765

# 6. Export/Inspect portable project bundles, run batch jobs, or list plugins
python -m agentcut bundle output.spec.json project.bundle.zip --base-dir ./output_work
python -m agentcut batch jobs.jsonl ./batch_out --bundles
python -m agentcut plugins
```

---

## Official MCP Server (34 Tools)

Start the JSON-RPC 2.0 stdio MCP server via `python -m agentcut mcp` (or `agentcut-mcp`). All **34 official MCP tools**:

1. `script_to_spec` — Convert raw Arabic/English scripts into multi-template `spec.json`
2. `preflight_audit` — Pre-render schema, variety, narration pace, and determinism audit
3. `doctor_environment` — Inspect Python, FFmpeg, Chromium, fonts, and `/dev/shm`
4. `patch_scene` — Surgically update a single scene with SHA-256 cache diff
5. `generate_hook_ab` — Generate A/B hook variants for Scene 1 sharing Scene 2..N cache
6. `visual_qc` — Audit HTML motion continuity, frames, or build contact sheets
7. `list_brand_kits` — List reusable channel Brand Kits
8. `render_thumbnail` — Render editorial Thumbnail HTML or PNG
9. `export_multi_format` — Export 16:9, 9:16, 1:1 MP4s + Thumbnail
10. `render_video` — Render video with speed/cache flags (`workers`, `capture_format`, `preset`, `use_scene_cache`)
11. `render_video_frame` — Capture deterministic preview frame at time `t`
12. `validate_spec` — Validate `spec.json` before rendering
13. `measure_narration_pace` — Measure real words-per-second from probed audio
14. `analyze_audio_beats` — Extract RMS energy peaks and natural pauses
15. `audit_audio_mix` — Audit EBU R128 loudness (`-14 LUFS`) and True Peak (`-1.0 dBTP`)
16. `list_design_system` — List palettes, formats, 33 scene types, 104 icons, SFX, and music beds
17. `synthesize_sfx` — Synthesize procedural cinema SFX WAV via FFmpeg lavfi
18. `generate_music_bed` — Generate procedural ambient music bed
19. `generate_room_tone` — Generate warm studio room tone
20. `autopilot_produce` — Full one-command pipeline (`tts_provider`, `audio_dir`, `strict_tts`, `with_soundscape`, `auto_heal`, `publish_kit`)
21. `export_otio` — Export standards-compliant OpenTimelineIO (`.otio`) JSON
22. `export_srt` — Export overlap-free, `j_cut`-safe `.srt` subtitles
23. `publish_youtube` — Prepare/publish video metadata to YouTube
24. `polish_script` — Clean spoken Arabic/English text and split scenes
25. `synthesize_speech` — Multi-provider speech synthesis with loud fallback & `strict` mode
26. `list_tts_voices` — List available neural TTS voices
27. `align_audio` — Word-level timestamp alignment via Deepgram or fallback
28. `inspect_dom_layout` — Live Chromium `getBoundingClientRect()` layout/overlap audit
29. `auto_heal_spec` — Automatic repair for layout clipping, overflow, and density defects
30. `resolve_media` — Embed local/remote media and rasterized PDF pages
31. `list_geo_countries` — List all 42 built-in GeoJSON countries and map regions
32. `manage_plugins` — List, load, or register declarative JSON plugins
33. `export_project_bundle` — Export or inspect portable `.bundle.zip` archives
34. `batch_produce` — Sequential multi-video autopilot batch runner

---

## Running Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```
