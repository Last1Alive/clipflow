"""
ClipFlow Autonomous Video Understanding & AI Music Matching Engine.
Performs multi-modal video content profiling, sentiment/narrative arc analysis,
speech velocity & density calculation, and explainable multi-track soundtrack ranking.
"""

from __future__ import annotations
import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from . import roman
from .music_providers import manager, CATEGORY_LABELS

# Transliterated Hindi / Hinglish indicator tokens
HINDI_TOKENS = {
    "kya", "nahi", "nahin", "hai", "hain", "hum", "tum", "aap", "yeh", "woh",
    "bhai", "sach", "zindagi", "dost", "pyar", "kaise", "baat", "dekho", "suno",
    "matlab", "shuru", "khatam", "accha", "bahut", "yaar", "paisa", "desh", "bharat"
}

# Thematic emotion lexicons
LEXICON_EMOTIONAL = {
    "sad", "crying", "lost", "heart", "tears", "remember", "pain", "miss",
    "mother", "father", "died", "grief", "broken", "lonely", "hope", "struggle",
    "sacrifice", "emotional", "tragic", "goodbye", "memory", "family"
}

LEXICON_HYPE = {
    "win", "clutch", "gaming", "kill", "speed", "epic", "insane", "crazy",
    "champion", "record", "fast", "hype", "omg", "best", "battle", "fight",
    "power", "unreal", "super", "dominate", "score", "victory", "monster"
}

LEXICON_CINEMATIC = {
    "secret", "reveal", "dark", "truth", "warning", "mystery", "shock", "scary",
    "danger", "serious", "conspiracy", "exposed", "critical", "history", "future",
    "universe", "planet", "space", "deep", "world", "legend", "ancient"
}

LEXICON_EDUCATIONAL = {
    "code", "coding", "software", "system", "architecture", "study", "learn",
    "science", "math", "analysis", "tutorial", "step", "how", "guide", "concept",
    "logic", "reason", "data", "result", "process", "framework"
}

LEXICON_TRAVEL = {
    "travel", "trip", "journey", "explore", "city", "mountains", "beach", "nature",
    "morning", "walk", "vlog", "flight", "adventure", "beautiful", "view", "peace",
    "wander", "river", "road", "cozy", "sunset"
}


@dataclass
class VideoContentProfile:
    """Rich semantic and acoustic profile of a video clip."""
    duration: float
    total_words: int
    wpm: float
    speech_duty_cycle: float          # Percentage of time someone is speaking (0.0 to 1.0)
    pause_count: int                  # Pauses > 0.6 seconds
    language: str                     # "en", "hi", "other"
    sentiment_valence: float          # -1.0 (very negative) to +1.0 (very positive)
    sentiment_arousal: float          # 0.0 (calm) to 1.0 (intense)
    narrative_arc: str                # "building", "high_action", "emotional_reflective", "steady_talk"
    content_type: str                 # "emotional_story", "gaming_action", "cinematic_narrative", "educational_talk", "travel_vlog", "general"
    climax_timestamp: float
    target_bpm_range: Tuple[int, int]
    preferred_vocal_mode: str         # "instrumental", "vocal_song", "ambient_silence"
    acoustic_cues: List[str] = field(default_factory=list)


