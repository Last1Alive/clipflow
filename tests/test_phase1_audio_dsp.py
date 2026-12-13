"""
Unit & Integration Tests for Phase 1: Audio DSP Core, Licensing Schema & Mixing Engine.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio import bgm

def test_catalog_and_rights_schema():
    tracks = bgm.list_tracks()
    assert len(tracks) >= 6, f"Expected at least 6 tracks, got {len(tracks)}"
    for t in tracks:
        assert "title" in t
        assert "category_key" in t
        assert "license_name" in t
        assert "commercial_use" in t
        assert "attribution_required" in t
        assert "verification_status" in t
        assert "content_id_risk" in t
    print("PASS: catalog and rights schema validation")

def test_attribution_formatting():
    sample_cc0 = {
        "title": "Cosmic Drift",
        "attribution_required": False
    }
    attr_cc0 = bgm.format_attribution(sample_cc0)
    assert "Royalty-Free / CC0" in attr_cc0

    sample_cc_by = {
        "title": "City Skyline",
        "artist": "SoundArtist",
        "attribution_required": True,
        "source": "https://openverse.org/audio/123",
        "license_name": "CC-BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/"
    }
    attr_cc_by = bgm.format_attribution(sample_cc_by)
    assert "SoundArtist" in attr_cc_by
    assert "CC-BY 4.0" in attr_cc_by
    print("PASS: attribution string formatting")

def test_adaptive_fades():
    in_short, out_short = bgm.calculate_fades(10.0)
    assert 0.4 <= in_short <= 0.6
    assert 0.8 <= out_short <= 1.2

    in_long, out_long = bgm.calculate_fades(60.0)
    assert 1.5 <= in_long <= 1.8
    assert 2.5 <= out_long <= 3.0
    print("PASS: adaptive fade calculation")

def test_ducking_profiles():
    for name in ["gentle", "medium", "aggressive"]:
        assert name in bgm.DUCKING_PROFILES
        prof = bgm.DUCKING_PROFILES[name]
        assert "threshold" in prof
        assert "ratio" in prof
        assert "attack" in prof
        assert "release" in prof
        assert "notch_gain" in prof
    print("PASS: ducking profiles configuration")

def test_mix_execution_and_restore():
    with tempfile.TemporaryDirectory() as td:
        tpath = Path(td)
        # 1. Synthesize 4-second test video with sine wave speech
        test_vid = tpath / "test_clip.mp4"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=800:duration=4",
            "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-b:a", "128k",
            str(test_vid)
        ]
        res = subprocess.run(cmd, capture_output=True)
        assert res.returncode == 0, f"FFmpeg test video synthesis failed: {res.stderr}"

        # 2. Get a sample BGM track from local catalog
        tracks = bgm.list_tracks()
        sample_bgm = Path(tracks[0]["path"])
        assert sample_bgm.is_file(), f"BGM track not found: {sample_bgm}"

        # 3. Test mixing BGM with dynamic ducking and spectral carve
        mixed_out = tpath / "test_mixed.mp4"
        ok = bgm.mix_clip_bgm(
            test_vid, sample_bgm, mixed_out,
            volume=0.20, ducking=True, ducking_profile="medium", spectral_carve=True
        )
        assert ok, "mix_clip_bgm failed to execute"
        assert mixed_out.is_file(), "Mixed output file does not exist"
        assert mixed_out.stat().st_size > 1000, "Mixed output file is too small"

        # Check clean audio backup was preserved
        clean_backup = tpath / "test_clip.clean.aac"
        assert clean_backup.is_file(), "Clean speech audio backup was not created"

        # 4. Test restoring clean audio (bgm_path=None)
        restored_out = tpath / "test_restored.mp4"
        ok_restore = bgm.mix_clip_bgm(mixed_out, None, restored_out)
        assert ok_restore, "Restoring clean speech failed"
        assert restored_out.is_file()
        print("PASS: FFmpeg mixing and audio restoration test")

def test_autonomous_clip_metadata():
    from studio import brain
    fast_words = [{'w': f'word{i}', 's': i*0.2, 'e': i*0.2 + 0.15} for i in range(50)]
    clip_fast = {'score': 85, 'category': 'hype', 'hook': 'Insane Clutch'}
    tidy_fast = brain._tidy(clip_fast, 0.0, 10.0, words=fast_words)
    assert tidy_fast['style'] == 'hype', 'Expected hype style for fast pace'
    assert tidy_fast['bgm_track'] == 'auto'
    assert tidy_fast['bgm_profile'] == 'medium'

    slow_words = [{'w': f'word{i}', 's': i*0.8, 'e': i*0.8 + 0.5} for i in range(10)]
    clip_slow = {'score': 75, 'category': 'story', 'hook': 'A Quiet Lesson'}
    tidy_slow = brain._tidy(clip_slow, 0.0, 15.0, words=slow_words)
    assert tidy_slow['style'] == 'clean', 'Expected clean style for relaxed story'
    print("PASS: brain autonomous clip metadata and style selection")

if __name__ == "__main__":
    test_catalog_and_rights_schema()
    test_attribution_formatting()
    test_adaptive_fades()
    test_ducking_profiles()
    test_mix_execution_and_restore()
    test_autonomous_clip_metadata()
    print("\nALL PHASE 1 INTEGRATION TESTS PASSED!")
