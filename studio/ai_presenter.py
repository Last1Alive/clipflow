"""AI presenter / teleprompter / faceless story modes.

AI presenters live in data/ai_presenters.json and are per-user. An AI presenter
stores a script, voice/digital twin reference, language, and teleprompter
settings (speed, font size, etc.). Used for faceless video narration and
on-screen teleprompter display.
"""
import json
import secrets
import threading
import time
from pathlib import Path

from . import config, ctx

AI_PRESENTERS_FILE = config.DATA_DIR / "ai_presenters.json"
_lock = threading.RLock()

try:
    _raw: dict = json.loads(AI_PRESENTERS_FILE.read_text(encoding="utf-8")) if AI_PRESENTERS_FILE.exists() else {}
except ValueError:
    _raw = {}
_presenters: dict = {pid: p for pid, p in (_raw.get("ai_presenters") or {}).items()}


def _save():
    with _lock:
        tmp = AI_PRESENTERS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"ai_presenters": _presenters}, indent=1), encoding="utf-8")
        tmp.replace(AI_PRESENTERS_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [p for p in _presenters.values() if p.get("user") == u]


def _normalize(presenter: dict) -> dict:
    presenter.setdefault("name", "My AI Presenter")
    presenter.setdefault("script", "")
    presenter.setdefault("voice_ref", "")
    presenter.setdefault("digital_twin_id", "")
    presenter.setdefault("language", "en")
    presenter.setdefault("teleprompter_speed", 150)  # words per minute
    presenter.setdefault("teleprompter_font_size", 24)
    presenter.setdefault("status", "draft")  # draft | recording | rendered | failed
    presenter.setdefault("is_default", False)
    presenter.setdefault("created_at", time.time())
    presenter.setdefault("updated_at", time.time())
    presenter.setdefault("creator_id", "")
    return presenter


def list_ai_presenters() -> list:
    """Return the current user's AI presenters."""
    with _lock:
        return [_normalize(dict(p)) for p in _mine()]


def get_ai_presenter(pid: str) -> dict | None:
    """Get a single AI presenter by id (only if owned by the current user)."""
    with _lock:
        p = _presenters.get(pid)
        if not p or p.get("user") != ctx.uid():
            return None
        return _normalize(dict(p))


def get_default_ai_presenter() -> dict | None:
    """Return the current user's default AI presenter, or the first one if none is default."""
    with _lock:
        for p in _mine():
            if p.get("is_default"):
                return _normalize(dict(p))
        presenters = _mine()
        return _normalize(dict(presenters[0])) if presenters else None


def create_ai_presenter(data: dict) -> dict:
    """Create a new AI presenter."""
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Give the AI presenter a name.")
    with _lock:
        pid = secrets.token_hex(8)
        now = time.time()
        presenter = {
            "id": pid,
            "user": ctx.uid(),
            "name": name,
            "description": str(data.get("description", ""))[:500],
            "script": str(data.get("script", "")),
            "voice_ref": str(data.get("voice_ref", "")),
            "digital_twin_id": str(data.get("digital_twin_id", "")),
            "language": str(data.get("language", "en")),
            "teleprompter_speed": int(data.get("teleprompter_speed", 150)),
            "teleprompter_font_size": int(data.get("teleprompter_font_size", 24)),
            "status": str(data.get("status", "draft")),
            "is_default": bool(data.get("is_default", False)),
            "created_at": now,
            "updated_at": now,
            "creator_id": str(data.get("creator_id", "")),
        }
        if presenter["is_default"]:
            for p in _presenters.values():
                if p.get("user") == ctx.uid():
                    p["is_default"] = False
        _presenters[pid] = presenter
        _save()
    return _normalize(dict(presenter))


def update_ai_presenter(pid: str, data: dict) -> dict | None:
    """Update an existing AI presenter."""
    with _lock:
        p = _presenters.get(pid)
        if not p or p.get("user") != ctx.uid():
            return None
        if "name" in data and data["name"] is not None:
            p["name"] = str(data["name"]).strip() or p["name"]
        if "description" in data and data["description"] is not None:
            p["description"] = str(data["description"])[:500]
        if "script" in data and data["script"] is not None:
            p["script"] = str(data["script"])
        if "voice_ref" in data and data["voice_ref"] is not None:
            p["voice_ref"] = str(data["voice_ref"])
        if "digital_twin_id" in data and data["digital_twin_id"] is not None:
            p["digital_twin_id"] = str(data["digital_twin_id"])
        if "language" in data and data["language"] is not None:
            p["language"] = str(data["language"])
        if "teleprompter_speed" in data and data["teleprompter_speed"] is not None:
            p["teleprompter_speed"] = int(data["teleprompter_speed"])
        if "teleprompter_font_size" in data and data["teleprompter_font_size"] is not None:
            p["teleprompter_font_size"] = int(data["teleprompter_font_size"])
        if "status" in data and data["status"] is not None:
            p["status"] = str(data["status"])
        if "is_default" in data:
            if data["is_default"]:
                for pp in _presenters.values():
                    if pp.get("user") == ctx.uid():
                        pp["is_default"] = False
            p["is_default"] = bool(data["is_default"])
        if "creator_id" in data and data["creator_id"] is not None:
            p["creator_id"] = str(data["creator_id"])
        p["updated_at"] = time.time()
        _save()
        return _normalize(dict(p))


def delete_ai_presenter(pid: str) -> bool:
    """Delete an AI presenter."""
    with _lock:
        p = _presenters.get(pid)
        if not p or p.get("user") != ctx.uid():
            return False
        del _presenters[pid]
        _save()
        return True


def set_default_ai_presenter(pid: str) -> dict | None:
    """Set an AI presenter as the user's default."""
    with _lock:
        p = _presenters.get(pid)
        if not p or p.get("user") != ctx.uid():
            return None
        for pp in _presenters.values():
            if pp.get("user") == ctx.uid():
                pp["is_default"] = False
        p["is_default"] = True
        p["updated_at"] = time.time()
        _save()
        return _normalize(dict(p))


def generate_teleprompter_script(pid: str) -> dict | None:
    """Generate a teleprompter-ready script from the presenter's script text."""
    with _lock:
        p = _presenters.get(pid)
        if not p or p.get("user") != ctx.uid():
            return None
        script = p.get("script", "")
    if not script:
        raise ValueError("No script to convert to teleprompter format.")
    # Split script into paragraphs/sentences for teleprompter display
    paragraphs = [para.strip() for para in script.split("\n\n") if para.strip()]
    if not paragraphs:
        paragraphs = [s.strip() for s in script.split(". ") if s.strip()]
    total_words = sum(len(para.split()) for para in paragraphs)
    speed = p.get("teleprompter_speed", 150)
    estimated_seconds = int((total_words / speed) * 60)
    with _lock:
        p = _presenters[pid]
        p["teleprompter_script"] = paragraphs
        p["estimated_duration_sec"] = estimated_seconds
        p["updated_at"] = time.time()
        _save()
        return _normalize(dict(p))