def analyze_video_content(
    words: List[Dict[str, Any]],
    db_per_sec: Optional[List[float]] = None,
    duration: float = 30.0,
    title: str = "",
    category: str = "other",
) -> VideoContentProfile:
    """
    Examines transcript words, timestamps, audio loudness curves, and title to
    construct an explainable content profile for autonomous soundtrack selection.
    """
    dur = max(2.0, float(duration))
    word_count = len(words)

    # 1. Speech Cadence & Density Metrics
    wpm = round((word_count / dur) * 60.0, 1) if dur > 0 else 120.0

    # Calculate speech duty cycle and pause count
    spoken_sec = 0.0
    pauses = 0
    climax_ts = dur * 0.75

    sorted_words = sorted([w for w in words if "s" in w and "e" in w], key=lambda x: x["s"])
    for i, w in enumerate(sorted_words):
        word_dur = max(0.05, min(2.0, w["e"] - w["s"]))
        spoken_sec += word_dur
        if i + 1 < len(sorted_words):
            gap = sorted_words[i + 1]["s"] - w["e"]
            if gap >= 0.6:
                pauses += 1

    speech_duty_cycle = round(min(1.0, max(0.05, spoken_sec / dur)), 2)

    # 2. Loudness Peaks & Climax Detection
    if db_per_sec and len(db_per_sec) > 3:
        try:
            max_sec = int(np_argmax(db_per_sec))
            climax_ts = float(max_sec)
        except Exception:
            climax_ts = dur * 0.75

    # 3. Language & Script Intelligence
    all_text = " ".join([str(w.get("w", "")) for w in words] + [title]).lower()
    raw_tokens = set(re.findall(r"\w+", all_text))

    has_devanagari = any(roman.has_hindi(str(w.get("w", ""))) for w in words) or roman.has_hindi(title)
    hindi_token_count = len(raw_tokens & HINDI_TOKENS)
    is_hindi = has_devanagari or (hindi_token_count >= 2)
    detected_lang = "hi" if is_hindi else "en"

    # 4. Semantic Emotion & Narrative Classification
    emotional_hits = len(raw_tokens & LEXICON_EMOTIONAL)
    hype_hits = len(raw_tokens & LEXICON_HYPE)
    cinematic_hits = len(raw_tokens & LEXICON_CINEMATIC)
    educational_hits = len(raw_tokens & LEXICON_EDUCATIONAL)
    travel_hits = len(raw_tokens & LEXICON_TRAVEL)

    cues = []
    if category in ("hype", "clutch", "rage") or hype_hits >= 2 or wpm > 165:
        content_type = "gaming_action"
        narrative_arc = "high_action"
        valence = 0.4
        arousal = 0.85
        target_bpm = (120, 160)
        vocal_mode = "instrumental"
        cues.append("High speech velocity and action keywords")
    elif educational_hits >= 2:
        content_type = "educational_talk"
        narrative_arc = "steady_talk"
        valence = 0.2
        arousal = 0.35
        target_bpm = (75, 105)
        vocal_mode = "instrumental"
        cues.append("Continuous instructional dialogue")
    elif category in ("story",) or emotional_hits >= 2:
        content_type = "emotional_story"
        narrative_arc = "emotional_reflective"
        valence = -0.3
        arousal = 0.45
        target_bpm = (68, 95)
        vocal_mode = "vocal_song" if speech_duty_cycle < 0.70 else "instrumental"
        cues.append("Emotional keywords with expressive narrative pauses")
    elif cinematic_hits >= 2 or category == "shock":
        content_type = "cinematic_narrative"
        narrative_arc = "building"
        valence = 0.1
        arousal = 0.70
        target_bpm = (85, 115)
        vocal_mode = "instrumental"
        cues.append("Dramatic/suspenseful thematic markers")
    elif educational_hits >= 2:
        content_type = "educational_talk"
        narrative_arc = "steady_talk"
        valence = 0.2
        arousal = 0.35
        target_bpm = (75, 105)
        vocal_mode = "instrumental"
        cues.append("Continuous instructional dialogue")
    elif travel_hits >= 2:
        content_type = "travel_vlog"
        narrative_arc = "building"
        valence = 0.7
        arousal = 0.55
        target_bpm = (90, 125)
        vocal_mode = "vocal_song"
        cues.append("Aesthetic vlog atmosphere")
    else:
        content_type = "general"
        narrative_arc = "steady_talk"
        valence = 0.0
        arousal = 0.50
        target_bpm = (80, 120)
        vocal_mode = "instrumental" if speech_duty_cycle > 0.80 else "vocal_song"

    # If dialogue is ultra-dense (>88% duty cycle), enforce instrumental/minimal
    if speech_duty_cycle > 0.88:
        vocal_mode = "instrumental"
        cues.append("Dense dialogue (>88%) - lyrics suppressed to protect intelligibility")

    return VideoContentProfile(
        duration=dur,
        total_words=word_count,
        wpm=wpm,
        speech_duty_cycle=speech_duty_cycle,
        pause_count=pauses,
        language=detected_lang,
        sentiment_valence=valence,
        sentiment_arousal=arousal,
        narrative_arc=narrative_arc,
        content_type=content_type,
        climax_timestamp=round(climax_ts, 2),
        target_bpm_range=target_bpm,
        preferred_vocal_mode=vocal_mode,
        acoustic_cues=cues,
    )


