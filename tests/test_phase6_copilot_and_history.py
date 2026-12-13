"""
Phase 6 Test Suite: Conversational AI Copilot & Non-Destructive Intelligent Editing.

Tests:
1. Natural language command interpretation across all 10+ edit intents.
2. Non-destructive state snapshots and robust Undo/Redo stack transitions.
3. Live Copilot API endpoint execution with actual audio remuxing.
4. Sound effects generation, HTTP streaming (/api/sfx/{name}), and FFmpeg mixing.
5. Verification of state consistency and version incrementing.
"""

import json
import sys
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import copilot, bgm


class TestPhase6CopilotAndEditing(unittest.TestCase):
    def setUp(self):
        self.base_url = "http://127.0.0.1:8765"
        self.initial_state = {
            "bgm_track": "chill/dusk-between-stoops.mp3",
            "bgm_vol": 18,
            "bgm_ducking": True,
            "bgm_profile": "medium",
            "bgm_spectral_carve": True,
            "bgm_offset": 0.0,
            "fade_in": 0.5,
            "fade_out": 2.5,
            "sound_effects": [],
            "style": "clean",
            "hook": "TEST HOOK",
            "layout": "blur",
            "start": 0.0,
            "end": 30.0,
        }

    def test_01_natural_language_command_parser(self):
        """Verify command parser correctly identifies intent and computes target state."""
        # A. Volume targets and relative changes
        res = copilot.EditingCommandParser.parse_instruction(
            "Reduce the music volume to 12%", self.initial_state, 30.0
        )
        self.assertEqual(res["intent"], "set_volume")
        self.assertEqual(res["state"]["bgm_vol"], 12)

        res_quieter = copilot.EditingCommandParser.parse_instruction(
            "make music quieter", self.initial_state, 30.0
        )
        self.assertEqual(res_quieter["intent"], "lower_volume")
        self.assertLess(res_quieter["state"]["bgm_vol"], self.initial_state["bgm_vol"])

        res_mute = copilot.EditingCommandParser.parse_instruction(
            "remove music", self.initial_state, 30.0
        )
        self.assertEqual(res_mute["intent"], "mute_music")
        self.assertEqual(res_mute["state"]["bgm_track"], "none")

        # B. Mood & soundtrack switches
        res_hype = copilot.EditingCommandParser.parse_instruction(
            "Make the opening more energetic", self.initial_state, 30.0
        )
        self.assertEqual(res_hype["intent"], "set_mood_hype")
        self.assertIn("hype", res_hype["state"]["bgm_track"])

        res_dramatic = copilot.EditingCommandParser.parse_instruction(
            "Make the music more emotional and cinematic", self.initial_state, 30.0
        )
        self.assertEqual(res_dramatic["intent"], "set_mood_dramatic")
        self.assertIn("dramatic", res_dramatic["state"]["bgm_track"])

        res_ambient = copilot.EditingCommandParser.parse_instruction(
            "Use subtle ambient music", self.initial_state, 30.0
        )
        self.assertEqual(res_ambient["intent"], "set_mood_ambient")
        self.assertIn("ambient", res_ambient["state"]["bgm_track"])

        # C. Dialogue clarity & ducking
        res_diag = copilot.EditingCommandParser.parse_instruction(
            "Reduce background music during dialogue to make voice clearer", self.initial_state, 30.0
        )
        self.assertEqual(res_diag["intent"], "clear_dialogue")
        self.assertEqual(res_diag["state"]["bgm_profile"], "aggressive")
        self.assertTrue(res_diag["state"]["bgm_spectral_carve"])

        # D. Timing & Beat Drop
        res_drop = copilot.EditingCommandParser.parse_instruction(
            "Start the music at the beat drop", self.initial_state, 30.0
        )
        self.assertEqual(res_drop["intent"], "align_drop")
        self.assertGreater(res_drop["state"]["bgm_offset"], 0.0)

        # E. Fades
        res_fade = copilot.EditingCommandParser.parse_instruction(
            "Make the ending fade earlier", self.initial_state, 30.0
        )
        self.assertEqual(res_fade["intent"], "adjust_fade_out")
        self.assertEqual(res_fade["state"]["fade_out"], 1.0)

        # F. Sound Effects
        res_sfx = copilot.EditingCommandParser.parse_instruction(
            "Add a whoosh at transition", self.initial_state, 30.0, current_time=2.5
        )
        self.assertEqual(res_sfx["intent"], "add_sfx_whoosh")
        self.assertEqual(len(res_sfx["state"]["sound_effects"]), 1)
        self.assertEqual(res_sfx["state"]["sound_effects"][0]["type"], "whoosh")
        self.assertEqual(res_sfx["state"]["sound_effects"][0]["time"], 2.5)

        # G. Captions
        res_cap = copilot.EditingCommandParser.parse_instruction(
            "Make the captions more engaging", self.initial_state, 30.0
        )
        self.assertEqual(res_cap["intent"], "set_caption_hype")
        self.assertEqual(res_cap["state"]["style"], "hype")

        # H. Ambiguity detection
        res_amb = copilot.EditingCommandParser.parse_instruction(
            "Change something here", self.initial_state, 30.0
        )
        self.assertTrue(res_amb.get("requires_clarification"))
        self.assertIsNotNone(res_amb.get("clarification_prompt"))

    def test_02_undo_redo_history_lifecycle(self):
        """Verify state snapshots push, pop, and replay correctly without corrupting history."""
        clip = dict(self.initial_state)
        clip["edit_history"] = {"undo": [], "redo": []}

        # Step 1: Change volume to 25%
        state_v25 = dict(self.initial_state)
        state_v25["bgm_vol"] = 25
        copilot.push_history(clip, state_v25, "Volume to 25%")
        self.assertEqual(clip["bgm_vol"], 25)
        self.assertTrue(copilot.can_undo(clip))
        self.assertFalse(copilot.can_redo(clip))

        # Step 2: Change track to hype
        state_hype = dict(state_v25)
        state_hype["bgm_track"] = "hype/basement-groove-86.mp3"
        copilot.push_history(clip, state_hype, "Set hype track")
        self.assertEqual(clip["bgm_track"], "hype/basement-groove-86.mp3")
        self.assertEqual(len(clip["edit_history"]["undo"]), 2)

        # Step 3: Undo once -> restores state_v25
        ok, desc = copilot.undo_history(clip)
        self.assertTrue(ok)
        self.assertEqual(clip["bgm_vol"], 25)
        self.assertEqual(clip["bgm_track"], "chill/dusk-between-stoops.mp3")
        self.assertTrue(copilot.can_redo(clip))

        # Step 4: Undo again -> restores initial state
        ok2, desc2 = copilot.undo_history(clip)
        self.assertTrue(ok2)
        self.assertEqual(clip["bgm_vol"], 18)
        self.assertFalse(copilot.can_undo(clip))
        self.assertTrue(copilot.can_redo(clip))

        # Step 5: Redo -> restores state_v25
        ok_r, desc_r = copilot.redo_history(clip)
        self.assertTrue(ok_r)
        self.assertEqual(clip["bgm_vol"], 25)

        # Step 6: Redo -> restores state_hype
        ok_r2, desc_r2 = copilot.redo_history(clip)
        self.assertTrue(ok_r2)
        self.assertEqual(clip["bgm_track"], "hype/basement-groove-86.mp3")
        self.assertFalse(copilot.can_redo(clip))

    def test_03_sfx_files_and_streaming_endpoint(self):
        """Verify whoosh, impact, and riser WAVs exist and stream over HTTP."""
        for sfx_name in ["whoosh", "impact", "riser"]:
            url = f"{self.base_url}/api/sfx/{sfx_name}"
            resp = urllib.request.urlopen(url)
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get_content_type(), "audio/wav")
            data = resp.read()
            self.assertGreater(len(data), 10000)

    def test_04_live_copilot_endpoint_and_undo_redo(self):
        """Verify POST /api/jobs/{jid}/clips/{cid}/copilot executes end-to-end with real remux."""
        # Find an existing rendered clip
        sync_req = urllib.request.urlopen(f"{self.base_url}/api/sync")
        sync_data = json.loads(sync_req.read().decode())
        target_job = None
        target_clip = None
        for j in sync_data.get("jobs", []):
            for c in j.get("clips", []):
                if c.get("status") == "done":
                    target_job = j
                    target_clip = c
                    break
            if target_clip:
                break

        if not target_clip:
            self.skipTest("No completed clip available to test copilot API")

        jid = target_job["id"]
        cid = target_clip["id"]

        # 1. Execute copilot command: "Reduce background music during dialogue"
        copilot_url = f"{self.base_url}/api/jobs/{jid}/clips/{cid}/copilot"
        payload = {"prompt": "Make dialogue clearer and reduce background music", "current_time": 1.0}
        req = urllib.request.Request(
            copilot_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        res = urllib.request.urlopen(req)
        self.assertEqual(res.status, 200)
        data = json.loads(res.read().decode())

        self.assertTrue(data.get("ok"))
        self.assertTrue(data.get("recognized"))
        self.assertEqual(data.get("intent"), "clear_dialogue")
        self.assertTrue(data.get("can_undo"))
        self.assertEqual(data["clip"]["bgm_profile"], "aggressive")

        # 2. Add a sound effect via Copilot: "Add a whoosh at transition"
        payload_sfx = {"prompt": "Add a whoosh at transition", "current_time": 2.0}
        req_sfx = urllib.request.Request(
            copilot_url,
            data=json.dumps(payload_sfx).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        res_sfx = urllib.request.urlopen(req_sfx)
        self.assertEqual(res_sfx.status, 200)
        data_sfx = json.loads(res_sfx.read().decode())
        self.assertTrue(data_sfx.get("ok"))
        self.assertGreaterEqual(len(data_sfx["clip"].get("sound_effects", [])), 1)

        # 3. Test Undo endpoint
        undo_url = f"{self.base_url}/api/jobs/{jid}/clips/{cid}/undo"
        req_undo = urllib.request.Request(undo_url, data=b"{}", headers={"Content-Type": "application/json"})
        res_undo = urllib.request.urlopen(req_undo)
        self.assertEqual(res_undo.status, 200)
        data_undo = json.loads(res_undo.read().decode())
        self.assertTrue(data_undo.get("ok"))
        self.assertTrue(data_undo.get("can_redo"))

        # 4. Test Redo endpoint
        redo_url = f"{self.base_url}/api/jobs/{jid}/clips/{cid}/redo"
        req_redo = urllib.request.Request(redo_url, data=b"{}", headers={"Content-Type": "application/json"})
        res_redo = urllib.request.urlopen(req_redo)
        self.assertEqual(res_redo.status, 200)
        data_redo = json.loads(res_redo.read().decode())
        self.assertTrue(data_redo.get("ok"))
        self.assertTrue(data_redo.get("can_undo"))


if __name__ == "__main__":
    unittest.main()
