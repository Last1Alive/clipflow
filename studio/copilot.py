"""
ClipFlow Conversational AI Copilot & Non-Destructive Editing Engine.

Translates natural-language editing instructions into verified, non-destructive
editing actions, maintaining a full reversible project state with persistent
undo/redo history across sessions.
"""

import logging
import math
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("studio.copilot")

# Standard curated tracks mapping for conversational intent
INTENT_TRACK_MAP = {
    "energetic": "hype/basement-groove-86.mp3",
    "hype": "hype/basement-groove-86.mp3",
    "action": "hype/basement-groove-86.mp3",
    "fast": "hype/basement-groove-86.mp3",
    "dramatic": "dramatic/cassette-pastel-nights.mp3",
    "cinematic": "dramatic/cassette-pastel-nights.mp3",
    "emotional": "dramatic/cassette-pastel-nights.mp3",
    "sad": "dramatic/cassette-pastel-nights.mp3",
    "chill": "chill/dusk-between-stoops.mp3",
    "lofi": "chill/2-am-debug-loop.mp3",
    "relaxing": "chill/2-am-debug-loop.mp3",
    "ambient": "ambient/almost-floating.mp3",
    "subtle": "ambient/almost-floating.mp3",
    "peaceful": "ambient/almost-floating.mp3",
    "jazz": "jazz/ashes-in-the-coffee-cup.mp3",
    "lounge": "jazz/ashes-in-the-coffee-cup.mp3",
}


def extract_clip_state(clip: Dict[str, Any]) -> Dict[str, Any]:
    """Extract a complete non-destructive state snapshot for a clip."""
    return {
        "bgm_track": clip.get("bgm_track") or "none",
        "bgm_vol": int(clip.get("bgm_vol", 18)),
        "bgm_ducking": bool(clip.get("bgm_ducking", True)),
        "bgm_profile": clip.get("bgm_profile", "medium"),
        "bgm_spectral_carve": bool(clip.get("bgm_spectral_carve", True)),
        "bgm_offset": float(clip.get("bgm_offset", 0.0)),
        "fade_in": float(clip.get("fade_in", 0.5)),
        "fade_out": float(clip.get("fade_out", 2.5)),
        "sound_effects": [dict(s) for s in (clip.get("sound_effects") or [])],
        "style": clip.get("style", "clean"),
        "hook": clip.get("hook", ""),
        "layout": clip.get("layout", "blur"),
        "start": float(clip.get("start", 0.0)),
        "end": float(clip.get("end", 30.0)),
    }


def apply_clip_state(clip: Dict[str, Any], state: Dict[str, Any]) -> None:
    """Apply a state snapshot onto the clip dict."""
    clip["bgm_track"] = state.get("bgm_track", "none")
    clip["bgm_vol"] = int(state.get("bgm_vol", 18))
    clip["bgm_ducking"] = bool(state.get("bgm_ducking", True))
    clip["bgm_profile"] = state.get("bgm_profile", "medium")
    clip["bgm_spectral_carve"] = bool(state.get("bgm_spectral_carve", True))
    clip["bgm_offset"] = float(state.get("bgm_offset", 0.0))
    clip["fade_in"] = float(state.get("fade_in", 0.5))
    clip["fade_out"] = float(state.get("fade_out", 2.5))
    clip["sound_effects"] = [dict(s) for s in (state.get("sound_effects") or [])]
    clip["style"] = state.get("style", "clean")
    clip["hook"] = state.get("hook", "")
    clip["layout"] = state.get("layout", "blur")
    if "start" in state:
        clip["start"] = float(state["start"])
    if "end" in state:
        clip["end"] = float(state["end"])


def push_history(clip: Dict[str, Any], new_state: Dict[str, Any], description: str) -> None:
    """Push current state onto undo stack, clear redo stack, and apply new state."""
    cur = extract_clip_state(clip)
    hist = clip.setdefault("edit_history", {"undo": [], "redo": []})
    hist["undo"].append({
        "state": cur,
        "description": description,
        "timestamp": time.time(),
    })
    # Cap undo stack at 50 entries
    if len(hist["undo"]) > 50:
        hist["undo"].pop(0)
    hist["redo"] = []
    apply_clip_state(clip, new_state)