def np_argmax(arr: List[float]) -> int:
    """Finds index of maximum element without requiring numpy."""
    best_i, best_val = 0, arr[0]
    for i, v in enumerate(arr):
        if v > best_val:
            best_i, best_val = i, v
    return best_i


# ==============================================================================
# Multi-Dimensional Compatibility Scorer
# ==============================================================================

class MusicCompatibilityScorer:
    """
    Ranks soundtrack candidates against a video content profile using
    an explainable 5-factor scoring model.
    """

    @classmethod
    def score_track(cls, track: Dict[str, Any], profile: VideoContentProfile) -> Tuple[float, str, Dict[str, float]]:
        """
        Returns:
            total_score: float in [0.0, 100.0]
            justification: Human-readable explanation of the score
            breakdown: Detailed sub-scores
        """
        reasons = []

        # 1. Mood & Thematic Fit (Max 30)
        track_cat = track.get("category_key", "chill")
        mood_score = 15.0

        if profile.content_type == "gaming_action":
            if track_cat in ("hype", "hiphop"):
                mood_score = 30.0
                reasons.append("High-energy beat drives gaming/action pacing")
            elif track_cat in ("dramatic", "cinematic"):
                mood_score = 22.0
            else:
                mood_score = 8.0
        elif profile.content_type == "emotional_story":
            if track_cat in ("dramatic", "acoustic", "chill"):
                mood_score = 30.0
                reasons.append("Reflective harmony aligns with narrative emotion")
            elif track_cat == "ambient":
                mood_score = 24.0
            else:
                mood_score = 10.0
        elif profile.content_type == "cinematic_narrative":
            if track_cat in ("dramatic", "cinematic"):
                mood_score = 30.0
                reasons.append("Orchestral tension amplifies dramatic reveals")
            elif track_cat in ("ambient", "chill"):
                mood_score = 22.0
            else:
                mood_score = 10.0
        elif profile.content_type == "educational_talk":
            if track_cat in ("chill", "ambient"):
                mood_score = 30.0
                reasons.append("Subtle unobtrusive bed maintains focus on dialogue")
            elif track_cat in ("jazz", "acoustic"):
                mood_score = 24.0
            else:
                mood_score = 8.0
        elif profile.content_type == "travel_vlog":
            if track_cat in ("acoustic", "chill", "jazz"):
                mood_score = 30.0
                reasons.append("Warm acoustic melody enhances travel lifestyle tone")
            else:
                mood_score = 18.0
        else:
            mood_score = 22.0
            reasons.append("Versatile groove complements general narrative")

        # 2. Tempo & Cadence Match (Max 25)
        track_bpm = int(track.get("estimated_bpm") or 100)
        min_bpm, max_bpm = profile.target_bpm_range
        tempo_score = 20.0

        if min_bpm <= track_bpm <= max_bpm:
            tempo_score = 25.0
            reasons.append(f"Tempo ({track_bpm} BPM) directly syncs with speech rate ({profile.wpm} WPM)")
        else:
            diff = min(abs(track_bpm - min_bpm), abs(track_bpm - max_bpm))
            penalty = min(15.0, diff * 0.4)
            tempo_score = max(5.0, 25.0 - penalty)
            if diff > 30:
                reasons.append(f"Tempo ({track_bpm} BPM) slightly diverges from ideal target ({min_bpm}-{max_bpm} BPM)")

        # 3. Vocal Density & Dialogue Interference (Max 20)
        track_vocal = str(track.get("vocal_type", "instrumental")).lower()
        vocal_score = 15.0

        if profile.speech_duty_cycle > 0.80:
            if track_vocal == "instrumental":
                vocal_score = 20.0
                reasons.append("Instrumental structure guarantees zero lyrical collision with continuous dialogue")
            else:
                vocal_score = 6.0
                reasons.append("Vocal song penalized due to high dialogue density")
        else:
            # Low to moderate dialogue density: vocal songs can fit well
            if profile.preferred_vocal_mode == "vocal_song" and track_vocal in ("vocal", "lyrics"):
                vocal_score = 20.0
                reasons.append("Vocal song complements storytelling pauses")
            else:
                vocal_score = 16.0

        # 4. Language & Cultural Context (Max 15)
        lang_score = 10.0
        track_title = str(track.get("title", "")).lower()

        if profile.language == "hi":
            # For Hindi video: boost regional/acoustic/flute/sitar or neutral instrumental
            if track_cat in ("regional", "acoustic") or any(w in track_title for w in ("indian", "desh", "tabla", "sitar", "flute", "hindi")):
                lang_score = 15.0
                reasons.append("Cultural and regional acoustic alignment with Hindi dialogue")
            elif track_cat in ("chill", "ambient"):
                lang_score = 13.0
            else:
                lang_score = 8.0
        else:
            lang_score = 13.0

        # 5. Rights & Verification Bonus (Max 10)
        ver_status = track.get("verification_status", "verified_cc0")
        rights_score = 10.0 if "verified" in ver_status else 5.0

        total = round(mood_score + tempo_score + vocal_score + lang_score + rights_score, 1)
        total_clamped = max(0.0, min(100.0, total))

        justification = "; ".join(reasons)
        breakdown = {
            "mood": mood_score,
            "tempo": tempo_score,
            "vocal_density": vocal_score,
            "language": lang_score,
            "rights": rights_score,
            "total": total_clamped,
        }
        return total_clamped, justification, breakdown


