"""Extensible Plugin Registry for AgentCut v4.7.0.

Allows users and agents to register custom Brand Kits, custom SVG Icons, and
custom Scene Templates at runtime or load declarative JSON plugin manifests
from a local directory without arbitrary code execution.
"""
from __future__ import annotations

import json
import os
from typing import Any

from .brand_kits import BRAND_KITS, register_brand_kit
from .icons import ICONS

_PLUGIN_REGISTRY: dict[str, dict[str, Any]] = {}
_CUSTOM_SCENE_TEMPLATES: dict[str, dict[str, Any]] = {}


def register_custom_brand_kit(
    name: str,
    config: dict[str, Any],
    description: str = "",
) -> dict[str, Any]:
    """Register a reusable Brand Kit plugin and expose it in `BRAND_KITS`."""
    key = str(name or "").strip().lower().replace(" ", "_")
    if not key:
        raise ValueError("plugin brand kit name is required")
    entry = register_brand_kit(key, dict(config))
    meta = {
        "name": key,
        "kind": "brand_kit",
        "description": description or f"Custom brand kit '{key}'",
        "config": entry,
    }
    _PLUGIN_REGISTRY[f"brand_kit:{key}"] = meta
    return meta


def register_custom_icon(
    name: str,
    svg_markup: str,
    description: str = "",
) -> dict[str, Any]:
    """Register a custom inline SVG icon plugin and expose it in `ICONS`."""
    key = str(name or "").strip().lower().replace(" ", "_")
    svg = str(svg_markup or "").strip()
    if not key or "<svg" not in svg.lower():
        raise ValueError("custom icon requires a non-empty name and valid <svg> markup")
    ICONS[key] = svg
    meta = {
        "name": key,
        "kind": "icon",
        "description": description or f"Custom SVG icon '{key}'",
    }
    _PLUGIN_REGISTRY[f"icon:{key}"] = meta
    return meta


def register_scene_template(
    name: str,
    defaults: dict[str, Any],
    base_type: str = "concept",
    description: str = "",
) -> dict[str, Any]:
    """Register a declarative custom scene template preset."""
    key = str(name or "").strip().lower().replace(" ", "_")
    if not key:
        raise ValueError("scene template name is required")
    tpl = {
        "name": key,
        "kind": "scene_template",
        "base_type": str(base_type or "concept"),
        "defaults": dict(defaults or {}),
        "description": description or f"Custom scene template '{key}'",
    }
    _CUSTOM_SCENE_TEMPLATES[key] = tpl
    _PLUGIN_REGISTRY[f"scene_template:{key}"] = tpl
    return tpl


def get_plugin(plugin_id: str) -> dict[str, Any] | None:
    """Look up a registered plugin by full ID (e.g. 'brand_kit:my_kit') or short name."""
    if plugin_id in _PLUGIN_REGISTRY:
        return dict(_PLUGIN_REGISTRY[plugin_id])
    for k, v in _PLUGIN_REGISTRY.items():
        if k.endswith(f":{plugin_id}"):
            return dict(v)
    return None


def unregister_plugin(plugin_id: str) -> bool:
    """Remove a custom plugin from the runtime registry."""
    target = plugin_id if plugin_id in _PLUGIN_REGISTRY else None
    if target is None:
        for k in list(_PLUGIN_REGISTRY.keys()):
            if k.endswith(f":{plugin_id}"):
                target = k
                break
    if not target:
        return False
    meta = _PLUGIN_REGISTRY.pop(target)
    kind = meta.get("kind")
    name = meta.get("name", "")
    if kind == "scene_template":
        _CUSTOM_SCENE_TEMPLATES.pop(name, None)
    return True


def list_plugins(kind: str | None = None) -> dict[str, Any]:
    """List all registered custom plugins plus built-in counts."""
    items = [
        dict(v)
        for v in _PLUGIN_REGISTRY.values()
        if not kind or v.get("kind") == kind
    ]
    return {
        "plugins": items,
        "count": len(items),
        "builtin_brand_kits": len(BRAND_KITS),
        "builtin_icons": len(ICONS),
        "custom_scene_templates": list(_CUSTOM_SCENE_TEMPLATES.keys()),
    }


def load_plugins_from_dir(plugins_dir: str) -> tuple[bool, dict[str, Any]]:
    """Safely load declarative `.json` plugin manifests from a directory.

    Supported manifest schema:
    {
      "kind": "brand_kit" | "icon" | "scene_template",
      "name": "...",
      "description": "...",
      "config": {...}          # for brand_kit
      "svg": "<svg>...</svg>"  # for icon
      "base_type": "concept",  # for scene_template
      "defaults": {...}        # for scene_template
    }
    """
    abs_dir = os.path.abspath(plugins_dir)
    if not os.path.isdir(abs_dir):
        return False, {"code": "MISSING_PLUGINS_DIR", "message": f"directory not found: {abs_dir}"}

    loaded: list[str] = []
    errors: list[dict[str, str]] = []

    for fname in sorted(os.listdir(abs_dir)):
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(abs_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                raise ValueError("manifest must be a JSON object")
            kind = str(data.get("kind") or "").strip().lower()
            name = str(data.get("name") or "").strip()
            desc = str(data.get("description") or "").strip()
            if kind == "brand_kit":
                register_custom_brand_kit(name, data.get("config") or {}, description=desc)
            elif kind == "icon":
                register_custom_icon(name, str(data.get("svg") or ""), description=desc)
            elif kind == "scene_template":
                register_scene_template(
                    name,
                    data.get("defaults") or {},
                    base_type=str(data.get("base_type") or "concept"),
                    description=desc,
                )
            else:
                raise ValueError(f"unsupported plugin kind: {kind!r}")
            loaded.append(f"{kind}:{name}")
        except Exception as exc:  # noqa: BLE001
            errors.append({"file": fname, "error": str(exc)})

    return len(errors) == 0, {
        "plugins_dir": abs_dir,
        "loaded": loaded,
        "loaded_count": len(loaded),
        "errors": errors,
    }
