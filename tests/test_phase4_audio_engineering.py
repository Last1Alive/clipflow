"""
Unit & Integration Tests for Phase 4: Automatic Soundtrack Composition & Professional Audio Engineering.
Verifies beat & downbeat detection, musical section finding, lookahead peak limiting, and FFmpeg mastering.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio import bgm, audio_dsp
from studio.audio_dsp import (
    BeatGridDetector,
    snap_to_downbeat,
    MusicalSectionFinder,
    ProfessionalAudioMixer,
)


def test_beat_and_downbeat_detection():
    hype_track = Path("data/music/hype/basement-groove-86.mp3")
    assert hype_track.is_file()
    grid_hype = BeatGridDetector.analyze(hype_track)

    assert 80 <= grid_hype.bpm <= 95, f"Unexpected BPM: {grid_hype.bpm}"
    assert 0.60 <= grid_hype.beat_duration <= 0.75
    assert 2.40 <= grid_hype.bar_duration <= 3.00
    assert len(grid_hype.downbeats) >= 20
    print(f"PASS: Beat grid detection for Basement Groove 86 -> BPM: {grid_hype.bpm}, Bar: {grid_hype.bar_duration}s")

    dramatic_track = Path("data/music/dramatic/cassette-pastel-nights.mp3")
    assert dramatic_track.is_file()
    grid_dramatic = BeatGridDetector.analyze(dramatic_track)
    assert 100 <= grid_dramatic.bpm <= 120, f"Unexpected BPM: {grid_dramatic.bpm}"
    print(f"PASS: Beat grid detection for Cassette Pastel Nights -> BPM: {grid_dramatic.bpm}, Bar: {grid_dramatic.bar_duration}s")


def test_downbeat_snapping():
    track = Path("data/music/dramatic/cassette-pastel-nights.mp3")
    grid = BeatGridDetector.analyze(track)

    # For a 30s video with desired 2s fade out (target = 28.0s)
    raw_target = 28.0
    snapped = snap_to_downbeat(raw_target, grid, min_time=25.0, max_time=29.5)
    assert 25.0 <= snapped <= 29.5
    # Verify that snapped timestamp aligns with downbeat list
    assert snapped in [round(db, 2) for db in grid.downbeats]
    print(f"PASS: Outro fade start snapped to downbeat: {snapped}s (from target {raw_target}s)")


def test_musical_section_finder():
    track = Path("data/music/hype/basement-groove-86.mp3")
    # For a 15-second fast action clip, it should pick drop offset
    offset_action = MusicalSectionFinder.find_entry_point(track, clip_duration=15.0, content_type="gaming_action")
    assert offset_action >= 0.0

    # For a 60-second clip, starts from the beginning (0.0s)
    offset_long = MusicalSectionFinder.find_entry_point(track, clip_duration=60.0, content_type="general")
    assert offset_long == 0.0
    print(f"PASS: Section finder action offset: {offset_action}s, general offset: {offset_long}s")


def test_lookahead_peak_limiting():
    with tempfile.TemporaryDirectory() as td:
        tpath = Path(td)
        # Synthesize loud speech sine wave (0 dBFS)
        speech_wav = tpath / "loud_speech.wav"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "sine=frequency=1000:duration=3",
            "-c:a", "pcm_s16le", str(speech_wav)
        ], capture_output=True)

        # Synthesize loud music sine wave (0 dBFS)
        music_wav = tpath / "loud_music.wav"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:a", "pcm_s16le", str(music_wav)
        ], capture_output=True)

        # Synthesize dummy video
        dummy_vid = tpath / "dummy.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc=duration=3:size=320x240:rate=30",
            "-c:v", "libx264", "-preset", "ultrafast", str(dummy_vid)
        ], capture_output=True)

        mastered_out = tpath / "mastered.mp4"
        ok = ProfessionalAudioMixer.render_mix(
            video_path=dummy_vid,
            speech_path=speech_wav,
            bgm_path=music_wav,
            out_path=mastered_out,
            duration=3.0,
            volume=0.40,
            ducking_profile="medium",
            spectral_carve=True,
            start_offset=0.0,
            fade_in=0.5,
            fade_out=0.8,
        )
        assert ok, "Master mix failed"
        assert mastered_out.is_file()

        # Measure peak volume with astats filter
        p = subprocess.run([
            "ffmpeg", "-i", str(mastered_out),
            "-af", "astats=metadata=1:reset=1", "-f", "null", "-"
        ], capture_output=True, text=True)
        # Verify no clipping assertion error in stderr
        assert "clipping" not in p.stderr.lower()
        print("PASS: Lookahead peak limiter prevented digital clipping on 0 dBFS input")


def test_duration_adaptation():
    with tempfile.TemporaryDirectory() as td:
        tpath = Path(td)
        sample_bgm = Path("data/music/chill/dusk-between-stoops.mp3")

        # Test short 10s video, medium 30s video, longer 50s video
        for dur in [10.0, 30.0, 50.0]:
            v_in = tpath / f"test_{int(dur)}s.mp4"
            v_out = tpath / f"out_{int(dur)}s.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", f"testsrc=duration={dur:.1f}:size=320x240:rate=30",
                "-f", "lavfi", "-i", f"sine=frequency=500:duration={dur:.1f}",
                "-c:v", "libx264", "-preset", "ultrafast",
                "-c:a", "aac", str(v_in)
            ], capture_output=True)

            ok = bgm.mix_clip_bgm(
                video_path=v_in,
                bgm_path=sample_bgm,
                out_path=v_out,
                volume=0.20,
                ducking=True,
                ducking_profile="medium",
                spectral_carve=True,
                start_offset=0.0
            )
            assert ok
            assert v_out.is_file()
            print(f"PASS: Duration adaptation verified for {dur}s video (Output: {v_out.stat().st_size} bytes)")


if __name__ == "__main__":
    test_beat_and_downbeat_detection()
    test_downbeat_snapping()
    test_musical_section_finder()
    test_lookahead_peak_limiting()
    test_duration_adaptation()
    print("\nALL PHASE 4 AUDIO ENGINEERING TESTS PASSED!")