# ==============================================================================
# Narrative-Aware Soundtrack Arranger
# ==============================================================================

class SoundtrackArranger:
    """Computes dynamic arrangement specifications for synchronizing music to a video clip."""

    @classmethod
    def arrange(cls, track: Dict[str, Any], profile: VideoContentProfile) -> Dict[str, Any]:
        """
        Determines start offset, ducking depth, adaptive fades, and volume scaling.
        """
        dur = profile.duration

        # 1. Section Selection from Long Songs
        # If song is long (>60s) and video is short (<30s), avoid boring intro and jump to the main hook/drop
        track_dur = float(track.get("duration") or 180.0)
        start_offset = 0.0

        if track_dur >= 60.0 and dur <= 45.0:
            if profile.content_type == "gaming_action":
                start_offset = 16.0    # Typical 8-bar drop point
            elif profile.content_type == "emotional_story":
                start_offset = 8.0     # Warmer harmonic section
            else:
                start_offset = 0.0

        # 2. Dynamic Volume & Ducking Configuration
        if profile.speech_duty_cycle > 0.80 or profile.content_type == "gaming_action":
            # Continuous speech or high-intensity gaming: lower volume and aggressive ducking
            base_vol = 0.14
            duck_prof = "aggressive"
        elif profile.speech_duty_cycle > 0.50:
            base_vol = 0.18
            duck_prof = "medium"
        else:
            # Lots of b-roll / pauses: allow music to be present and rich
            base_vol = 0.24
            duck_prof = "gentle"

        # 3. Adaptive Fades
        # Fade in faster for high-action hooks; gentle fade for stories
        if profile.content_type == "gaming_action":
            fade_in = 0.4
        elif profile.content_type == "emotional_story":
            fade_in = 1.2
        else:
            fade_in = max(0.4, min(1.5, dur * 0.04))

        fade_out = max(1.2, min(2.8, dur * 0.07))

        return {
            "track_id": track["id"],
            "title": track.get("title", "Track"),
            "artist": track.get("artist", "Artist"),
            "provider": track.get("provider", "local"),
            "license_name": track.get("license_name", "Creative Commons"),
            "track_start_offset": round(start_offset, 2),
            "volume": base_vol,
            "volume_percent": int(round(base_vol * 100)),
            "ducking": True,
            "ducking_profile": duck_prof,
            "spectral_carve": True,
            "fade_in": round(fade_in, 2),
            "fade_out": round(fade_out, 2),
            "duration": dur,
        }


