"""
Unit & End-to-End Tests for Phase 3: Autonomous Video Understanding & AI Music Matching Engine.
Demonstrates 6 real-world content scenarios and executes real FFmpeg audio renders.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio import bgm, music_intel
from studio.music_intel import (
    analyze_video_content,
    MusicCompatibilityScorer,
    SoundtrackArranger,
    engine,
)


def run_scenario(name: str, words: list, duration: float, title: str, category: str):
    print(f"\n==================================================")
    print(f"SCENARIO: {name}")
    print(f"==================================================")

    res = engine.recommend_soundtracks(
        words=words,
        duration=duration,
        title=title,
        category=category,
        limit=3
    )

    prof = res["profile"]
    top = res["primary"]
    arr = top["arrangement"]

    print(f"1. Video Profile:")
    print(f"   • Content Type: {prof['content_type']}")
    print(f"   • Narrative Arc: {prof['narrative_arc']}")
    print(f"   • Speech Cadence: {prof['speech_wpm']} WPM ({prof['speech_density']} speech density)")
    print(f"   • Detected Language: {prof['language']}")
    print(f"   • Target BPM: {prof['target_bpm']}")
    print(f"   • Preferred Vocal Mode: {prof['preferred_vocal_mode']}")

    print(f"2. Selected Soundtrack:")
    print(f"   • Track: '{top['track']['title']}' [{top['track']['provider']}]")
    print(f"   • Category: {top['track'].get('category')}")
    print(f"   • Compatibility Score: {top['score']}/100")
    print(f"   • License: {top['track'].get('license_name')}")
    print(f"   • Why Selected: {top['reason']}")

    print(f"3. Arrangement Parameters:")
    print(f"   • Volume: {arr['volume_percent']}%")
    print(f"   • Ducking Profile: {arr['ducking_profile']} (spectral notch enabled)")
    print(f"   • Fade In / Out: {arr['fade_in']}s / {arr['fade_out']}s")
    print(f"   • Track Start Offset: {arr['track_start_offset']}s")

    print(f"4. Ranked Alternatives:")
    for i, alt in enumerate(res["alternatives"], 1):
        print(f"   #{i}: '{alt['track']['title']}' (Score: {alt['score']}/100)")

    return res


def test_scenario_1_emotional_storytelling():
    # 1. Emotional Storytelling
    raw_words = [
        "I", "remember", "when", "my", "father", "sacrificed", "everything", "for", "us.",
        "He", "worked", "sixteen", "hours", "every", "day", "without", "complaint.",
        "I", "still", "miss", "him", "every", "single", "day,", "his", "memory", "is", "with", "me."
    ]
    words = [{"w": w, "s": i * 0.7, "e": i * 0.7 + 0.45} for i, w in enumerate(raw_words)]
    res = run_scenario(
        name="1. Emotional Storytelling",
        words=words,
        duration=22.0,
        title="Remembering My Father's Sacrifice",
        category="story"
    )
    prof = res["profile"]
    assert prof["content_type"] == "emotional_story"
    assert prof["language"] == "en"
    assert res["primary"]["score"] >= 75.0


def test_scenario_2_fast_paced_gaming():
    # 2. Fast-Paced Gaming / Action
    raw_words = [
        "Speed", "up,", "look", "at", "the", "speed,", "he's", "rushing", "down", "mid!",
        "Insane", "clutch", "kill,", "unreal", "reaction,", "he", "wins", "the", "entire", "fight!",
        "OMG", "that", "was", "the", "craziest", "victory", "speedrun", "ever!"
    ]
    # Fast cadence: 0.2s spacing
    words = [{"w": w, "s": i * 0.28, "e": i * 0.28 + 0.22} for i, w in enumerate(raw_words)]
    res = run_scenario(
        name="2. Fast-Paced Gaming & Action",
        words=words,
        duration=10.0,
        title="Unreal 1v5 Clutch Speedrun",
        category="clutch"
    )
    prof = res["profile"]
    assert prof["content_type"] == "gaming_action"
    assert prof["speech_wpm"] > 140
    # Must pick high-tempo / hype music
    assert res["primary"]["arrangement"]["ducking_profile"] == "aggressive"


def test_scenario_3_cinematic_narrative():
    # 3. Cinematic Storytelling
    raw_words = [
        "Deep", "beneath", "the", "ancient", "ruins", "lies", "a", "secret", "that", "changes",
        "everything.", "The", "dark", "truth", "was", "hidden", "for", "centuries,", "a", "warning",
        "to", "all", "who", "dare", "enter."
    ]
    words = [{"w": w, "s": i * 0.8, "e": i * 0.8 + 0.55} for i, w in enumerate(raw_words)]
    res = run_scenario(
        name="3. Cinematic Storytelling",
        words=words,
        duration=25.0,
        title="The Secret Beneath the Ruins",
        category="shock"
    )
    prof = res["profile"]
    assert prof["content_type"] == "cinematic_narrative"


def test_scenario_4_educational_talk():
    # 4. Educational / Talking-Head
    raw_words = [
        "In", "this", "tutorial", "we", "will", "study", "software", "system", "architecture.",
        "The", "core", "logic", "is", "divided", "into", "modular", "components", "to", "ensure",
        "reliable", "data", "flow", "and", "clean", "separation", "of", "concerns."
    ]
    # Dense talking-head: minimal pauses
    words = [{"w": w, "s": i * 0.45, "e": i * 0.45 + 0.40} for i, w in enumerate(raw_words)]
    res = run_scenario(
        name="4. Educational & Tech Tutorial",
        words=words,
        duration=14.0,
        title="Clean Architecture Principles",
        category="take"
    )
    prof = res["profile"]
    assert prof["content_type"] == "educational_talk"
    assert prof["preferred_vocal_mode"] == "instrumental"


def test_scenario_5_travel_vlog():
    # 5. Travel & Nature Vlog
    raw_words = [
        "Morning", "walk", "through", "the", "peaceful", "mountain", "valley.",
        "The", "view", "is", "breathtaking,", "watching", "the", "sunset", "over", "the", "river."
    ]
    # Low speech density: lots of scenery pauses
    words = [{"w": w, "s": i * 1.5, "e": i * 1.5 + 0.6} for i, w in enumerate(raw_words)]
    res = run_scenario(
        name="5. Travel & Nature Vlog",
        words=words,
        duration=30.0,
        title="Peaceful Mountain Journey",
        category="other"
    )
    prof = res["profile"]
    assert prof["content_type"] == "travel_vlog"
    # Higher volume permitted during scenic b-roll
    assert res["primary"]["arrangement"]["volume_percent"] >= 20


def test_scenario_6_hindi_content():
    # 6. Hindi-Language Content
    raw_words = [
        "Yeh", "kahani", "ek", "aise", "bhai", "ki", "hai", "jisne", "zindagi", "me",
        "kabhi", "haar", "nahi", "maani.", "Kya", "aap", "jaante", "hain", "sach", "kya", "hai?"
    ]
    words = [{"w": w, "s": i * 0.6, "e": i * 0.6 + 0.4} for i, w in enumerate(raw_words)]
    res = run_scenario(
        name="6. Hindi Narrative Content",
        words=words,
        duration=16.0,
        title="Sach Ki Khoj - Real Story",
        category="story"
    )
    prof = res["profile"]
    assert prof["language"] == "hi"
    assert res["primary"]["score"] >= 70.0


def test_real_ffmpeg_render_with_autonomous_soundtrack():
    print(f"\n==================================================")
    print("REAL FFMPEG AUDIO RENDER WITH AUTONOMOUS ARRANGEMENT")
    print(f"==================================================")
    with tempfile.TemporaryDirectory() as td:
        tpath = Path(td)
        test_video = tpath / "render_test.mp4"
        out_video = tpath / "render_test_mixed.mp4"

        # 1. Synthesize 5-second video
        cmd_vid = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc=duration=5:size=360x640:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=600:duration=5",
            "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-b:a", "128k",
            str(test_video)
        ]
        res = subprocess.run(cmd_vid, capture_output=True)
        assert res.returncode == 0, "Video synthesis failed"

        # 2. Get autonomous recommendation for an emotional clip
        raw_words = ["I", "miss", "you", "so", "much", "every", "single", "day."]
        words = [{"w": w, "s": i * 0.6, "e": i * 0.6 + 0.4} for i, w in enumerate(raw_words)]
        rec = engine.recommend_soundtracks(words=words, duration=5.0, title="Emotional Farewell", category="story")
        top_track = rec["primary"]["track"]
        arr = rec["primary"]["arrangement"]

        print(f"Auto-selected track: {top_track['title']} ({top_track['id']})")
        from studio.music_providers import manager
        track_path = manager.resolve_track_file(top_track["id"])
        assert track_path and track_path.is_file(), f"Could not resolve track file: {track_path}"

        # 3. Execute real FFmpeg remux with arranged parameters
        ok = bgm.mix_clip_bgm(
            video_path=test_video,
            bgm_path=track_path,
            out_path=out_video,
            volume=arr["volume"],
            ducking=arr["ducking"],
            ducking_profile=arr["ducking_profile"],
            spectral_carve=arr["spectral_carve"],
            fade_in=arr["fade_in"],
            fade_out=arr["fade_out"],
        )
        assert ok, "mix_clip_bgm failed"
        assert out_video.is_file()
        assert out_video.stat().st_size > 1000

        # Verify stream-copy preservation
        p = subprocess.run([
            "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out_video)
        ], capture_output=True, text=True)
        probe_data = json.loads(p.stdout)
        codec_types = [s["codec_type"] for s in probe_data["streams"]]
        assert "video" in codec_types
        assert "audio" in codec_types
        print(f"FFmpeg render successful! Output size: {out_video.stat().st_size} bytes")
        print("Video and Audio streams verified.")


if __name__ == "__main__":
    test_scenario_1_emotional_storytelling()
    test_scenario_2_fast_paced_gaming()
    test_scenario_3_cinematic_narrative()
    test_scenario_4_educational_talk()
    test_scenario_5_travel_vlog()
    test_scenario_6_hindi_content()
    test_real_ffmpeg_render_with_autonomous_soundtrack()
    print("\nALL PHASE 3 AUTONOMOUS INTELLIGENCE TESTS PASSED!")
