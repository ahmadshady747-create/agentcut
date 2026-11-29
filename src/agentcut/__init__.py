"""AgentCut v5.4.0: complete browser-rendered Arabic & English video engine (FFmpeg strictly for encoding & audio)."""

__version__ = "5.48.0"

from .beat_sync import (
    compute_rms_envelope,
    detect_energy_peaks,
    detect_natural_pauses,
    analyze_audio_beats,
    align_visual_anchors_to_beats,
    build_scene_beat_profile,
)
from .brand_kits import (
    BRAND_KITS,
    list_brand_kits,
    get_brand_kit,
    register_brand_kit,
    apply_brand_kit,
)
from .browser_render import (
    PLAYWRIGHT_AVAILABLE,
    chromium_available,
    frame_times,
    probe_audio_duration,
    mix_audio,
    measure_loudness,
    audit_audio_mix,
    build_loudnorm_filter,
    encode_frames,
    concat_scene_clips,
    capture_frame_cdp,
    split_frame_chunks,
    encode_png_stream_pipe,
    encode_frame_stream_pipe,
    get_fast_scratch_dir,
    capture_frames,
    capture_single_frame,
    render_browser_page,
)
from .captions import (
    CAPTION_STYLES,
    is_latin_token,
    balance_caption_chunks,
    render_caption_html,
)
from .charts import (
    build_line_chart_svg,
    build_donut_chart_svg,
    build_grouped_bars_svg,
)
from .director_browser import detect_language, script_to_spec
from .icons import (
    ICONS,
    ILLUSTRATIONS,
    icon_svg,
    illustration_svg,
    list_icons,
    list_illustrations,
    search_icons,
)
from .flat_reels import (
    PALETTES,
    FORMATS,
    SCENE_TYPES,
    LAYOUTS,
    TRANSITIONS,
    MOTION_PRESETS,
    PHYSICS_MODES,
    CAMERA_MOVES,
    resolve_dimensions,
    validate_reel_spec,
    compute_scene_timings,
    measure_narration_pace,
    build_flat_reels_html,
    build_video_html,
    build_audio_mix,
    render_flat_reels,
    render_video,
    render_flat_reels_frame,
    render_video_frame,
)
from .multi_export import (
    render_thumbnail_html,
    render_thumbnail_png,
    build_multi_format_html_bundle,
    export_multi_format,
)
from .preflight import preflight_audit, doctor_environment
from .scene_patch import (
    compute_scene_fingerprint,
    compute_spec_scene_manifest,
    diff_scene_fingerprints,
    patch_scene,
    generate_hook_ab_variants,
)
from .soundscape import (
    SFX_CATALOG,
    ROOM_TONE_PRESETS,
    MUSIC_BED_PRESETS,
    list_sfx_kinds,
    list_music_presets,
    synthesize_sfx,
    generate_room_tone,
    generate_ambient_music_bed,
    plan_scene_sfx,
    plan_jl_cut_schedule,
)
from .studio_web import (
    build_studio_ui_html,
    handle_studio_api,
    run_studio_server,
)
from .visual_qc import (
    compute_contrast_ratio,
    audit_html_motion_continuity,
    audit_rendered_frames,
    render_contact_sheet,
    DOM_INSPECT_JS,
    analyze_dom_measurements,
    inspect_dom_layout,
    auto_heal_spec,
)
from .script_polisher import clean_spoken_text, generate_srt_for_scene, polish_script_scenes
from .skills_registry import list_agentcut_skills, get_agentcut_skill, export_agentcut_skills

from .editorial_media import (
    EDITORIAL_LOOKS,
    list_editorial_looks,
    build_scene_backdrop_html,
    build_annotations_html,
    build_source_ribbon_html,
    MAP_REGIONS,
    list_map_regions,
    build_news_clipping_html,
    build_social_post_html,
    build_broll_overlay_html,
    build_map_svg,
    build_document_zoom_html,
    build_pdf_highlight_zoom_html,
    build_evidence_board_html,
    build_media_split_wipe_html,
    build_chat_evidence_html,
    build_person_spotlight_html,
    build_person_pip_html,
)

from .geo_maps import (
    BUILTIN_GEOJSON,
    WORLD_CITIES,
    list_geojson_countries,
    resolve_country_code,
    resolve_city_coords,
    load_external_geojson,
    project_mercator,
    project_lonlat,
    build_geojson_map_svg,
)
from .media_resolver import (
    file_to_data_uri,
    rasterize_pdf_page,
    search_wikimedia_image,
    resolve_spec_media,
)

from .autopilot import autopilot_produce, build_publish_metadata, export_spec_srt, normalize_srt_cues
from .otio import export_otio_timeline
from .youtube_publisher import extract_youtube_metadata_from_brief, publish_video_to_youtube

from .plugins import (
    register_custom_brand_kit,
    register_custom_icon,
    register_scene_template,
    get_plugin,
    unregister_plugin,
    list_plugins,
    load_plugins_from_dir,
)
from .bundle import export_project_bundle, import_project_bundle, inspect_project_bundle
from .batch import load_batch_jobs, batch_produce

from .tts import TTS_PROVIDERS, import_scene_audio