# ==============================================================================
# Autonomous Music Engine (High-Level Coordinator)
# ==============================================================================

class AutonomousMusicEngine:
    """Coordinates video understanding, candidate search, ranking, and arrangement."""

    def recommend_soundtracks(
        self,
        words: List[Dict[str, Any]],
        db_per_sec: Optional[List[float]] = None,
        duration: float = 30.0,
        title: str = "",
        category: str = "other",
        limit: int = 3,
    ) -> Dict[str, Any]:
        """
        Produces top primary soundtrack recommendation + ranked alternatives
        with explainable scoring.
        """
        # 1. Analyze video content
        profile = analyze_video_content(words, db_per_sec, duration, title, category)

        # 2. Gather candidates from UnifiedMusicManager across categories
        query_map = {
            "gaming_action": "hype",
            "emotional_story": "dramatic",
            "cinematic_narrative": "cinematic",
            "educational_talk": "ambient",
            "travel_vlog": "acoustic",
            "general": "chill",
        }
        primary_cat = query_map.get(profile.content_type, "chill")

        candidates = manager.search_all(
            query=primary_cat if profile.language == "en" else "acoustic",
            category=primary_cat,
            vocal_type=profile.preferred_vocal_mode,
            commercial_only=True,
            limit=12,
        )

        # Also pull general local tracks to ensure diverse candidates
        if len(candidates) < 8:
            candidates.extend(manager.providers["local"].search(limit=8))

        # Deduplicate candidates by ID
        seen = set()
        unique_candidates = []
        for c in candidates:
            if c["id"] not in seen:
                seen.add(c["id"])
                unique_candidates.append(c)

        # 3. Score and rank candidates
        scored_tracks = []
        for t in unique_candidates:
            score, reason, breakdown = MusicCompatibilityScorer.score_track(t, profile)
            arrangement = SoundtrackArranger.arrange(t, profile)
            scored_tracks.append({
                "track": t,
                "score": score,
                "reason": reason,
                "breakdown": breakdown,
                "arrangement": arrangement,
            })

        # Sort descending by score
        scored_tracks.sort(key=lambda x: -x["score"])

        top = scored_tracks[0] if scored_tracks else None
        alts = scored_tracks[1:limit] if len(scored_tracks) > 1 else []

        return {
            "profile": {
                "content_type": profile.content_type,
                "narrative_arc": profile.narrative_arc,
                "speech_density": f"{int(profile.speech_duty_cycle * 100)}%",
                "speech_wpm": profile.wpm,
                "language": profile.language,
                "target_bpm": f"{profile.target_bpm_range[0]}-{profile.target_bpm_range[1]}",
                "preferred_vocal_mode": profile.preferred_vocal_mode,
                "acoustic_cues": profile.acoustic_cues,
            },
            "primary": top,
            "alternatives": alts,
        }


# Singleton engine instance
engine = AutonomousMusicEngine()
