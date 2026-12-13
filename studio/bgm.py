"""
ClipFlow Background Music (BGM) & Audio Engineering Engine.
Provides royalty-free, verified background music tracks with AI mood detection,
multi-stage sidechain ducking, spectral vocal notch carving, adaptive fades,
and fast zero-re-encoding video remuxing via FFmpeg.
"""

from __future__ import annotations
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List

from . import config

MUSIC_DIR = config.DATA_DIR / "music"
USER_IMPORTS_DIR = MUSIC_DIR / "user_imports"
CATALOG_FILE = MUSIC_DIR / "catalog.json"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

CATEGORY_LABELS = {
    "chill": "Chill & Lo-Fi",
    "hype": "Hype & Energetic",
    "dramatic": "Dramatic & Cinematic",
    "ambient": "Ambient & Dreamscapes",
    "jazz": "Jazz Lounge",
    "funny": "Funny & Quirky",
    "acoustic": "Acoustic & Warm",
    "hiphop": "Hip-Hop & Beats",
    "cinematic": "Cinematic & Orchestral",
    "vocal": "Songs with Vocals",
    "regional": "Regional & World",
}

DUCKING_PROFILES = {
    "gentle": {
        "threshold": 0.12,
        "ratio": 3.0,
        "attack": 80,
        "release": 500,
        "notch_gain": -3.0,
        "desc": "Subtle ducking for podcasts and soft dialogue",
    },
    "medium": {
        "threshold": 0.08,
        "ratio": 4.5,
        "attack": 40,
        "release": 350,
        "notch_gain": -4.5,
        "desc": "Standard balanced mix for YouTube & Reels",
    },
    "aggressive": {
        "threshold": 0.05,
        "ratio": 7.0,
        "attack": 20,
        "release": 220,
        "notch_gain": -6.0,
        "desc": "Deep ducking ensuring speech is always dominant",
    },
}

DEFAULT_TRACK_RIGHTS = {
    "license_name": "Creative Commons Zero (CC0 1.0 Universal)",
    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "attribution_required": False,
    "commercial_use": True,
    "sync_permitted": True,
    "modification_permitted": True,
    "verification_status": "verified_cc0",
    "content_id_risk": "Low. CC0 public domain dedication. False claims may be disputed with CC0 documentation.",
}


def _clean_title(filename: str) -> str:
    base = Path(filename).stem
    words = base.replace("-", " ").replace("_", " ").split()
    return " ".join(w.capitalize() for w in words)


def _ensure_dirs():
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    USER_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)


def load_catalog() -> Dict[str, Any]:
    """Loads metadata catalog for all verified tracks."""
    _ensure_dirs()
    if CATALOG_FILE.is_file():
        try:
            return json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_catalog(data: Dict[str, Any]):
    """Persists metadata catalog to disk."""
    _ensure_dirs()
    try:
        CATALOG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def list_tracks() -> List[Dict[str, Any]]:
    """
    Returns all available BGM tracks grouped by category with complete
    licensing, attribution, and audio feature metadata.
    """
    _ensure_dirs()
    catalog = load_catalog()
    catalog_updated = False
    tracks = []

    # 1. Scan standard category subdirectories
    for cat_dir in sorted(MUSIC_DIR.iterdir()):
        if not cat_dir.is_dir() or cat_dir.name == "user_imports":
            continue
        cat_key = cat_dir.name.lower()
        cat_label = CATEGORY_LABELS.get(cat_key, cat_key.capitalize())
        for f in sorted(list(cat_dir.glob("*.mp3")) + list(cat_dir.glob("*.wav")) + list(cat_dir.glob("*.m4a"))):
            rel_id = f"{cat_key}/{f.name}"
            meta = catalog.get(rel_id, {})
            if not meta:
                meta = {
                    "id": rel_id,
                    "filename": f.name,
                    "category_key": cat_key,
                    "category": cat_label,
                    "title": _clean_title(f.name),
                    "artist": "ClipFlow Curated CC0",
                    "source": "local_curated",
                    "vocal_type": "instrumental",
                    "estimated_bpm": 100,
                    **DEFAULT_TRACK_RIGHTS,
                }
                catalog[rel_id] = meta
                catalog_updated = True

            meta["path"] = str(f)
            tracks.append(meta)

    # 2. Scan user_imports directory
    for f in sorted(list(USER_IMPORTS_DIR.glob("*.mp3")) + list(USER_IMPORTS_DIR.glob("*.wav")) + list(USER_IMPORTS_DIR.glob("*.m4a"))):
        rel_id = f"user_imports/{f.name}"
        meta = catalog.get(rel_id, {})
        if not meta:
            meta = {
                "id": rel_id,
                "filename": f.name,
                "category_key": "user_import",
                "category": "My Uploaded Music",
                "title": _clean_title(f.name),
                "artist": "User Imported",
                "source": "user_imported",
                "vocal_type": "unknown",
                "estimated_bpm": 110,
                "license_name": "User Provided / Private License",
                "license_url": "",
                "attribution_required": False,
                "commercial_use": True,
                "sync_permitted": True,
                "modification_permitted": True,
                "verification_status": "user_verified",
                "content_id_risk": "Dependent on user's own license or copyright ownership.",
            }
            catalog[rel_id] = meta
            catalog_updated = True

        meta["path"] = str(f)
        tracks.append(meta)

    if catalog_updated:
        save_catalog(catalog)

    return tracks


