"""Faceless Story & Robo-Blog pipeline.

Generates verified-fact explainers or cinematic stories with a digital narrator
and auto-matched b-roll/visuals. The pipeline:

1. Script generation (AI writes a script from a topic/niche)
2. Voice reference (stored per user, used for TTS)
3. B-roll matching (keywords from script matched to visual tags)
4. Render preparation (clip data ready for studio/render.py)

This phase stores scripts, voice references, and b-roll matches. Actual TTS
and video rendering integrate with whatever provider the user configures.
"""
import json
import re
import secrets
import threading
import time
from pathlib import Path

from . import ai, config, ctx

FACLESS_FILE = config.DATA_DIR / "faceless.json"
_lock = threading.RLock()

STYLES = ("explainer", "cinematic", "story", "listicle", "tutorial")
NARRATOR_STYLES = ("calm", "energetic", "authoritative", "friendly", "dramatic")

try:
    _raw: dict = json.loads(FACLESS_FILE.read_text(encoding="utf-8")) if FACLESS_FILE.exists() else {}
except ValueError:
    _raw = {}
_stories: dict = {sid: s for sid, s in (_raw.get("stories") or {}).items()}


def _save():
    with _lock:
        tmp = FACLESS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"stories": _stories}, indent=1), encoding="utf-8")
        tmp.replace(FACLESS_FILE)


def _mine() -> list:
    u = ctx.uid()
    return [s for s in _stories.values() if s.get("user") == u]


def _normalize(story: dict) -> dict:
    story.setdefault("style", "explainer")
    story.setdefault("narrator_style", "calm")
    story.setdefault("script", "")
    story.setdefault("status", "draft")  # draft | scripting | voiced | rendered | failed
    story.setdefault("b_roll", [])
    story.setdefault("voice_ref", "")
    story.setdefault("languages", ["en"])
    story.setdefault("created_at", time.time())
    story.setdefault("updated_at", time.time())
    story.setdefault("creator_id", "")
    story.setdefault("topic", "")
    return story


def list_stories() -> list:
    """Return the current user's faceless stories."""
    with _lock:
        return [_normalize(dict(s)) for s in _mine()]


def get_story(sid: str) -> dict | None:
    """Get a single story by id (only if owned by the current user)."""
    with _lock:
        s = _stories.get(sid)
        if not s or s.get("user") != ctx.uid():
            return None
        return _normalize(dict(s))


def create_story(data: dict) -> dict:
    """Create a new faceless story."""
    topic = str(data.get("topic", "")).strip()
    if not topic:
        raise ValueError("Give the story a topic.")
    style = str(data.get("style", "explainer")).strip().lower()
    if style not in STYLES:
        raise ValueError(f"Invalid style '{style}'.")
    narrator_style = str(data.get("narrator_style", "calm")).strip().lower()
    if narrator_style not in NARRATOR_STYLES:
        narrator_style = "calm"
    with _lock:
        sid = secrets.token_hex(8)
        now = time.time()
        story = {
            "id": sid,
            "user": ctx.uid(),
            "topic": topic,
            "style": style,
            "narrator_style": narrator_style,
            "script": "",
            "status": "draft",
            "b_roll": [],
            "voice_ref": str(data.get("voice_ref", "")),
            "languages": list(data.get("languages") or ["en"]),
            "created_at": now,
            "updated_at": now,
            "creator_id": str(data.get("creator_id", "")),
        }
        _stories[sid] = story
        _save()
    return _normalize(dict(story))


