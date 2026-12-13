"""Public Creator Page / media kit (/b/you).

A public-facing profile page for each creator, showing their brand kit,
digital twin, sponsorship contact info, and sample clips. Accessible at
/b/{creator_id} or /b/you for the signed-in user's own page.
"""
import json
import threading
import time
from pathlib import Path

from . import config, ctx, brand_kit, digital_twin

CREATOR_PAGES_FILE = config.DATA_DIR / "creator_pages.json"
_lock = threading.RLock()

try:
    _raw: dict = json.loads(CREATOR_PAGES_FILE.read_text(encoding="utf-8")) if CREATOR_PAGES_FILE.exists() else {}
except ValueError:
    _raw = {}
_pages: dict = {pid: p for pid, p in (_raw.get("creator_pages") or {}).items()}


def _save():
    with _lock:
        tmp = CREATOR_PAGES_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"creator_pages": _pages}, indent=1), encoding="utf-8")
        tmp.replace(CREATOR_PAGES_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [p for p in _pages.values() if p.get("user") == u]


def _normalize(page: dict) -> dict:
    page.setdefault("name", "My Creator Page")
    page.setdefault("handle", "")
    page.setdefault("bio", "")
    page.setdefault("sponsorship_email", "")
    page.setdefault("sponsorship_url", "")
    page.setdefault("social_links", {})  # {platform: url}
    page.setdefault("brand_kit_id", "")
    page.setdefault("digital_twin_id", "")
    page.setdefault("featured_clip_ids", [])
    page.setdefault("is_public", True)
    page.setdefault("created_at", time.time())
    page.setdefault("updated_at", time.time())
    page.setdefault("creator_id", "")
    return page


def get_creator_page(user_id: str) -> dict | None:
    """Get a creator page by user id (public, no auth required)."""
    with _lock:
        for p in _pages.values():
            if p.get("user") == user_id:
                return _normalize(dict(p))
    return None


def get_my_creator_page() -> dict | None:
    """Get the current user's creator page."""
    with _lock:
        u = ctx.uid()
        for p in _pages.values():
            if p.get("user") == u:
                return _normalize(dict(p))
    return None


def create_or_update_creator_page(data: dict) -> dict:
    """Create or update the current user's creator page."""
    with _lock:
        u = ctx.uid()
        existing = None
        for pid, p in _pages.items():
            if p.get("user") == u:
                existing = pid
                break
        now = time.time()
        if existing:
            p = _pages[existing]
            if "name" in data and data["name"] is not None:
                p["name"] = str(data["name"]).strip() or p["name"]
            if "handle" in data and data["handle"] is not None:
                p["handle"] = str(data["handle"]).strip()
            if "bio" in data and data["bio"] is not None:
                p["bio"] = str(data["bio"])[:1000]
            if "sponsorship_email" in data and data["sponsorship_email"] is not None:
                p["sponsorship_email"] = str(data["sponsorship_email"])
            if "sponsorship_url" in data and data["sponsorship_url"] is not None:
                p["sponsorship_url"] = str(data["sponsorship_url"])
            if "social_links" in data and isinstance(data["social_links"], dict):
                p["social_links"] = data["social_links"]
            if "brand_kit_id" in data and data["brand_kit_id"] is not None:
                p["brand_kit_id"] = str(data["brand_kit_id"])
            if "digital_twin_id" in data and data["digital_twin_id"] is not None:
                p["digital_twin_id"] = str(data["digital_twin_id"])
            if "featured_clip_ids" in data and isinstance(data["featured_clip_ids"], list):
                p["featured_clip_ids"] = data["featured_clip_ids"]
            if "is_public" in data:
                p["is_public"] = bool(data["is_public"])
            p["updated_at"] = now
            _save()
            return _normalize(dict(p))
        else:
            pid = f"cp_{secrets_token_hex(8)}"
            page = {
                "id": pid,
                "user": u,
                "name": str(data.get("name", "My Creator Page")),
                "handle": str(data.get("handle", "")),
                "bio": str(data.get("bio", ""))[:1000],
                "sponsorship_email": str(data.get("sponsorship_email", "")),
                "sponsorship_url": str(data.get("sponsorship_url", "")),
                "social_links": data.get("social_links", {}),
                "brand_kit_id": str(data.get("brand_kit_id", "")),
                "digital_twin_id": str(data.get("digital_twin_id", "")),
                "featured_clip_ids": list(data.get("featured_clip_ids", [])),
                "is_public": bool(data.get("is_public", True)),
                "created_at": now,
                "updated_at": now,
                "creator_id": str(data.get("creator_id", "")),
            }
            _pages[pid] = page
            _save()
            return _normalize(dict(page))


def update_creator_page(data: dict) -> dict | None:
    """Update the current user's creator page (alias for create_or_update)."""
    return create_or_update_creator_page(data)


def delete_creator_page() -> bool:
    """Delete the current user's creator page."""
    with _lock:
        u = ctx.uid()
        for pid, p in list(_pages.items()):
            if p.get("user") == u:
                del _pages[pid]
                _save()
                return True
    return False


def get_creator_page_with_brand(user_id: str) -> dict | None:
    """Get a creator page with brand kit and digital twin details populated."""
    page = get_creator_page(user_id)
    if not page:
        return None
    if page.get("brand_kit_id"):
        from . import brand_kit as bk
        kit = bk.get_brand_kid(page["brand_kit_id"])
        if kit:
            page["brand_kit"] = kit
    if page.get("digital_twin_id"):
        from . import digital_twin as dt
        twin = dt.get_digital_twin(page["digital_twin_id"])
        if twin:
            page["digital_twin"] = twin
    return page


def secrets_token_hex(nbytes: int = 8) -> str:
    import secrets
    return secrets.token_hex(nbytes)
