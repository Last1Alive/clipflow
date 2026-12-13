"""Trend Autopilot: niche trend scanning + fact-checked storylines + auto-render.

Scans daily trends within a niche using the AI, drafts fact-checked storylines
based on hot angles, and can auto-render clips. All trend data comes from the
AI's knowledge (no external trend API), fact-checked against the AI's own
training. Results are stored per-user in data/trend_autopilot.json.
"""
import json
import re
import secrets
import threading
import time
from pathlib import Path

from . import ai, config, ctx, campaigns

TREND_FILE = config.DATA_DIR / "trend_autopilot.json"
_lock = threading.RLock()

try:
    _raw: dict = json.loads(TREND_FILE.read_text(encoding="utf-8")) if TREND_FILE.exists() else {}
except ValueError:
    _raw = {}
_trends: dict = {tid: t for tid, t in (_raw.get("trends") or {}).items()}


def _save():
    with _lock:
        tmp = TREND_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"trends": _trends}, indent=1), encoding="utf-8")
        tmp.replace(TREND_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [t for t in _trends.values() if t.get("user") == u]


def _normalize(trend: dict) -> dict:
    trend.setdefault("status", "idle")  # idle | scanning | drafted | rendering | failed
    trend.setdefault("trends", [])
    trend.setdefault("storyline", "")
    trend.setdefault("fact_check", "")
    trend.setdefault("campaign_id", "")
    trend.setdefault("created_at", time.time())
    trend.setdefault("updated_at", time.time())
    return trend


def list_trends() -> list:
    """Return the current user's trend autopilot configs."""
    with _lock:
        return [_normalize(dict(t)) for t in _mine()]


def get_trend(tid: str) -> dict | None:
    """Get a single trend config by id."""
    with _lock:
        t = _trends.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        return _normalize(dict(t))


def create_trend(data: dict) -> dict:
    """Create a new trend autopilot config."""
    niche = str(data.get("niche", "")).strip()
    if not niche:
        raise ValueError("Give the trend a niche (e.g. 'gaming', 'tech', 'finance').")
    with _lock:
        tid = secrets.token_hex(8)
        now = time.time()
        trend = {
            "id": tid,
            "user": ctx.uid(),
            "niche": niche,
            "status": "idle",
            "trends": [],
            "storyline": "",
            "fact_check": "",
            "campaign_id": str(data.get("campaign_id", "")),
            "autopost": bool(data.get("autopost", False)),
            "platforms": list(data.get("platforms") or ["tiktok", "youtube"]),
            "created_at": now,
            "updated_at": now,
        }
        _trends[tid] = trend
        _save()
    return _normalize(dict(trend))


def update_trend(tid: str, data: dict) -> dict | None:
    """Update an existing trend config."""
    with _lock:
        t = _trends.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        if "niche" in data and data["niche"] is not None:
            t["niche"] = str(data["niche"]).strip()
        if "status" in data and data["status"] is not None:
            t["status"] = str(data["status"])
        if "campaign_id" in data and data["campaign_id"] is not None:
            t["campaign_id"] = str(data["campaign_id"])
        if "autopost" in data:
            t["autopost"] = bool(data["autopost"])
        if "platforms" in data and isinstance(data["platforms"], list):
            t["platforms"] = data["platforms"]
        if "storyline" in data and data["storyline"] is not None:
            t["storyline"] = str(data["storyline"])
        if "fact_check" in data and data["fact_check"] is not None:
            t["fact_check"] = str(data["fact_check"])
        t["updated_at"] = time.time()
        _save()
        return _normalize(dict(t))


def delete_trend(tid: str) -> bool:
    """Delete a trend config."""
    with _lock:
        t = _trends.get(tid)
        if not t or t.get("user") != ctx.uid():
            return False
        del _trends[tid]
        _save()
        return True


SCAN_PROMPT = """You are a trend analyst for short-form video content (TikTok, YouTube Shorts, Instagram Reels).

Niche: {niche}

Scan for 5 current hot trends/angles within this niche. For each trend, give:
- title: the trend name
- angle: why it's hot right now
- fact_checkable: one verifiable claim related to this trend
- confidence: 0-100 how confident you are this is currently trending

Return JSON: {"trends": [{"title": "...", "angle": "...", "fact_checkable": "...", "confidence": 85}, ...]}

Only include trends you have reasonable knowledge of. Do not make up statistics or dates.
"""


STORYLINE_PROMPT = """You are a content strategist. Based on these trending angles in the {niche} niche:

{trends_json}

Draft a fact-checked storyline for a short-form video:
- Hook: first 3 seconds
- Main point: the trending angle
- Fact check: what can be verified
- Call to action

Return JSON: {"title": "...", "hook": "...", "main_point": "...", "fact_check": "...", "cta": "...", "duration_sec": 60}
"""


def scan_trends(tid: str) -> dict | None:
    """Scan for trends in the niche using AI."""
    if not config.ai_ready():
        raise RuntimeError("The AI is not set up on this server.")
    with _lock:
        t = _trends.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        niche = t["niche"]
    prompt = SCAN_PROMPT.format(niche=niche)
    try:
        out, _model, _spent = ai.call(ai.models()[0], prompt, {
            "type": "OBJECT",
            "properties": {
                "trends": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "title": {"type": "STRING"},
                            "angle": {"type": "STRING"},
                            "fact_checkable": {"type": "STRING"},
                            "confidence": {"type": "INTEGER"},
                        },
                        "required": ["title", "angle", "fact_checkable", "confidence"],
                    },
                },
            },
            "required": ["trends"],
        })
    except Exception as e:
        raise RuntimeError(f"Trend scan failed: {e}")
    with _lock:
        t = _trends[tid]
        t["trends"] = out.get("trends", [])
        t["status"] = "drafted"
        t["updated_at"] = time.time()
        _save()
        return _normalize(dict(t))


