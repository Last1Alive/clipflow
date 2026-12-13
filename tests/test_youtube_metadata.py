"""
Unit & Integration Tests for ClipFlow Creator-Specific YouTube Metadata Engine
=============================================================================
Tests Scenarios:
- Scenario A: AsianJeff + GTA 6
- Scenario B: YourRAGE + GTA 6
- Scenario C: DanTDM + Minecraft
- Scenario D: Custom/New Creator + IRL Streaming
- 10-Point YouTube Metadata Checklist & Auto-Repair
- Seamless integration with posting queue & API
"""

import unittest
from studio import metadata, posting


class TestYouTubeMetadataEngine(unittest.TestCase):

    def test_scenario_a_asianjeff_gta6(self):
        """Test A: AsianJeff playing GTA 6."""
        job = {
            "id": "job_asianjeff_1",
            "title": "AsianJeff REACTS to GTA 6 Vice City Trailer!",
            "uploader": "AsianJeff",
            "creator": {"name": "AsianJeff", "channel": "https://youtube.com/@AsianJeff"}
        }
        clip = {
            "id": "clip_aj_1",
            "hook": "CRAZIEST GTA 6 Reaction",
            "description": "AsianJeff screams at the new Vice City gameplay leak.",
            "category": "shock",
            "hashtags": []
        }

        meta = metadata.build_creator_metadata(job, clip)

        # 1. Creator exact name & dominant hashtag
        self.assertEqual(meta["creator"], "AsianJeff")
        self.assertEqual(meta["primary_hashtag"], "#AsianJeff")

        # 2. Game detection
        self.assertEqual(meta["game"], "GTA 6")
        self.assertEqual(meta["niche"], "Gaming")

        # 3. Title structure & limits
        self.assertTrue(meta["title"].startswith("AsianJeff"))
        self.assertIn("#AsianJeff", meta["title"])
        self.assertIn("GTA 6", meta["title"])
        self.assertLessEqual(len(meta["title"]), 100)

        # 4. Description structure
        desc = meta["description"]
        self.assertIn("AsianJeff", desc)
        self.assertIn("GTA 6", desc)
        self.assertIn("#AsianJeff", desc)
        self.assertIn("#Shorts", desc)
        self.assertLessEqual(len(desc), 4900)

        # 5. Hashtag Priority (Creator dominant hashtag ALWAYS #1)
        self.assertEqual(meta["hashtags"][0], "#AsianJeff")
        self.assertIn("#GTA6", meta["hashtags"])
        self.assertIn("#Shorts", meta["hashtags"])

        # 6. YouTube API Tags (Creator dominant tag clean without '#' at index 0)
        self.assertEqual(meta["tags"][0], "AsianJeff")
        self.assertIn("GTA 6", meta["tags"])
        self.assertLessEqual(len(meta["tags"]), 15)

    def test_scenario_b_yourrage_gta6(self):
        """Test B: YourRAGE playing GTA 6 (Never mix with AsianJeff or others)."""
        job = {
            "id": "job_yourrage_1",
            "title": "YourRAGE Plays GTA 6 Leak on Stream",
            "uploader": "YourRAGE",
            "creator": {"name": "YourRAGE", "channel": "https://youtube.com/@YourRAGEGaming"}
        }
        clip = {
            "id": "clip_yrg_1",
            "hook": "Was NOT Ready for This",
            "description": "YourRAGE loses his mind during GTA 6 mission.",
            "category": "shock",
            "hashtags": []
        }

        meta = metadata.build_creator_metadata(job, clip)

        # Creator verification
        self.assertEqual(meta["creator"], "YourRAGE")
        self.assertEqual(meta["primary_hashtag"], "#yourrage")
        self.assertEqual(meta["hashtags"][0], "#yourrage")

        # Isolation test: MUST NOT contain any other creator's branding
        for other_tag in ["#AsianJeff", "#ishowspeed", "#carryislive", "#mythpat"]:
            self.assertNotIn(other_tag.lower(), meta["title"].lower())
            self.assertNotIn(other_tag.lower(), meta["description"].lower())
            self.assertNotIn(other_tag.lstrip("#").lower(), [t.lower() for t in meta["tags"]])

        # Title requirements
        self.assertIn("YourRAGE", meta["title"])
        self.assertIn("#yourrage", meta["title"])
        self.assertIn("GTA 6", meta["title"])
        self.assertLessEqual(len(meta["title"]), 100)

    def test_scenario_c_dantdm_minecraft(self):
        """Test C: DanTDM playing Minecraft."""
        job = {
            "id": "job_dantdm_1",
            "title": "DanTDM Hardcore Minecraft Survival Episode 50",
            "uploader": "DanTDM",
            "creator": {"name": "DanTDM", "channel": "https://youtube.com/@DanTDM"}
        }
        clip = {
            "id": "clip_dan_1",
            "hook": "Just Discovered Something INSANE",
            "description": "DanTDM finds an ancient city deep underground in Minecraft.",
            "category": "other",
            "hashtags": []
        }

        meta = metadata.build_creator_metadata(job, clip)

        self.assertEqual(meta["creator"], "DanTDM")
        self.assertEqual(meta["primary_hashtag"], "#DanTDM")
        self.assertEqual(meta["game"], "Minecraft")
        self.assertEqual(meta["hashtags"][0], "#DanTDM")
        self.assertIn("#Minecraft", meta["hashtags"])
        self.assertIn("DanTDM", meta["title"])
        self.assertIn("#DanTDM", meta["title"])
        self.assertIn("Minecraft", meta["title"])

    def test_scenario_d_arbitrary_creator_irl(self):
        """Test D: Arbitrary/New Creator with IRL Streaming niche."""
        job = {
            "id": "job_irl_1",
            "title": "Tokyo Night Street Walk with Locals - Public Vlog",
            "uploader": "WandererSam",
            "creator": {"name": "WandererSam", "niche": "IRL"}
        }
        clip = {
            "id": "clip_irl_1",
            "hook": "Wild Encounter in Shibuya",
            "description": "WandererSam meets funny locals in Tokyo streets during live stream.",
            "category": "funny",
            "hashtags": []
        }

        meta = metadata.build_creator_metadata(job, clip)

        # Dynamic profile generated without fallback to a fixed hardcoded creator
        self.assertEqual(meta["creator"], "WandererSam")
        self.assertEqual(meta["primary_hashtag"], "#WandererSam")
        self.assertEqual(meta["niche"], "IRL Streaming")
        self.assertEqual(meta["hashtags"][0], "#WandererSam")
        self.assertIn("#IRL", meta["hashtags"])
        self.assertIn("WandererSam", meta["title"])
        self.assertIn("#WandererSam", meta["title"])

    def test_validation_and_repair_purges_unrelated_creator(self):
        """10-point validation purges accidentally crossed hashtags."""
        c_info = metadata.resolve_creator_identity("AsianJeff")
        g_info = metadata.detect_game_and_niche("GTA 6")
        
        # Someone passed a dirty title and description with an unrelated creator's hashtag (#yourrage)
        dirty_title = "AsianJeff Insane Stunt #yourrage"
        dirty_desc = "AsianJeff plays GTA 6 #yourrage #AsianJeff"
        dirty_tags = ["yourrage", "AsianJeff", "GTA6"]

        is_valid, logs, verified = metadata.validate_youtube_metadata(
            dirty_title, dirty_desc, dirty_tags, c_info, g_info
        )

        self.assertFalse(is_valid)  # Detected violation
        self.assertNotIn("#yourrage", verified["title"])
        self.assertNotIn("#yourrage", verified["description"])
        self.assertNotIn("yourrage", verified["tags"])
        # Repaired should contain correct dominant tag
        self.assertIn("#AsianJeff", verified["title"])
        self.assertIn("#AsianJeff", verified["description"])
        self.assertEqual(verified["tags"][0], "AsianJeff")

    def test_validation_length_limits(self):
        """Title <= 100 chars and Description <= 4900 chars strictly enforced."""
        c_info = metadata.resolve_creator_identity("Technoblade")
        g_info = metadata.detect_game_and_niche("Minecraft")

        long_title = "Technoblade " + ("A" * 120) + " #Technoblade"
        long_desc = "Technoblade " + ("B" * 5500)

        is_valid, logs, verified = metadata.validate_youtube_metadata(
            long_title, long_desc, ["Technoblade"], c_info, g_info
        )

        self.assertLessEqual(len(verified["title"]), 100)
        self.assertLessEqual(len(verified["description"]), 4900)
        self.assertIn("#Technoblade", verified["title"])


if __name__ == "__main__":
    unittest.main()
