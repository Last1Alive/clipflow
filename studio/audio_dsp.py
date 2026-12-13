"""
ClipFlow Professional Audio Engineering & Soundtrack Synchronization Engine.
Provides beat & downbeat grid detection, musical phrase analysis, downbeat-aligned
fades, lookahead peak limiting (clipping prevention), and broadcast-standard mixing.
"""

from __future__ import annotations
import json
import logging
import math
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

log = logging.getLogger("clipflow.audio_dsp")
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


@dataclass
class BeatGrid:
    """Precise musical timing structure of an audio track."""
    bpm: int
    beat_duration: float
    bar_duration: float
    downbeat_offset: float
    downbeats: List[float] = field(default_factory=list)


class BeatGridDetector:
    """Analyzes audio energy onsets to extract tempo, beats, downbeats, and bar boundaries."""

    @classmethod
    def analyze(cls, audio_path: Path, max_sec: int = 30) -> BeatGrid:
        """Extracts beat grid using soundfile and numpy envelope autocorrelation."""
        try:
            import soundfile as sf
            import numpy as np

            data, sr = sf.read(str(audio_path), frames=int(22050 * max_sec))
            if data.ndim > 1:
                data = data.mean(axis=1)

            hop = 512
            num_blocks = len(data) // hop
            if num_blocks < 20:
                return cls._default_grid()

            blocks = np.abs(data[:num_blocks * hop]).reshape(num_blocks, hop)
            env = blocks.mean(axis=1)
            diff = np.maximum(0, np.diff(env))
            corr = np.correlate(diff, diff, mode="full")
            corr = corr[len(corr) // 2:]

            fps = sr / hop
            min_lag = max(1, int(fps * 60 / 180))
            max_lag = min(len(corr) - 1, int(fps * 60 / 60))
            if max_lag <= min_lag:
                return cls._default_grid()

            lag = min_lag + int(np.argmax(corr[min_lag:max_lag]))
            raw_bpm = (fps * 60) / lag
            while raw_bpm > 145:
                raw_bpm /= 2.0
            while raw_bpm < 70:
                raw_bpm *= 2.0
            bpm = int(round(raw_bpm))

            beat_dur = round(60.0 / bpm, 3)
            bar_dur = round(beat_dur * 4.0, 3)

            # Phase detection: find the dominant downbeat within the first bar
            bar_frames = max(1, int(bar_dur * fps))
            folded = np.zeros(bar_frames)
            for i in range(0, len(diff) - bar_frames, bar_frames):
                folded += diff[i:i + bar_frames]
            best_phase_frame = int(np.argmax(folded))
            offset = round(best_phase_frame / fps, 3)

            # Generate downbeat sequence for up to 300 seconds
            downbeats = [round(offset + (i * bar_dur), 3) for i in range(int(300 / bar_dur) + 1)]

            return BeatGrid(
                bpm=bpm,
                beat_duration=beat_dur,
                bar_duration=bar_dur,
                downbeat_offset=offset,
                downbeats=downbeats,
            )
        except Exception as e:
            log.warning(f"Beat detection failed for {audio_path.name}: {e}")
            return cls._default_grid()

    @classmethod
    def _default_grid(cls) -> BeatGrid:
        bpm = 100
        beat_dur = 0.60
        bar_dur = 2.40
        return BeatGrid(
            bpm=bpm,
            beat_duration=beat_dur,
            bar_duration=bar_dur,
            downbeat_offset=0.0,
            downbeats=[round(i * bar_dur, 3) for i in range(120)],
        )


def snap_to_downbeat(
    target_time: float,
    beat_grid: BeatGrid,
    min_time: float = 0.0,
    max_time: float = 300.0,
) -> float:
    """Snaps a target time (e.g. fade start or clip end) to the closest musical bar downbeat."""
    if not beat_grid.downbeats:
        return target_time

    # Find closest downbeat within allowed bounds
    candidates = [db for db in beat_grid.downbeats if min_time <= db <= max_time]
    if not candidates:
        return target_time

    best_db = min(candidates, key=lambda x: abs(x - target_time))
    return round(best_db, 2)


class MusicalSectionFinder:
    """Identifies the optimal entry section (intro, drop/chorus, or theme) of a song."""

    @classmethod
    def find_entry_point(cls, audio_path: Path, clip_duration: float, content_type: str = "general") -> float:
        """
        Calculates optimal start offset in seconds.
        For short fast clips, skips dull intros to land on the primary hook/drop.
        """
        try:
            import soundfile as sf
            import numpy as np

            # Probe up to 90s of the song in 2-second windows
            data, sr = sf.read(str(audio_path), frames=int(22050 * 90))
            if data.ndim > 1:
                data = data.mean(axis=1)

            window_size = sr * 2
            num_windows = len(data) // window_size
            if num_windows < 4:
                return 0.0

            # Calculate RMS energy per 2-second block
            energies = []
            for i in range(num_windows):
                block = data[i * window_size:(i + 1) * window_size]
                rms = float(np.sqrt(np.mean(block**2)))
                energies.append(rms)

            peak_window = int(np.argmax(energies))
            peak_time = peak_window * 2.0

            if clip_duration <= 35.0:
                if content_type in ("gaming_action", "hype"):
                    # Jump directly to peak drop (or near 16s if peak is early)
                    return max(0.0, min(peak_time, 24.0))
                elif content_type in ("cinematic_narrative", "emotional_story"):
                    # Warm section before the peak
                    return max(0.0, min(peak_time - 6.0, 16.0))
            return 0.0
        except Exception:
            return 0.0


class ProfessionalAudioMixer:
    """Executes high-fidelity audio mixing, ducking, spectral carving, and peak limiting."""

    @classmethod
    def render_mix(
        cls,
        video_path: Path,
        speech_path: Path,
        bgm_path: Optional[Path],
        out_path: Path,
        duration: float,
        volume: float = 0.18,
        ducking_profile: str = "medium",
        spectral_carve: bool = True,
        start_offset: float = 0.0,
        fade_in: float = 0.8,
        fade_out: float = 1.5,
        fade_out_start: Optional[float] = None,
        sfx_path: Optional[Path] = None,
    ) -> bool:
        """
        Renders master audio mix using FFmpeg filter complex with:
        - Downbeat-aligned fades
        - Speech clarity spectral notch carving (2.2 kHz)
        - Sidechain compression ducking
        - Lookahead peak limiter (alimiter=limit=0.95) preventing 0 dBFS clipping
        - Fast stream copy (-c:v copy)
        """
        if not video_path.is_file():
            raise FileNotFoundError(f"Video not found: {video_path}")

        vol_clamped = max(0.02, min(0.60, float(volume)))
        dur = max(1.0, float(duration))
        f_out_st = fade_out_start if fade_out_start is not None else max(0.0, dur - fade_out)

        # Profiles
        profiles = {
            "gentle": {"thresh": 0.12, "ratio": 3.0, "att": 80, "rel": 500, "notch": -3.0},
            "medium": {"thresh": 0.08, "ratio": 4.5, "att": 40, "rel": 350, "notch": -4.5},
            "aggressive": {"thresh": 0.05, "ratio": 7.0, "att": 20, "rel": 220, "notch": -6.0},
        }
        prof = profiles.get(ducking_profile, profiles["medium"])

        # Construct BGM chain
        # 1. Loop/Trim with start offset and fades
        music_chain = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim={start_offset:.2f}:{start_offset + dur:.2f},"
            f"asetpts=PTS-STARTPTS,volume={vol_clamped:.3f},"
            f"afade=t=in:d={fade_in:.2f},afade=t=out:st={f_out_st:.2f}:d={fade_out:.2f}"
        )

        # 2. Spectral vocal notch
        if spectral_carve:
            music_chain += f",equalizer=f=2200:t=q:w=1.2:g={prof['notch']:.1f}[m_proc]"
        else:
            music_chain += "[m_proc]"

        # 3. Sidechain ducking against speech stream [2:a]
        fc = (
            f"{music_chain};"
            f"[m_proc][2:a]sidechaincompress=threshold={prof['thresh']}:ratio={prof['ratio']}:"
            f"attack={prof['att']}:release={prof['rel']}[ducked];"
            f"[2:a][ducked]amix=inputs=2:duration=first:dropout_transition=2,"
            f"alimiter=limit=0.95:attack=5:release=50:asc=1[aout]"
        )

        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(video_path),
            "-i", str(bgm_path),
            "-i", str(speech_path),
            "-filter_complex", fc,
            "-map", "0:v", "-c:v", "copy",
            "-map", "[aout]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
            str(out_path)
        ]

        res = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW)
        return res.returncode == 0
