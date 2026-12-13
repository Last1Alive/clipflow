"""Digital Twin cloning: photo + voice reference storage, multi-language (up to 16).

Digital twins live in data/digital_twins.json and are per-user. A digital twin
stores a photo reference URL/path and a voice reference URL/path, plus supported
languages for the AI presenter. Up to 16 languages can be configured.
"""
import json
import secrets
import threading
import time
from pathlib import Path

from . import config, ctx

DIGITAL_TWINS_FILE = config.DATA_DIR / "digital_twins.json"
_lock = threading.RLock()

MAX_LANGUAGES = 16
SUPPORTED_LANGUAGES = (
    "en", "es", "fr", "de", "it", "pt", "nl", "pl",
    "ru", "ja", "ko", "zh", "ar", "hi", "tr", "vi",
)

try:
    _raw: dict = json.loads(DIGITAL_TWINS_FILE.read_text(encoding="utf-8")) if DIGITAL_TWINS_FILE.exists() else {}
except ValueError:
    _raw = {}
_twins: dict = {tid: t for tid, t in (_raw.get("digital_twins") or {}).items()}


def _save():
    with _lock:
        tmp = DIGITAL_TWINS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"digital_twins": _twins}, indent=1), encoding="utf-8")
        tmp.replace(DIGITAL_TWINS_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [t for t in _twins.values() if t.get("user") == u]


def _normalize(twin: dict) -> dict:
    twin.setdefault("name", "My Digital Twin")
    twin.setdefault("description", "")
    twin.setdefault("photo_ref", "")
    twin.setdefault("voice_ref", "")
    twin.setdefault("languages", ["en"])
    twin.setdefault("is_default", False)
    twin.setdefault("created_at", time.time())
    twin.setdefault("updated_at", time.time())
    twin.setdefault("creator_id", "")
    return twin


def list_digital_twins() -> list:
    """Return the current user's digital twins."""
    with _lock:
        return [_normalize(dict(t)) for t in _mine()]


def get_digital_twin(tid: str) -> dict | None:
    """Get a single digital twin by id (only if owned by the current user)."""
    with _lock:
        t = _twins.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        return _normalize(dict(t))


def get_default_digital_twin() -> dict | None:
    """Return the current user's default digital twin, or the first one if none is default."""
    with _lock:
        for t in _mine():
            if t.get("is_default"):
                return _normalize(dict(t))
        twins = _mine()
        return _normalize(dict(twins[0])) if twins else None


def create_digital_twin(data: dict) -> dict:
    """Create a new digital twin."""
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Give the digital twin a name.")
    languages = list(data.get("languages") or ["en"])
    # Validate and cap languages
    languages = [l for l in languages if l in SUPPORTED_LANGUAGES][:MAX_LANGUAGES] or ["en"]
    with _lock:
        tid = secrets.token_hex(8)
        now = time.time()
        twin = {
            "id": tid,
            "user": ctx.uid(),
            "name": name,
            "description": str(data.get("description", ""))[:500],
            "photo_ref": str(data.get("photo_ref", "")),
            "voice_ref": str(data.get("voice_ref", "")),
            "languages": languages,
            "is_default": bool(data.get("is_default", False)),
            "created_at": now,
            "updated_at": now,
            "creator_id": str(data.get("creator_id", "")),
        }
        if twin["is_default"]:
            for t in _twins.values():
                if t.get("user") == ctx.uid():
                    t["is_default"] = False
        _twins[tid] = twin
        _save()
    return _normalize(dict(twin))


def update_digital_twin(tid: str, data: dict) -> dict | None:
    """Update an existing digital twin."""
    with _lock:
        t = _twins.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        if "name" in data and data["name"] is not None:
            t["name"] = str(data["name"]).strip() or t["name"]
        if "description" in data and data["description"] is not None:
            t["description"] = str(data["description"])[:500]
        if "photo_ref" in data and data["photo_ref"] is not None:
            t["photo_ref"] = str(data["photo_ref"])
        if "voice_ref" in data and data["voice_ref"] is not None:
            t["voice_ref"] = str(data["voice_ref"])
        if "languages" in data and isinstance(data["languages"], list):
            langs = [l for l in data["languages"] if l in SUPPORTED_LANGUAGES][:MAX_LANGUAGES] or ["en"]
            t["languages"] = langs
        if "is_default" in data:
            if data["is_default"]:
                for tt in _twins.values():
                    if tt.get("user") == ctx.uid():
                        tt["is_default"] = False
            t["is_default"] = bool(data["is_default"])
        if "creator_id" in data and data["creator_id"] is not None:
            t["creator_id"] = str(data["creator_id"])
        t["updated_at"] = time.time()
        _save()
        return _normalize(dict(t))


def delete_digital_twin(tid: str) -> bool:
    """Delete a digital twin."""
    with _lock:
        t = _twins.get(tid)
        if not t or t.get("user") != ctx.uid():
            return False
        del _twins[tid]
        _save()
        return True


def set_default_digital_twin(tid: str) -> dict | None:
    """Set a digital twin as the user's default."""
    with _lock:
        t = _twins.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        for tt in _twins.values():
            if tt.get("user") == ctx.uid():
                tt["is_default"] = False
        t["is_default"] = True
        t["updated_at"] = time.time()
        _save()
        return _normalize(dict(t))


def get_supported_languages() -> list:
    """Return the list of supported languages for digital twins."""
    return list(SUPPORTED_LANGUAGES)