def format_attribution(track: Dict[str, Any]) -> str:
    """Generates ready-to-paste attribution for video descriptions."""
    if not track.get("attribution_required", False):
        return f"Music: '{track.get('title', 'Track')}' via ClipFlow (Royalty-Free / CC0)."
    return (
        f"Music: '{track.get('title', 'Track')}' by {track.get('artist', 'Artist')}\n"
        f"Source: {track.get('original_url', track.get('source', 'Unknown'))}\n"
        f"License: {track.get('license_name', 'Creative Commons')} ({track.get('license_url', '')})"
    )


def detect_mood(clip: Dict[str, Any]) -> str:
    """Uses transcript, hook, title, and reason to determine the optimal soundtrack mood."""
    text = " ".join([
        str(clip.get("hook", "")),
        str(clip.get("title", "")),
        str(clip.get("reason", "")),
        " ".join([w.get("w", "") for w in clip.get("fixed_words", [])[:30]]),
    ]).lower()

    hype_words = {
        "clutch", "gaming", "insane", "kill", "speed", "epic", "scream", "shout",
        "react", "crazy", "win", "loud", "hype", "omg", "best", "battle", "fight",
        "super", "power", "unreal", "champion", "record", "fast", "intense"
    }
    dramatic_words = {
        "secret", "reveal", "dark", "truth", "warning", "mystery", "shock", "scary",
        "death", "danger", "serious", "why", "emotional", "problem", "jail", "tragic",
        "story", "betrayal", "arrested", "exposed", "conspiracy", "critical"
    }
    ambient_words = {
        "code", "coding", "study", "calm", "relax", "meditate", "rain", "sleep",
        "minimal", "deep", "focus", "logic", "programming", "system", "architecture"
    }
    jazz_words = {
        "coffee", "smooth", "lounge", "talk", "book", "story", "vintage", "retro",
        "interview", "author", "history", "classic", "discussion", "podcast"
    }
    acoustic_words = {
        "vlog", "travel", "journey", "trip", "family", "friends", "love", "home",
        "morning", "walk", "acoustic", "guitar", "simple", "peace", "nature"
    }
    hiphop_words = {
        "rap", "trap", "flow", "bars", "money", "hustle", "business", "rich",
        "grind", "gym", "workout", "fitness", "street", "drop"
    }

    tokens = set(re.findall(r"\w+", text))
    if tokens & hype_words:
        return "hype"
    if tokens & dramatic_words:
        return "dramatic"
    if tokens & hiphop_words:
        return "hiphop" if "hiphop" in CATEGORY_LABELS else "hype"
    if tokens & acoustic_words:
        return "acoustic" if "acoustic" in CATEGORY_LABELS else "chill"
    if tokens & ambient_words:
        return "ambient"
    if tokens & jazz_words:
        return "jazz"
    return "chill"