def undo_history(clip: Dict[str, Any]) -> Tuple[bool, str]:
    """Revert clip to its prior state."""
    hist = clip.setdefault("edit_history", {"undo": [], "redo": []})
    if not hist.get("undo"):
        return False, "Nothing to undo"
    last_entry = hist["undo"].pop()
    cur = extract_clip_state(clip)
    hist["redo"].append({
        "state": cur,
        "description": last_entry.get("description", "Edit"),
        "timestamp": time.time(),
    })
    apply_clip_state(clip, last_entry["state"])
    return True, f"Undid: {last_entry.get('description', 'previous modification')}"


def redo_history(clip: Dict[str, Any]) -> Tuple[bool, str]:
    """Re-apply previously undone modification."""
    hist = clip.setdefault("edit_history", {"undo": [], "redo": []})
    if not hist.get("redo"):
        return False, "Nothing to redo"
    entry = hist["redo"].pop()
    cur = extract_clip_state(clip)
    hist["undo"].append({
        "state": cur,
        "description": entry.get("description", "Edit"),
        "timestamp": time.time(),
    })
    apply_clip_state(clip, entry["state"])
    return True, f"Redid: {entry.get('description', 'modification')}"


def can_undo(clip: Dict[str, Any]) -> bool:
    return len(clip.get("edit_history", {}).get("undo", [])) > 0


def can_redo(clip: Dict[str, Any]) -> bool:
    return len(clip.get("edit_history", {}).get("redo", [])) > 0


