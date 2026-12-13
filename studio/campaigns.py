"""Campaign system: organize clips into automated content pipelines.

Campaigns live in data/campaigns.json and are per-user. A campaign has a mode
(stream, podcast, faceless, robo-blog), rules for clip selection, target
platforms, and an autopost toggle. When autopost is on, clips that match the
campaign rules are queued to the campaign's platforms automatically.
"""
import json
import re
import secrets
import threading
import time
from pathlib import Path

from . import config, ctx, posting

CAMPAIGNS_FILE = config.DATA_DIR / "campaigns.json"
_lock = threading.RLock()

MODES = ("stream", "podcast", "faceless", "robo-blog")
PLATFORMS = ("tiktok", "instagram", "youtube", "x")

try:
    _raw: dict = json.loads(CAMPAIGNS_FILE.read_text(encoding="utf-8")) if CAMPAIGNS_FILE.exists() else {}
except ValueError:
    _raw = {}
_campaigns: dict = {cid: c for cid, c in (_raw.get("campaigns") or {}).items()}


def _save():
    with _lock:
        tmp = CAMPAIGNS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"campaigns": _campaigns}, indent=1), encoding="utf-8")
        tmp.replace(CAMPAIGNS_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [c for c in _campaigns.values() if c.get("user") == u]


def _normalize(camp: dict) -> dict:
    """Ensure older campaign objects have default values for extended fields."""
    camp.setdefault("mode", "stream")
    camp.setdefault("rules", {
        "min_duration": 30,
        "max_duration": 60,
        "require_game_events": False,
        "require_transcript": True,
        "min_score": 70,
    })
    camp.setdefault("platforms", ["tiktok", "youtube"])
    camp.setdefault("autopost", False)
    camp.setdefault("created_at", time.time())
    camp.setdefault("updated_at", time.time())
    camp.setdefault("creator_id", "")
    camp.setdefault("description", "")
    return camp


def list_campaigns() -> list:
    """Return the current user's campaigns."""
    with _lock:
        return [_normalize(dict(c)) for c in _mine()]


def get_campaign(cid: str) -> dict | None:
    """Get a single campaign by id (only if owned by the current user)."""
    with _lock:
        c = _campaigns.get(cid)
        if not c or c.get("user") != ctx.uid():
            return None
        return _normalize(dict(c))


def create_campaign(data: dict) -> dict:
    """Create a new campaign."""
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Give the campaign a name.")
    mode = str(data.get("mode", "stream")).strip().lower()
    if mode not in MODES:
        raise ValueError(f"Invalid mode '{mode}': must be one of {', '.join(MODES)}.")
    platforms = data.get("platforms") or ["tiktok", "youtube"]
    platforms = [p for p in platforms if p in PLATFORMS][:4] or ["tiktok", "youtube"]
    rules = data.get("rules") or {}
    with _lock:
        cid = secrets.token_hex(8)
        now = time.time()
        camp = {
            "id": cid,
            "user": ctx.uid(),
            "name": name,
            "description": str(data.get("description", ""))[:500],
            "mode": mode,
            "rules": {
                "min_duration": int(rules.get("min_duration", 30)),
                "max_duration": int(rules.get("max_duration", 60)),
                "require_game_events": bool(rules.get("require_game_events", False)),
                "require_transcript": bool(rules.get("require_transcript", True)),
                "min_score": int(rules.get("min_score", 70)),
            },
            "platforms": list(platforms),
            "autopost": bool(data.get("autopost", False)),
            "created_at": now,
            "updated_at": now,
            "creator_id": str(data.get("creator_id", "")),
        }
        _campaigns[cid] = camp
        _save()
    return _normalize(dict(camp))


def update_campaign(cid: str, data: dict) -> dict | None:
    """Update an existing campaign."""
    with _lock:
        c = _campaigns.get(cid)
        if not c or c.get("user") != ctx.uid():
            return None
        if "name" in data and data["name"] is not None:
            c["name"] = str(data["name"]).strip() or c["name"]
        if "description" in data and data["description"] is not None:
            c["description"] = str(data["description"])[:500]
        if "mode" in data and data["mode"] is not None:
            mode = str(data["mode"]).strip().lower()
            if mode in MODES:
                c["mode"] = mode
        if "platforms" in data and data["platforms"] is not None:
            plats = [p for p in data["platforms"] if p in PLATFORMS][:4]
            c["platforms"] = plats or ["tiktok", "youtube"]
        if "autopost" in data:
            c["autopost"] = bool(data["autopost"])
        if "creator_id" in data and data["creator_id"] is not None:
            c["creator_id"] = str(data["creator_id"])
        if "rules" in data and isinstance(data["rules"], dict):
            r = data["rules"]
            c["rules"] = {
                "min_duration": int(r.get("min_duration", c["rules"].get("min_duration", 30))),
                "max_duration": int(r.get("max_duration", c["rules"].get("max_duration", 60))),
                "require_game_events": bool(r.get("require_game_events", c["rules"].get("require_game_events", False))),
                "require_transcript": bool(r.get("require_transcript", c["rules"].get("require_transcript", True))),
                "min_score": int(r.get("min_score", c["rules"].get("min_score", 70))),
            }
        c["updated_at"] = time.time()
        _save()
        return _normalize(dict(c))


def delete_campaign(cid: str) -> bool:
    """Delete a campaign."""
    with _lock:
        c = _campaigns.get(cid)
        if not c or c.get("user") != ctx.uid():
            return False
        del _campaigns[cid]
        _save()
        return True


def set_autopost(cid: str, enabled: bool) -> dict | None:
    """Toggle autopost on a campaign."""
    return update_campaign(cid, {"autopost": bool(enabled)})


def matches_rules(clip: dict, rules: dict) -> bool:
    """Check whether a clip matches a campaign's rules."""
    dur = clip.get("duration") or (clip.get("end", 0) - clip.get("start", 0))
    if dur < rules.get("min_duration", 0):
        return False
    if rules.get("max_duration") and dur > rules["max_duration"]:
        return False
    if rules.get("require_transcript") and not clip.get("transcript") and not clip.get("hook"):
        return False
    if rules.get("require_game_events") and not clip.get("game_events"):
        return False
    if clip.get("score", 0) < rules.get("min_score", 0):
        return False
    return True


def campaign_for_clip(clip: dict) -> list:
    """Return campaigns (owned by current user) whose rules match this clip and have autopost on."""
    out = []
    for c in _mine():
        if not c.get("autopost"):
            continue
        if matches_rules(clip, c.get("rules", {})):
            out.append(c)
    return out


def campaign_autopost_on_clip_ready(job: dict, clip: dict):
    """Callback for on_clip_ready: auto-queue clips to matching campaigns with autopost on."""
    try:
        matching = campaign_for_clip(clip)
        if not matching:
            return
        from . import posting
        u = ctx.uid()
        for camp in matching:
            platforms = camp.get("platforms", ["tiktok", "youtube"])
            # Get accounts for these platforms
            from . import accounts as acct_mod
            user_accts = acct_mod.list_accounts() if hasattr(acct_mod, "list_accounts") else []
            # Filter accounts by platform
            acc_ids = []
            for a in user_accts:
                if a.get("platform") in platforms:
                    acc_ids.append(a["id"])
            if not acc_ids:
                continue
            # Build clip meta for posting
            clip_meta = {
                "title": clip.get("title", ""),
                "description": clip.get("description", ""),
                "hashtags": clip.get("hashtags", []),
                "hook": clip.get("hook", ""),
                "start": clip.get("start", 0),
                "end": clip.get("end", 0),
                "score": clip.get("score", 0),
                "duration": clip.get("end", 0) - clip.get("start", 0),
                "transcript": clip.get("transcript", ""),
                "game_events": clip.get("game_events", []),
            }
            try:
                made = posting.enqueue(job, clip, acc_ids, status="scheduled",
                                       title=clip_meta["title"],
                                       description=clip_meta["description"],
                                       hashtags=clip_meta["hashtags"])
                if made:
                    creators_log = getattr(__import__("studio.creators", fromlist=["log"]), "log", None)
                    if creators_log:
                        creators_log(job.get("creator"), f"Auto-queued clip to campaign '{camp['name']}' ({len(made)} accounts)")
            except Exception as e:
                print(f"Campaign autopost failed for {camp['name']}: {e}")
    except Exception as e:
        print(f"Campaign autopost callback error: {e}")