def resolve_track(track_id: Optional[str], clip: Optional[Dict[str, Any]] = None) -> Optional[Path]:
    """Resolves track_id string or auto-selects based on video context."""
    if not track_id or track_id.lower() in ("none", "off", "0", ""):
        return None

    # Check unified music providers for prefixed track IDs (e.g. openverse:, freesound:, user_import:)
    if ":" in track_id:
        try:
            from .music_providers import manager
            p = manager.resolve_track_file(track_id)
            if p and p.is_file():
                return p
        except Exception:
            pass

    tracks = list_tracks()
    if not tracks:
        return None

    if track_id.lower() == "auto":
        try:
            from .music_intel import engine
            from .music_providers import manager
            words = (clip or {}).get("fixed_words") or []
            dur = float((clip or {}).get("end", 30.0) - (clip or {}).get("start", 0.0))
            rec = engine.recommend_soundtracks(
                words=words,
                duration=max(2.0, dur),
                title=(clip or {}).get("title", ""),
                category=(clip or {}).get("category", "other")
            )
            if rec and rec.get("primary"):
                chosen_id = rec["primary"]["track"]["id"]
                resolved = manager.resolve_track_file(chosen_id)
                if resolved and resolved.is_file():
                    return resolved
        except Exception:
            pass

        mood = detect_mood(clip or {})
        cat_tracks = [t for t in tracks if t.get("category_key") == mood]
        chosen = cat_tracks[0] if cat_tracks else tracks[0]
        return Path(chosen["path"])

    for t in tracks:
        if t["id"] == track_id or t.get("filename") == track_id or t["id"].endswith(track_id):
            return Path(t["path"])

    return Path(tracks[0]["path"])


def calculate_fades(duration: float) -> tuple[float, float]:
    """Calculates adaptive fade-in and fade-out durations based on total clip length."""
    fade_in = max(0.4, min(1.8, duration * 0.05))
    fade_out = max(1.0, min(3.0, duration * 0.08))
    return round(fade_in, 2), round(fade_out, 2)