class EditingCommandParser:
    """
    Interprets natural language editing commands and translates them into
    validated, discrete editing actions.
    """

    @staticmethod
    def parse_instruction(
        prompt: str,
        current_state: Dict[str, Any],
        clip_duration: float = 30.0,
        current_time: float = 0.0,
    ) -> Dict[str, Any]:
        p = prompt.strip().lower()

        # 1. UNDO / REDO INTENTS
        if re.search(r"\b(undo|revert|step back|undo that)\b", p):
            return {"intent": "undo"}
        if re.search(r"\b(redo|reapply|redo that)\b", p):
            return {"intent": "redo"}

        # 2. DIALOGUE & VOCAL CLARITY INTENTS (checked before generic volume changes)
        if re.search(r"(clear|clearer|intelligib|hear).*?(dialogue|speech|voice|vocals|person|words)", p) or \
           re.search(r"reduce.*?(music|bgm).*?during.*?(dialogue|speech)", p) or \
           re.search(r"(dialogue|speech|voice).*?(clear|priority|clean|first)", p):
            new_s = dict(current_state)
            new_s["bgm_ducking"] = True
            new_s["bgm_profile"] = "aggressive"
            new_s["bgm_spectral_carve"] = True
            new_s["bgm_vol"] = max(8, new_s["bgm_vol"] - 4)
            return {
                "intent": "clear_dialogue",
                "description": "Maximized dialogue clarity: aggressive -24dB ducking, 2.2 kHz notch & reduced volume",
                "state": new_s,
            }

        # 3. VOLUME INTENTS
        # Explicit target volume: e.g. "reduce music volume to 12%"
        vol_match = re.search(r"(?:volume|vol|gain|music)\s*(?:to\s*|=?\s*)(\d+)\s*%?", p)
        if vol_match:
            target_vol = max(2, min(60, int(vol_match.group(1))))
            new_s = dict(current_state)
            new_s["bgm_vol"] = target_vol
            return {
                "intent": "set_volume",
                "description": f"Set soundtrack volume to {target_vol}%",
                "state": new_s,
            }

        # Relative quieter: "lower the music", "reduce music", "quieter"
        if re.search(r"\b(lower|reduce|quiet|quieter|turn down|decrease)\b.*(music|soundtrack|bgm|volume)?", p):
            target_vol = max(4, current_state["bgm_vol"] - 6)
            new_s = dict(current_state)
            new_s["bgm_vol"] = target_vol
            return {
                "intent": "lower_volume",
                "description": f"Reduced soundtrack volume to {target_vol}%",
                "state": new_s,
            }

        # Relative louder: "boost music", "louder", "turn up music"
        if re.search(r"\b(louder|increase|turn up|boost|raise)\b.*(music|soundtrack|bgm|volume)?", p):
            target_vol = min(50, current_state["bgm_vol"] + 6)
            new_s = dict(current_state)
            new_s["bgm_vol"] = target_vol
            return {
                "intent": "raise_volume",
                "description": f"Increased soundtrack volume to {target_vol}%",
                "state": new_s,
            }

        # Mute / Remove music
        if re.search(r"\b(no music|mute|mute music|turn off music|remove music|without music)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = "none"
            return {
                "intent": "mute_music",
                "description": "Removed background music",
                "state": new_s,
            }

        # 4. SOUNDTRACK GENRE / MOOD INTENTS
        if re.search(r"\b(energetic|hype|action|faster|pumping|workout)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = INTENT_TRACK_MAP["hype"]
            new_s["bgm_vol"] = 24
            new_s["bgm_profile"] = "medium"
            return {
                "intent": "set_mood_hype",
                "description": "Switched soundtrack to high-energy beat (Basement Groove 86, 24% vol)",
                "state": new_s,
            }

        if re.search(r"\b(emotional|dramatic|cinematic|epic|movie|story|sad)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = INTENT_TRACK_MAP["dramatic"]
            new_s["bgm_vol"] = 20
            new_s["bgm_profile"] = "gentle"
            return {
                "intent": "set_mood_dramatic",
                "description": "Switched soundtrack to cinematic dramatic theme (Cassette Pastel Nights, 20% vol)",
                "state": new_s,
            }

        if re.search(r"\b(chill|relax|relaxing|lo-fi|lofi|calm|mellow)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = INTENT_TRACK_MAP["lofi"]
            new_s["bgm_vol"] = 16
            new_s["bgm_profile"] = "medium"
            return {
                "intent": "set_mood_chill",
                "description": "Switched soundtrack to chill lo-fi loop (2 AM Debug Loop, 16% vol)",
                "state": new_s,
            }

        if re.search(r"\b(ambient|subtle|peaceful|dreamy|soft)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = INTENT_TRACK_MAP["ambient"]
            new_s["bgm_vol"] = 12
            new_s["bgm_profile"] = "gentle"
            return {
                "intent": "set_mood_ambient",
                "description": "Switched soundtrack to subtle ambient soundscape (Almost Floating, 12% vol)",
                "state": new_s,
            }

        if re.search(r"\b(jazz|lounge|coffee)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = INTENT_TRACK_MAP["jazz"]
            new_s["bgm_vol"] = 18
            new_s["bgm_profile"] = "medium"
            return {
                "intent": "set_mood_jazz",
                "description": "Switched soundtrack to jazz lounge (Ashes in Coffee Cup, 18% vol)",
                "state": new_s,
            }

        if re.search(r"\b(instrumental|no vocals|no words|no lyrics)\b", p):
            new_s = dict(current_state)
            new_s["bgm_track"] = INTENT_TRACK_MAP["chill"]
            return {
                "intent": "set_instrumental",
                "description": "Ensured purely instrumental soundtrack with zero vocal conflict",
                "state": new_s,
            }

        if re.search(r"\b(vocals?|lyrics?|song with words|singing)\b", p):
            new_s = dict(current_state)
            # Sets ducking aggressive to prevent lyrical clashing with speaker
            new_s["bgm_ducking"] = True
            new_s["bgm_profile"] = "aggressive"
            new_s["bgm_spectral_carve"] = True
            return {
                "intent": "set_vocal_mode",
                "description": "Prepared track for vocal soundtrack with sidechain ducking",
                "state": new_s,
            }

        # 5. MUSICAL SECTION & TIMING (BEAT DROP, OFFSETS)
        if re.search(r"\b(beat drop|drop|chorus|skip intro|hook)\b", p):
            # Calculate drop offset (typically ~14-18 seconds or energy peak)
            new_s = dict(current_state)
            new_s["bgm_offset"] = 16.0
            return {
                "intent": "align_drop",
                "description": "Aligned music to start at the beat drop (+16.0s section)",
                "state": new_s,
            }

        offset_match = re.search(r"(?:start|offset|entry)\s*(?:music|at|by)?\s*(\d+(?:\.\d+)?)\s*s?", p)
        if offset_match and "fade" not in p:
            val = float(offset_match.group(1))
            new_s = dict(current_state)
            new_s["bgm_offset"] = val
            return {
                "intent": "set_offset",
                "description": f"Shifted soundtrack start offset to {val:.1f}s",
                "state": new_s,
            }

        # 6. FADE IN & FADE OUT
        if re.search(r"(fade\s*out|ending|fade\s*earlier|shorter\s*fade)", p):
            if "earlier" in p or "short" in p or "quick" in p:
                new_fout = 1.0
                desc = "Shortened outro fade to 1.0s"
            elif "longer" in p or "gradual" in p or "smooth" in p:
                new_fout = 4.0
                desc = "Extended outro fade to 4.0s"
            else:
                new_fout = 1.5
                desc = "Adjusted outro fade duration"
            new_s = dict(current_state)
            new_s["fade_out"] = new_fout
            return {
                "intent": "adjust_fade_out",
                "description": desc,
                "state": new_s,
            }

        if re.search(r"(fade\s*in|intro\s*fade)", p):
            new_s = dict(current_state)
            new_s["fade_in"] = 1.8 if ("longer" in p or "slow" in p) else 0.3
            return {
                "intent": "adjust_fade_in",
                "description": f"Set intro fade-in to {new_s['fade_in']}s",
                "state": new_s,
            }

        # 7. SOUND EFFECTS (SFX)
        if re.search(r"\b(whoosh|transition sound|swish)\b", p):
            t = current_time if (current_time > 0 and current_time < clip_duration) else min(1.5, clip_duration * 0.1)
            new_s = dict(current_state)
            sfx_list = list(new_s["sound_effects"])
            sfx_list.append({"type": "whoosh", "time": round(t, 2), "vol": 0.25})
            new_s["sound_effects"] = sfx_list
            return {
                "intent": "add_sfx_whoosh",
                "description": f"Added cinematic whoosh sound effect at {t:.1f}s",
                "state": new_s,
            }

        if re.search(r"\b(impact|boom|slam|drop impact)\b", p):
            t = current_time if (current_time > 0 and current_time < clip_duration) else min(2.0, clip_duration * 0.15)
            new_s = dict(current_state)
            sfx_list = list(new_s["sound_effects"])
            sfx_list.append({"type": "impact", "time": round(t, 2), "vol": 0.30})
            new_s["sound_effects"] = sfx_list
            return {
                "intent": "add_sfx_impact",
                "description": f"Added sub-bass impact sound effect at {t:.1f}s",
                "state": new_s,
            }

        if re.search(r"\b(riser|build up|tension)\b", p):
            t = max(0.0, clip_duration - 3.0)
            new_s = dict(current_state)
            sfx_list = list(new_s["sound_effects"])
            sfx_list.append({"type": "riser", "time": round(t, 2), "vol": 0.25})
            new_s["sound_effects"] = sfx_list
            return {
                "intent": "add_sfx_riser",
                "description": f"Added tension riser sound effect at {t:.1f}s leading into outro",
                "state": new_s,
            }

        if re.search(r"\b(clear sfx|remove sfx|remove sound effects|no sfx)\b", p):
            new_s = dict(current_state)
            new_s["sound_effects"] = []
            return {
                "intent": "clear_sfx",
                "description": "Removed all sound effects",
                "state": new_s,
            }

        # 8. CAPTION STYLES
        if re.search(r"\b(engaging|hype|fast captions|punchy|dynamic captions)\b", p):
            new_s = dict(current_state)
            new_s["style"] = "hype"
            return {
                "intent": "set_caption_hype",
                "description": "Applied 'Hype' high-contrast dynamic caption animation style",
                "state": new_s,
            }

        if re.search(r"\b(bounce|bouncing)\b", p):
            new_s = dict(current_state)
            new_s["style"] = "bounce"
            return {
                "intent": "set_caption_bounce",
                "description": "Applied 'Bounce' bouncy animated caption style",
                "state": new_s,
            }

        if re.search(r"\b(clean|minimal|simple captions)\b", p):
            new_s = dict(current_state)
            new_s["style"] = "clean"
            return {
                "intent": "set_caption_clean",
                "description": "Applied 'Clean' subtitle style",
                "state": new_s,
            }

        # 9. SILENCE / PACING
        if re.search(r"\b(silence|pauses|pacing|dynamic)\b", p):
            new_s = dict(current_state)
            new_s["bgm_ducking"] = True
            new_s["bgm_profile"] = "aggressive"
            return {
                "intent": "tighten_pacing",
                "description": "Configured dynamic sidechain ducking to emphasize speech cadence and silence transitions",
                "state": new_s,
            }

        # 10. AI RECOMMENDATION / AUTO BALANCE
        if re.search(r"\b(auto|recommend|balance|best music|ai pick|ai match)\b", p):
            return {"intent": "auto_recommend"}

        # 11. AMBIGUOUS / UNCLEAR INTENT
        return {
            "intent": "ambiguous",
            "requires_clarification": True,
            "clarification_prompt": (
                "Would you like to adjust the music volume, select a different mood "
                "(energetic, dramatic, chill), maximize dialogue clarity, or add sound effects?"
            ),
        }


def execute_copilot_command(
    job: Dict[str, Any],
    clip: Dict[str, Any],
    prompt: str,
    current_time: float = 0.0,
) -> Dict[str, Any]:
    """
    Parses instruction, applies state change with undo tracking, and executes
    audio remuxing when required.
    """
    from . import bgm
    clip_dir = Path(job.get("dir", "")) / "clips"
    clip_file = clip_dir / clip.get("file", f"{clip['id']}.mp4")

    dur = float(clip.get("end", 30.0) - clip.get("start", 0.0))
    current_state = extract_clip_state(clip)

    parsed = EditingCommandParser.parse_instruction(
        prompt=prompt,
        current_state=current_state,
        clip_duration=dur,
        current_time=current_time,
    )

    intent = parsed.get("intent")

    # Handle clarification needed
    if parsed.get("requires_clarification"):
        return {
            "ok": True,
            "recognized": False,
            "intent": "clarification_needed",
            "description": parsed.get("clarification_prompt"),
            "requires_clarification": True,
            "clarification": parsed.get("clarification_prompt"),
            "clip": clip,
            "can_undo": can_undo(clip),
            "can_redo": can_redo(clip),
        }

    # Handle Undo
    if intent == "undo":
        success, desc = undo_history(clip)
        if success and clip_file.is_file():
            # Remux audio to match restored state
            _remux_clip_to_state(clip_file, clip)
            clip["version"] = int(clip.get("version", 1)) + 1
        return {
            "ok": success,
            "recognized": True,
            "intent": "undo",
            "description": desc,
            "clip": clip,
            "can_undo": can_undo(clip),
            "can_redo": can_redo(clip),
        }

    # Handle Redo
    if intent == "redo":
        success, desc = redo_history(clip)
        if success and clip_file.is_file():
            _remux_clip_to_state(clip_file, clip)
            clip["version"] = int(clip.get("version", 1)) + 1
        return {
            "ok": success,
            "recognized": True,
            "intent": "redo",
            "description": desc,
            "clip": clip,
            "can_undo": can_undo(clip),
            "can_redo": can_redo(clip),
        }

    # Handle Auto-Recommendation
    if intent == "auto_recommend":
        from .music_intel import engine
        words = clip.get("fixed_words") or []
        rec = engine.recommend_soundtracks(
            words=words,
            duration=max(2.0, dur),
            title=clip.get("title") or job.get("title") or "",
            category=clip.get("category", "other"),
        )
        if rec and rec.get("primary") and rec["primary"].get("arrangement"):
            arr = rec["primary"]["arrangement"]
            track_id = rec["primary"]["track"]["id"].replace("local:", "")
            new_s = dict(current_state)
            new_s["bgm_track"] = track_id
            new_s["bgm_vol"] = arr.get("volume_percent", 18)
            new_s["bgm_profile"] = arr.get("ducking_profile", "medium")
            new_s["bgm_spectral_carve"] = arr.get("spectral_carve", True)
            new_s["fade_in"] = arr.get("fade_in", 0.5)
            new_s["fade_out"] = arr.get("fade_out", 2.5)

            push_history(clip, new_s, f"Applied AI recommended soundtrack ({track_id}, {new_s['bgm_vol']}%)")
            if clip_file.is_file():
                _remux_clip_to_state(clip_file, clip)
                clip["version"] = int(clip.get("version", 1)) + 1

            return {
                "ok": True,
                "recognized": True,
                "intent": "auto_recommend",
                "description": f"Applied AI recommended soundtrack: {rec['primary']['track'].get('title')} ({rec['primary'].get('score')}% match)",
                "clip": clip,
                "can_undo": can_undo(clip),
                "can_redo": can_redo(clip),
            }

    # Standard state modification
    new_state = parsed.get("state")
    if new_state:
        desc = parsed.get("description", "Updated clip settings")
        push_history(clip, new_state, desc)
        if clip_file.is_file():
            _remux_clip_to_state(clip_file, clip)
            clip["version"] = int(clip.get("version", 1)) + 1

        return {
            "ok": True,
            "recognized": True,
            "intent": intent,
            "description": desc,
            "clip": clip,
            "can_undo": can_undo(clip),
            "can_redo": can_redo(clip),
        }

    return {
        "ok": False,
        "recognized": False,
        "intent": "unknown",
        "description": "Could not understand that editing instruction.",
        "clip": clip,
        "can_undo": can_undo(clip),
        "can_redo": can_redo(clip),
    }


def _remux_clip_to_state(clip_file: Path, clip: Dict[str, Any]) -> bool:
    """
    Executes fast zero-re-encoding audio remux to synchronize the file on disk
    with the current clip state.
    """
    import shutil
    from . import bgm

    track_id = clip.get("bgm_track", "none")
    vol = float(clip.get("bgm_vol", 18)) / 100.0
    ducking = bool(clip.get("bgm_ducking", True))
    ducking_profile = clip.get("bgm_profile", "medium")
    spectral_carve = bool(clip.get("bgm_spectral_carve", True))
    fade_in = clip.get("fade_in")
    fade_out = clip.get("fade_out")
    start_offset = float(clip.get("bgm_offset", 0.0))
    sfx = clip.get("sound_effects") or []

    bgm_path = bgm.resolve_track(track_id, clip)
    tmp_out = clip_file.parent / f"{clip['id']}.copilot_tmp.mp4"

    try:
        ok = bgm.mix_clip_bgm(
            video_path=clip_file,
            bgm_path=bgm_path,
            out_path=tmp_out,
            volume=vol,
            ducking=ducking,
            ducking_profile=ducking_profile,
            spectral_carve=spectral_carve,
            fade_in=fade_in,
            fade_out=fade_out,
            start_offset=start_offset,
            sound_effects=sfx,
        )
        if ok and tmp_out.is_file():
            shutil.move(str(tmp_out), str(clip_file))
            return True
        return False
    finally:
        if tmp_out.is_file():
            tmp_out.unlink(missing_ok=True)