def update_story(sid: str, data: dict) -> dict | None:
    """Update an existing story."""
    with _lock:
        s = _stories.get(sid)
        if not s or s.get("user") != ctx.uid():
            return None
        if "topic" in data and data["topic"] is not None:
            s["topic"] = str(data["topic"]).strip()
        if "style" in data and data["style"] is not None:
            style = str(data["style"]).strip().lower()
            if style in STYLES:
                s["style"] = style
        if "narrator_style" in data and data["narrator_style"] is not None:
            ns = str(data["narrator_style"]).strip().lower()
            if ns in NARRATOR_STYLES:
                s["narrator_style"] = ns
        if "script" in data and data["script"] is not None:
            s["script"] = str(data["script"])
        if "status" in data and data["status"] is not None:
            s["status"] = str(data["status"])
        if "b_roll" in data and isinstance(data["b_roll"], list):
            s["b_roll"] = data["b_roll"]
        if "voice_ref" in data and data["voice_ref"] is not None:
            s["voice_ref"] = str(data["voice_ref"])
        if "languages" in data and isinstance(data["languages"], list):
            s["languages"] = data["languages"]
        if "creator_id" in data and data["creator_id"] is not None:
            s["creator_id"] = str(data["creator_id"])
        s["updated_at"] = time.time()
        _save()
        return _normalize(dict(s))


def delete_story(sid: str) -> bool:
    """Delete a story."""
    with _lock:
        s = _stories.get(sid)
        if not s or s.get("user") != ctx.uid():
            return False
        del _stories[sid]
        _save()
        return True


SCRIPT_PROMPT = """Write a {style} script for a faceless video about: {topic}

The script will be narrated by a {narrator_style} digital narrator across {languages}.

Requirements:
- Hook in the first 5 seconds
- Clear beginning, middle, and end
- Each section should suggest b-roll visuals (keywords in brackets like [city skyline])
- Keep it under 60 seconds when spoken at a normal pace
- Fact-checkable claims only (no made-up statistics)
- Write in natural, spoken English

Return JSON: {"title": "...", "sections": [{"text": "...", "b_roll": ["kw1", "kw2"]}, ...], "duration_sec": 60}
"""


def generate_script(sid: str) -> dict | None:
    """Generate a script for a story using the AI."""
    if not config.ai_ready():
        raise RuntimeError("The AI is not set up on this server.")
    with _lock:
        s = _stories.get(sid)
        if not s or s.get("user") != ctx.uid():
            return None
        topic = s["topic"]
        style = s.get("style", "explainer")
        narrator_style = s.get("narrator_style", "calm")
        languages = ", ".join(s.get("languages", ["en"]))
    prompt = SCRIPT_PROMPT.format(style=style, topic=topic, narrator_style=narrator_style, languages=languages)
    try:
        out, _model, _spent = ai.call(ai.models()[0], prompt, {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "sections": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "text": {"type": "STRING"},
                            "b_roll": {"type": "ARRAY", "items": {"type": "STRING"}},
                        },
                        "required": ["text", "b_roll"],
                    },
                },
                "duration_sec": {"type": "INTEGER"},
            },
            "required": ["title", "sections", "duration_sec"],
        })
    except Exception as e:
        raise RuntimeError(f"Script generation failed: {e}")
    with _lock:
        s = _stories[sid]
        s["script"] = json.dumps(out, indent=1)
        s["status"] = "scripted"
        s["updated_at"] = time.time()
        _save()
        return _normalize(dict(s))


def match_b_roll(sid: str) -> dict | None:
    """Auto-match b-roll keywords from the script sections."""
    with _lock:
        s = _stories.get(sid)
        if not s or s.get("user") != ctx.uid():
            return None
        script = s.get("script", "")
    if not script:
        raise ValueError("No script generated yet.")
    try:
        data = json.loads(script)
    except ValueError:
        raise ValueError("Script is not valid JSON.")
    sections = data.get("sections", [])
    b_roll = []
    for i, sec in enumerate(sections):
        keywords = sec.get("b_roll", [])
        b_roll.append({
            "section": i,
            "text": sec.get("text", "")[:200],
            "keywords": keywords[:5],
        })
    with _lock:
        s = _stories[sid]
        s["b_roll"] = b_roll
        s["status"] = "voiced"
        s["updated_at"] = time.time()
        _save()
        return _normalize(dict(s))
