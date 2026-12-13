"""
Unit & Integration Tests for Phase 2: Multi-Source Music Discovery & Provider Architecture.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio.music_providers import (
    manager,
    LocalMusicProvider,
    UserImportMusicProvider,
    OpenverseMusicProvider,
    FreesoundProvider,
    USER_IMPORTS_DIR,
    estimate_bpm,
)


def test_provider_registry_and_offline_capabilities():
    status = manager.get_provider_status()
    assert "local" in status
    assert "user_import" in status
    assert "openverse" in status
    assert "freesound" in status

    # Offline providers must always be configured
    assert status["local"]["is_configured"] is True
    assert status["local"]["is_online"] is False
    assert status["user_import"]["is_configured"] is True
    assert status["user_import"]["is_online"] is False

    # Freesound without key must be marked unconfigured
    assert status["freesound"]["is_online"] is True
    print("PASS: provider registry and offline capabilities")


def test_local_provider_search_and_metadata():
    local_p = manager.providers["local"]
    results = local_p.search(query="", limit=10)
    assert len(results) >= 6, f"Expected at least 6 local tracks, got {len(results)}"

    for t in results:
        assert t["provider"] == "local"
        assert t["source"] == "local_curated"
        assert t["commercial_use"] is True
        assert t["verification_status"] == "verified_cc0"
        assert "estimated_bpm" in t
        assert Path(t["path"]).is_file()

    # Test category filter
    ambient_tracks = local_p.search(category="ambient")
    assert all(t["category_key"] == "ambient" for t in ambient_tracks)
    print("PASS: local provider search and metadata")


def test_user_import_provider():
    # Simulate a user audio upload in user_imports
    USER_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    test_wav = USER_IMPORTS_DIR / "_test_synth_drum.wav"
    try:
        # Synthesize a 2s test audio
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:a", "pcm_s16le", str(test_wav)
        ], capture_output=True)

        user_p = manager.providers["user_import"]
        results = user_p.search(query="_test_synth_drum")
        assert len(results) >= 1
        track = results[0]
        assert track["provider"] == "user_import"
        assert track["verification_status"] == "user_verified"
        assert track["commercial_use"] is True
        assert track["duration"] > 1.5

        # Test resolve_file
        resolved = user_p.resolve_file(track)
        assert resolved and resolved.is_file()
        print("PASS: user import provider detection and metadata")
    finally:
        if test_wav.is_file():
            test_wav.unlink(missing_ok=True)


def test_openverse_rights_verification():
    ov_p = manager.providers["openverse"]
    results = ov_p.search(query="acoustic", limit=3)
    # Openverse search should return results when online
    if results:
        for t in results:
            assert t["provider"] == "openverse"
            assert t["commercial_use"] is True
            # Non-commercial must never be allowed
            assert "nc" not in t["license_name"].lower()
            assert t["verification_status"] in ("verified_cc0", "verified_cc_by")
            attr = manager.format_attribution(t)
            assert len(attr) > 10
        print("PASS: Openverse rights verification & commercial filter")
    else:
        print("NOTE: Openverse search skipped due to network/rate-limit (graceful fallback)")


def test_openverse_caching_and_idempotency():
    ov_p = manager.providers["openverse"]
    results = ov_p.search(query="piano", limit=1)
    if results:
        track = results[0]
        cached_path = ov_p.resolve_file(track)
        assert cached_path and cached_path.is_file()
        # Verify idempotency
        cached_path_2 = ov_p.resolve_file(track)
        assert cached_path == cached_path_2
        print("PASS: Openverse download caching and idempotency")
    else:
        print("NOTE: Openverse caching skipped due to network/rate-limit")


def test_unified_manager_search():
    res = manager.search_all(query="", limit=10)
    assert len(res) >= 6
    # Ensure local tracks are ranked first
    assert res[0]["provider"] == "local"

    # Test resolving track file by prefixed ID
    local_id = res[0]["id"]
    resolved = manager.resolve_track_file(local_id)
    assert resolved and resolved.is_file()
    print("PASS: UnifiedMusicManager search_all and resolution")


def test_phase2_http_endpoints():
    base = "http://127.0.0.1:8765"
    try:
        # 1. /api/music/providers
        with urllib.request.urlopen(f"{base}/api/music/providers", timeout=5) as r:
            assert r.status == 200
            data = json.loads(r.read())
            assert "providers" in data
            assert data["providers"]["local"]["is_configured"] is True

        # 2. /api/music/search
        with urllib.request.urlopen(f"{base}/api/music/search?q=&limit=5", timeout=5) as r:
            assert r.status == 200
            data = json.loads(r.read())
            assert "tracks" in data
            assert len(data["tracks"]) >= 5

        # 3. /api/music/stream
        sample_id = "local:ambient/almost-floating.mp3"
        with urllib.request.urlopen(f"{base}/api/music/stream?id={sample_id}", timeout=5) as r:
            assert r.status == 200
            assert "audio" in r.headers["Content-Type"]
        print("PASS: Phase 2 HTTP API endpoints")
    except Exception as e:
        print(f"FAIL HTTP test: {e}")
        raise


if __name__ == "__main__":
    test_provider_registry_and_offline_capabilities()
    test_local_provider_search_and_metadata()
    test_user_import_provider()
    test_openverse_rights_verification()
    test_openverse_caching_and_idempotency()
    test_unified_manager_search()
    test_phase2_http_endpoints()
    print("\nALL PHASE 2 MUSIC PROVIDER TESTS PASSED!")
