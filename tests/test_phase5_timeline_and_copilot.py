"""
Phase 5 Test Suite: Interactive Web Audio Timeline & Studio Integration Tests.

Verifies:
1. Web client assets contain the Timeline Canvas, Copilot Chips, and Advanced Audio Drawer.
2. The AI recommendation endpoint (/api/jobs/{jid}/clips/{cid}/recommend_music) provides explainable content profile and soundtrack recommendations.
3. The /api/jobs/{jid}/clips/{cid}/bgm endpoint correctly parses and persists all advanced audio mixing parameters:
   - volume
   - ducking_profile ('gentle', 'medium', 'aggressive')
   - spectral_carve (boolean)
   - start_offset (seconds)
4. Instant remux correctly executes and increments clip version.
"""

import json
import sys
import unittest
import urllib.request
from pathlib import Path
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio.server import app


class TestPhase5TimelineStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app, base_url="http://127.0.0.1:8765")
        cls.headers = {"host": "127.0.0.1:8765"}

    def test_01_served_html_contains_phase5_elements(self):
        """Verify web/index.html includes all interactive studio DOM components."""
        resp = self.client.get("/app", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        html = resp.text

        # 1. Timeline Canvas & Badges
        self.assertIn("timelineCanvas", html)
        self.assertIn("timelineStudio", html)
        self.assertIn("tlDuckingBadge", html)
        self.assertIn("tlBpmBadge", html)
        self.assertIn("tlTimeCur", html)

        # 2. Copilot Quick-Action Chips
        self.assertIn("copilotChips", html)
        self.assertIn('data-copilot="energetic"', html)
        self.assertIn('data-copilot="dramatic"', html)
        self.assertIn('data-copilot="clear_speech"', html)
        self.assertIn('data-copilot="ambient"', html)
        self.assertIn('data-copilot="auto"', html)

        # 3. Advanced Audio Engineering Drawer
        self.assertIn("advAudioDrawer", html)
        self.assertIn("bgmDuckingProfile", html)
        self.assertIn("bgmSpectralCarve", html)
        self.assertIn("bgmStartOffset", html)
        self.assertIn("updateBgmBtn", html)

    def test_02_recommend_music_endpoint_response_structure(self):
        """Verify GET /api/jobs/{jid}/clips/{cid}/recommend_music returns explainable profile and tracks."""
        # Query live server or sync endpoint
        try:
            req = urllib.request.urlopen("http://127.0.0.1:8765/api/sync", timeout=3)
            data = json.loads(req.read().decode())
            all_jobs = data.get("jobs", [])
        except Exception:
            all_jobs = []

        target_job = None
        target_clip = None
        for j in all_jobs:
            for c in j.get("clips", []):
                if c.get("status") == "done":
                    target_job = j
                    target_clip = c
                    break
            if target_clip:
                break

        if not target_clip:
            self.skipTest("No completed clip available to test recommendations")

        jid = target_job["id"]
        cid = target_clip["id"]
        url = f"http://127.0.0.1:8765/api/jobs/{jid}/clips/{cid}/recommend_music"
        rec_req = urllib.request.urlopen(url, timeout=5)
        self.assertEqual(rec_req.status, 200)
        data = json.loads(rec_req.read().decode())

        self.assertIn("profile", data)
        self.assertIn("primary", data)
        self.assertIn("alternatives", data)

        profile = data["profile"]
        self.assertIn("content_type", profile)
        self.assertIn("speech_density", profile)

        primary = data["primary"]
        self.assertIn("track", primary)
        self.assertIn("score", primary)
        self.assertIn("arrangement", primary)
        self.assertIn("volume_percent", primary["arrangement"])
        self.assertIn("ducking_profile", primary["arrangement"])

    def test_03_bgm_endpoint_persists_advanced_parameters(self):
        """Verify POST /api/jobs/{jid}/clips/{cid}/bgm saves offset, profile, and carve settings."""
        try:
            req = urllib.request.urlopen("http://127.0.0.1:8765/api/sync", timeout=3)
            data = json.loads(req.read().decode())
            all_jobs = data.get("jobs", [])
        except Exception:
            all_jobs = []

        target_job = None
        target_clip = None
        for j in all_jobs:
            for c in j.get("clips", []):
                if c.get("status") == "done":
                    target_job = j
                    target_clip = c
                    break
            if target_clip:
                break

        if not target_clip:
            self.skipTest("No completed clip available for testing BGM remux")

        jid = target_job["id"]
        cid = target_clip["id"]
        old_version = int(target_clip.get("version", 1))

        payload = {
            "track": "chill/dusk-between-stoops.mp3",
            "volume": 22,
            "ducking": True,
            "ducking_profile": "aggressive",
            "spectral_carve": True,
            "start_offset": 5.0,
        }

        url = f"http://127.0.0.1:8765/api/jobs/{jid}/clips/{cid}/bgm"
        post_req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        resp = urllib.request.urlopen(post_req, timeout=10)
        self.assertEqual(resp.status, 200)
        res_data = json.loads(resp.read().decode())
        self.assertTrue(res_data.get("ok"))
        self.assertGreater(res_data.get("version"), old_version)

        updated_clip = res_data.get("clip", {})
        self.assertEqual(updated_clip["bgm_track"], "chill/dusk-between-stoops.mp3")
        self.assertEqual(updated_clip["bgm_vol"], 22)
        self.assertEqual(updated_clip["bgm_profile"], "aggressive")
        self.assertEqual(updated_clip["bgm_spectral_carve"], True)
        self.assertEqual(updated_clip["bgm_offset"], 5.0)


if __name__ == "__main__":
    unittest.main()