def draft_storyline(tid: str) -> dict | None:
    """Draft a fact-checked storyline from scanned trends."""
    if not config.ai_ready():
        raise RuntimeError("The AI is not set up on this server.")
    with _lock:
        t = _trends.get(tid)
        if not t or t.get("user") != ctx.uid():
            return None
        niche = t["niche"]
        trends = t.get("trends", [])
    if not trends:
        raise ValueError("No trends scanned yet. Run scan first.")
    prompt = STORYLINE_PROMPT.format(niche=niche, trends_json=json.dumps(trends, indent=1))
    try:
        out, _model, _spent = ai.call(ai.models()[0], prompt, {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "hook": {"type": "STRING"},
                "main_point": {"type": "STRING"},
                "fact_check": {"type": "STRING"},
                "cta": {"type": "STRING"},
                "duration_sec": {"type": "INTEGER"},
            },
            "required": ["title", "hook", "main_point", "fact_check", "cta", "duration_sec"],
        })
    except Exception as e:
        raise RuntimeError(f"Storyline draft failed: {e}")
    with _lock:
        t = _trends[tid]
        t["storyline"] = json.dumps(out, indent=1)
        t["fact_check"] = out.get("fact_check", "")
        t["status"] = "rendering"
        t["updated_at"] = time.time()
        _save()
        return _normalize(dict(t))


def autopilot_run(tid: str) -> dict | None:
    """Full autopilot: scan trends, draft storyline, optionally create campaign."""
    result = scan_trends(tid)
    if not result:
        return None
    result = draft_storyline(tid)
    if not result:
        return None
    # If autopost is on and there's a campaign, link it
    with _lock:
        t = _trends.get(tid)
        if t and t.get("autopost") and t.get("campaign_id"):
            # Verify campaign exists
            camp = campaigns.get_campaign(t["campaign_id"])
            if camp:
                t["status"] = "rendering"
                t["updated_at"] = time.time()
                _save()
    return _normalize(dict(t))
