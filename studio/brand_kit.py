"""Brand kit system: colors, typography, watermarks, logos per user.

Brand kits live in data/brand_kits.json and are per-user. A brand kit has
a name, color palette, typography settings, watermark config, and logo
reference. When a clip is rendered with a brand kit, the colors, fonts,
and watermark are applied automatically.
"""
import json
import secrets
import threading
import time
from pathlib import Path

from . import config, ctx

BRAND_KITS_FILE = config.DATA_DIR / "brand_kits.json"
_lock = threading.RLock()

try:
    _raw: dict = json.loads(BRAND_KITS_FILE.read_text(encoding="utf-8")) if BRAND_KITS_FILE.exists() else {}
except ValueError:
    _raw = {}
_brand_kits: dict = {kid: k for kid, k in (_raw.get("brand_kits") or {}).items()}


def _save():
    with _lock:
        tmp = BRAND_KITS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"brand_kits": _brand_kits}, indent=1), encoding="utf-8")
        tmp.replace(BRAND_KITS_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [k for k in _brand_kits.values() if k.get("user") == u]


def _normalize(kit: dict) -> dict:
    kit.setdefault("name", "My Brand Kit")
    kit.setdefault("description", "")
    kit.setdefault("colors", {
        "primary": "#FF6B35",
        "secondary": "#2A9D8F",
        "accent": "#E9C46A",
        "background": "#FFFFFF",
        "text": "#1D3557",
    })
    kit.setdefault("typography", {
        "font_family": "Inter",
        "heading_size": "32",
        "body_size": "18",
        "heading_weight": "700",
        "body_weight": "400",
    })
    kit.setdefault("watermark", {
        "enabled": False,
        "text": "",
        "position": "bottom-right",
        "opacity": 50,
        "size": 24,
    })
    kit.setdefault("logo", "")
    kit.setdefault("is_default", False)
    kit.setdefault("created_at", time.time())
    kit.setdefault("updated_at", time.time())
    kit.setdefault("creator_id", "")
    return kit


def list_brand_kits() -> list:
    """Return the current user's brand kits."""
    with _lock:
        return [_normalize(dict(k)) for k in _mine()]


def get_brand_kid(kid: str) -> dict | None:
    """Get a single brand kit by id (only if owned by the current user)."""
    with _lock:
        k = _brand_kits.get(kid)
        if not k or k.get("user") != ctx.uid():
            return None
        return _normalize(dict(k))


def get_default_brand_kit() -> dict | None:
    """Return the current user's default brand kit, or the first one if none is default."""
    with _lock:
        for k in _mine():
            if k.get("is_default"):
                return _normalize(dict(k))
        kits = _mine()
        return _normalize(dict(kits[0])) if kits else None


def create_brand_kit(data: dict) -> dict:
    """Create a new brand kit."""
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Give the brand kit a name.")
    with _lock:
        kid = secrets.token_hex(8)
        now = time.time()
        kit = {
            "id": kid,
            "user": ctx.uid(),
            "name": name,
            "description": str(data.get("description", ""))[:500],
            "colors": data.get("colors", {
                "primary": "#FF6B35",
                "secondary": "#2A9D8F",
                "accent": "#E9C46A",
                "background": "#FFFFFF",
                "text": "#1D3557",
            }),
            "typography": data.get("typography", {
                "font_family": "Inter",
                "heading_size": "32",
                "body_size": "18",
                "heading_weight": "700",
                "body_weight": "400",
            }),
            "watermark": data.get("watermark", {
                "enabled": False,
                "text": "",
                "position": "bottom-right",
                "opacity": 50,
                "size": 24,
            }),
            "logo": str(data.get("logo", "")),
            "is_default": bool(data.get("is_default", False)),
            "created_at": now,
            "updated_at": now,
            "creator_id": str(data.get("creator_id", "")),
        }
        # If this is set as default, unset any other default
        if kit["is_default"]:
            for k in _brand_kits.values():
                if k.get("user") == ctx.uid():
                    k["is_default"] = False
        _brand_kits[kid] = kit
        _save()
    return _normalize(dict(kit))


def update_brand_kit(kid: str, data: dict) -> dict | None:
    """Update an existing brand kit."""
    with _lock:
        k = _brand_kits.get(kid)
        if not k or k.get("user") != ctx.uid():
            return None
        if "name" in data and data["name"] is not None:
            k["name"] = str(data["name"]).strip() or k["name"]
        if "description" in data and data["description"] is not None:
            k["description"] = str(data["description"])[:500]
        if "colors" in data and isinstance(data["colors"], dict):
            k["colors"] = {**k.get("colors", {}), **data["colors"]}
        if "typography" in data and isinstance(data["typography"], dict):
            k["typography"] = {**k.get("typography", {}), **data["typography"]}
        if "watermark" in data and isinstance(data["watermark"], dict):
            k["watermark"] = {**k.get("watermark", {}), **data["watermark"]}
        if "logo" in data and data["logo"] is not None:
            k["logo"] = str(data["logo"])
        if "is_default" in data:
            if data["is_default"]:
                for kk in _brand_kits.values():
                    if kk.get("user") == ctx.uid():
                        kk["is_default"] = False
            k["is_default"] = bool(data["is_default"])
        if "creator_id" in data and data["creator_id"] is not None:
            k["creator_id"] = str(data["creator_id"])
        k["updated_at"] = time.time()
        _save()
        return _normalize(dict(k))


def delete_brand_kit(kid: str) -> bool:
    """Delete a brand kit."""
    with _lock:
        k = _brand_kits.get(kid)
        if not k or k.get("user") != ctx.uid():
            return False
        del _brand_kits[kid]
        _save()
        return True


def set_default_brand_kit(kid: str) -> dict | None:
    """Set a brand kit as the user's default."""
    with _lock:
        k = _brand_kits.get(kid)
        if not k or k.get("user") != ctx.uid():
            return None
        for kk in _brand_kits.values():
            if kk.get("user") == ctx.uid():
                kk["is_default"] = False
        k["is_default"] = True
        k["updated_at"] = time.time()
        _save()
        return _normalize(dict(k))


def apply_brand_kit(clip: dict, kit: dict | None = None) -> dict:
    """Apply a brand kit to a clip dict, returning the merged result."""
    if kit is None:
        kit = get_default_brand_kit()
    if not kit:
        return clip
    out = dict(clip)
    out["brand_kit_id"] = kit.get("id")
    out["brand_colors"] = kit.get("colors", {})
    out["brand_typography"] = kit.get("typography", {})
    out["brand_watermark"] = kit.get("watermark", {})
    out["brand_logo"] = kit.get("logo", "")
    return clip