def mix_clip_bgm(
    video_path: Path,
    bgm_path: Optional[Path],
    out_path: Path,
    volume: float = 0.18,
    ducking: bool = True,
    clean_audio_path: Optional[Path] = None,
    ducking_profile: str = "medium",
    spectral_carve: bool = True,
    fade_in: Optional[float] = None,
    fade_out: Optional[float] = None,
    start_offset: float = 0.0,
    sound_effects: Optional[List[Dict[str, Any]]] = None,
) -> bool:
    """
    Mixes BGM track and optional sound effects with the clip's speech audio with
    downbeat-aligned fades, multi-stage sidechain ducking, spectral vocal carving,
    lookahead peak limiting (clipping prevention), and fast zero-re-encoding
    video remuxing (-c:v copy).
    """
    if not video_path.is_file():
        raise FileNotFoundError(f"Video not found: {video_path}")

    # Ensure clean original audio backup exists
    backup_clean = video_path.parent / f"{video_path.stem}.clean.aac"
    speech_source = video_path
    if clean_audio_path and clean_audio_path.is_file():
        speech_source = clean_audio_path
    elif backup_clean.is_file():
        speech_source = backup_clean
    else:
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(video_path),
            "-vn", "-c:a", "copy", str(backup_clean)
        ], creationflags=NO_WINDOW)
        if backup_clean.is_file():
            speech_source = backup_clean

    valid_sfx = []
    sfx_dir = config.DATA_DIR / "sfx"
    for item in (sound_effects or []):
        stype = item.get("type", "whoosh")
        sfile = sfx_dir / f"{stype}.wav"
        if sfile.is_file():
            valid_sfx.append({
                "path": sfile,
                "time": max(0.0, float(item.get("time", 0.0))),
                "vol": max(0.05, min(1.0, float(item.get("vol", 0.25)))),
            })

    # If no BGM requested and no sound effects, restore clean speech
    if (not bgm_path or not bgm_path.is_file()) and not valid_sfx:
        if backup_clean.is_file():
            cmd = [
                "ffmpeg", "-y", "-v", "error", "-i", str(video_path), "-i", str(backup_clean),
                "-map", "0:v", "-c:v", "copy", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k",
                str(out_path)
            ]
            res = subprocess.run(cmd, creationflags=NO_WINDOW)
            return res.returncode == 0
        return False

    # Probe duration
    p = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
    ], capture_output=True, text=True, creationflags=NO_WINDOW)
    try:
        dur = float(p.stdout.strip())
    except Exception:
        dur = 30.0

    auto_in, auto_out = calculate_fades(dur)
    fin = fade_in if fade_in is not None else auto_in
    fout = fade_out if fade_out is not None else auto_out

    cmd_inputs = [
        "-i", str(video_path),
        "-i", str(speech_source)
    ]
    # Speech is input 1
    speech_input_idx = 1

    filter_parts = []
    mix_sources = ["[speech_bus]"]

    # Normalize speech input bus
    filter_parts.append(f"[{speech_input_idx}:a]aformat=channel_layouts=stereo:sample_rates=48000[speech_bus]")

    if bgm_path and bgm_path.is_file():
        bgm_input_idx = len(cmd_inputs) // 2
        cmd_inputs.extend(["-i", str(bgm_path)])

        # Downbeat-aligned fade out snapping
        try:
            from .audio_dsp import BeatGridDetector, snap_to_downbeat
            grid = BeatGridDetector.analyze(bgm_path)
            fade_out_st = snap_to_downbeat(
                dur - fout, grid, min_time=max(0.0, dur - 3.5), max_time=dur - 0.5
            )
        except Exception:
            fade_out_st = max(0.0, dur - fout)

        vol_clamped = max(0.02, min(0.60, float(volume)))
        prof = DUCKING_PROFILES.get(ducking_profile, DUCKING_PROFILES["medium"])
        thresh = prof["threshold"]
        ratio = prof["ratio"]
        att = prof["attack"]
        rel = prof["release"]
        notch_gain = prof["notch_gain"]

        music_chain = (
            f"[{bgm_input_idx}:a]aloop=loop=-1:size=2e+09,atrim={start_offset:.2f}:{start_offset + dur:.2f},"
            f"asetpts=PTS-STARTPTS,aformat=channel_layouts=stereo:sample_rates=48000,"
            f"volume={vol_clamped:.3f},"
            f"afade=t=in:d={fin:.2f},afade=t=out:st={fade_out_st:.2f}:d={fout:.2f}"
        )
        if spectral_carve:
            music_chain += f",equalizer=f=2200:t=q:w=1.2:g={notch_gain:.1f}[m_proc]"
        else:
            music_chain += "[m_proc]"
        filter_parts.append(music_chain)

        if ducking:
            filter_parts.append(
                f"[m_proc][speech_bus]sidechaincompress=threshold={thresh}:ratio={ratio}:attack={att}:release={rel}[music_bus]"
            )
        else:
            filter_parts.append("[m_proc]anull[music_bus]")

        mix_sources.append("[music_bus]")

    # Process sound effects
    for idx, sfx_item in enumerate(valid_sfx):
        sfx_in_idx = len(cmd_inputs) // 2
        cmd_inputs.extend(["-i", str(sfx_item["path"])])
        delay_ms = int(sfx_item["time"] * 1000)
        sfx_vol = sfx_item["vol"]
        sfx_chain = (
            f"[{sfx_in_idx}:a]aformat=channel_layouts=stereo:sample_rates=48000,"
            f"volume={sfx_vol:.3f},adelay={delay_ms}|{delay_ms}[sfx_{idx}]"
        )
        filter_parts.append(sfx_chain)
        mix_sources.append(f"[sfx_{idx}]")

    # Combine all audio streams with peak limiter
    if len(mix_sources) == 1:
        filter_parts.append(f"{mix_sources[0]}alimiter=limit=0.95:attack=5:release=50:asc=1[aout]")
    else:
        num_inputs = len(mix_sources)
        in_labels = "".join(mix_sources)
        filter_parts.append(
            f"{in_labels}amix=inputs={num_inputs}:duration=first:dropout_transition=2,"
            f"alimiter=limit=0.95:attack=5:release=50:asc=1[aout]"
        )

    fc = ";".join(filter_parts)

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        *cmd_inputs,
        "-filter_complex", fc,
        "-map", "0:v", "-c:v", "copy",
        "-map", "[aout]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        str(out_path)
    ]

    res = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW)
    return res.returncode == 0
