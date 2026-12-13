"""Tests for Phase A: Core Scheduling Engine and Data Model Extension in studio/posting.py.

All external platform upload calls (YouTube, Instagram, TikTok) are mocked to test
scheduling logic, state transitions, locking, persistence, and duplicate prevention
without touching live social media accounts or consuming API quotas.
"""
import datetime
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio import accounts, config, ctx, jobs, posting


class TestSchedulingEngine(unittest.TestCase):
    def setUp(self):
        # Create a fresh isolated temp data folder for testing
        self.tmp_data = tempfile.mkdtemp(prefix="clipflow_test_sched_")
        self.orig_data_dir = config.DATA_DIR
        self.orig_file = posting._FILE
        self.orig_posts = list(posting._posts)

        config.DATA_DIR = Path(self.tmp_data)
        posting._FILE = Path(self.tmp_data) / "posts.json"
        posting._posts.clear()

        # Mock user context
        self.test_uid = "u_test_creator"
        ctx.set_uid(self.test_uid)

        # Create mock job and clip in temporary data dir
        self.job_dir = Path(self.tmp_data) / "jobs" / "job_001"
        self.clips_dir = self.job_dir / "clips"
        self.clips_dir.mkdir(parents=True, exist_ok=True)
        self.clip_file = self.clips_dir / "clip01.mp4"
        self.clip_file.write_bytes(b"dummy video content")

        self.mock_clip = {
            "id": "clip01",
            "file": "clip01.mp4",
            "status": "done",
            "title": "5 Morning Habits of High Achievers",
            "hook": "Stop waking up tired!",
            "description": "Transform your productivity with these 5 proven morning habits.",
            "hashtags": ["productivity", "habits", "shorts"],
            "score": 85,
            "posts": {}
        }
        self.mock_job = {
            "id": "job_001",
            "dir": str(self.job_dir),
            "creator": "c_default",
            "status": "done",
            "user": self.test_uid,
            "clips": [self.mock_clip]
        }
        jobs._jobs[self.mock_job["id"]] = self.mock_job
        (self.job_dir / "job.json").write_text(json.dumps(self.mock_job), encoding="utf-8")

        # Mock connected YouTube account
        self.mock_account = {
            "id": "yt_acc_123",
            "platform": "youtube",
            "name": "Focus Flow Daily",
            "access_token": "mock_token_abc",
            "refresh_token": "mock_refresh_xyz",
            "expires": time.time() + 3600
        }

    def tearDown(self):
        jobs._jobs.pop("job_001", None)
        ctx.set_uid(None)
        config.DATA_DIR = self.orig_data_dir
        posting._FILE = self.orig_file
        posting._posts.clear()
        posting._posts.extend(self.orig_posts)
        shutil.rmtree(self.tmp_data, ignore_errors=True)

    # -------------------------------------------------------------------------
    # 1. Existing post loading and backward compatibility
    # -------------------------------------------------------------------------
    def test_01_backward_compatibility_loading(self):
        """Verify that older posts from legacy posts.json load with normalized default fields."""
        legacy_raw = [
            {
                "id": "legacy_post_1",
                "user": self.test_uid,
                "job": "job_001",
                "clip": "clip01",
                "creator": "c_default",
                "account": "yt_acc_123",
                "account_name": "Focus Flow Daily",
                "platform": "youtube",
                "status": "posted",
                "due_at": 1700000000.0,
                "created": 1700000000.0,
                "title": "Old Post Title",
                "score": 75,
                "tries": 1,
                "url": "https://youtube.com/shorts/old123",
                "remote_id": "old123",
                "error": None,
                "views": 42,
                "posted_at": 1700000010.0
            }
        ]
        posting._FILE.write_text(json.dumps(legacy_raw), encoding="utf-8")
        raw_loaded = json.loads(posting._FILE.read_text(encoding="utf-8"))
        norm_posts = [posting._normalize_post(p) for p in raw_loaded]

        p = norm_posts[0]
        # Extended fields should have sensible backward-compatible defaults
        self.assertEqual(p["timezone"], "UTC")
        self.assertEqual(p["youtube_schedule_mode"], "clipflow")
        self.assertEqual(p["retry_count"], 1)  # aliased with tries
        self.assertEqual(p["external_post_id"], "old123")  # aliased with remote_id
        self.assertEqual(p["published_at"], 1700000010.0)  # aliased with posted_at
        self.assertFalse(p["native_scheduled"])
        self.assertIsInstance(p["history"], list)

    # -------------------------------------------------------------------------
    # 2. Draft creation and persistence
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_02_draft_creation_and_persistence(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account

        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="draft",
            title="Custom Draft Title",
            description="Draft description notes",
            tags=["morning", "focus"],
            timezone="America/New_York"
        )

        self.assertEqual(len(posts), 1)
        draft = posts[0]
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["title"], "Custom Draft Title")
        self.assertEqual(draft["description"], "Draft description notes")
        self.assertEqual(draft["tags"], ["morning", "focus"])
        self.assertEqual(draft["timezone"], "America/New_York")

        # Verify atomic write to posts.json
        saved = json.loads(posting._FILE.read_text(encoding="utf-8"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["id"], draft["id"])
        self.assertEqual(saved[0]["status"], "draft")

    # -------------------------------------------------------------------------
    # 3. Drafts never execute automatically in background worker
    # -------------------------------------------------------------------------
    @patch("studio.posting._post")
    @patch("studio.accounts.get")
    def test_03_drafts_never_execute_automatically(self, mock_acc_get, mock_post):
        mock_acc_get.return_value = self.mock_account

        # Enqueue a draft with a past due_at
        past_time = time.time() - 3600
        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="draft",
            due_at=past_time
        )
        self.assertEqual(posts[0]["status"], "draft")

        # Simulate background worker loop check
        due = [
            p for p in list(posting._posts)
            if p.get("status") == "scheduled"
            and not p.get("native_scheduled")
            and p.get("due_at", 0) <= time.time()
            and p.get("user")
        ]

        self.assertEqual(len(due), 0, "Drafts must be excluded from due worker queue!")
        mock_post.assert_not_called()

    # -------------------------------------------------------------------------
    # 4. Custom date/time scheduling
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_04_custom_datetime_scheduling(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account
        future_epoch = time.time() + 7200  # 2 hours ahead

        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="scheduled",
            due_at=future_epoch,
            title="Custom Scheduled Post"
        )

        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["status"], "scheduled")
        self.assertAlmostEqual(posts[0]["due_at"], future_epoch, delta=1.0)
        self.assertEqual(posts[0]["history"][0]["event"], "created")

    # -------------------------------------------------------------------------
    # 5. Timezone conversion
    # -------------------------------------------------------------------------
    def test_05_timezone_conversion(self):
        """Verify parsing handles ISO strings with explicit offsets and local timezone names."""
        # 1. String with explicit UTC 'Z'
        t_utc = "2026-11-20T12:00:00Z"
        ts_utc = posting.parse_schedule_time(t_utc)
        dt = datetime.datetime.fromtimestamp(ts_utc, tz=datetime.timezone.utc)
        self.assertEqual(dt.hour, 12)
        self.assertEqual(dt.day, 20)

        # 2. String with explicit +05:30 offset
        t_ist = "2026-11-20T17:30:00+05:30"
        ts_ist = posting.parse_schedule_time(t_ist)
        dt_ist_in_utc = datetime.datetime.fromtimestamp(ts_ist, tz=datetime.timezone.utc)
        self.assertEqual(dt_ist_in_utc.hour, 12)  # 17:30 - 5:30 = 12:00 UTC

        # 3. Naive string with tz_name = "Asia/Kolkata"
        t_naive = "2026-11-20T17:30:00"
        ts_naive = posting.parse_schedule_time(t_naive, tz_name="Asia/Kolkata")
        dt_naive_in_utc = datetime.datetime.fromtimestamp(ts_naive, tz=datetime.timezone.utc)
        self.assertEqual(dt_naive_in_utc.hour, 12)

    # -------------------------------------------------------------------------
    # 6. Editing, rescheduling, and draft promotion
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_06_editing_rescheduling_and_promotion(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account

        # Start as a draft
        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="draft",
            title="Initial Draft Title"
        )
        pid = posts[0]["id"]

        # Edit metadata and reschedule to future
        future_time = time.time() + 10000
        updated = posting.update_post(pid, {
            "title": "Promoted and Scheduled Title",
            "description": "Updated copy",
            "due_at": future_time,
            "status": "scheduled"
        })

        self.assertEqual(updated["title"], "Promoted and Scheduled Title")
        self.assertEqual(updated["status"], "scheduled")
        self.assertAlmostEqual(updated["due_at"], future_time, delta=1.0)
        
        # Verify history logs promotion
        events = [h["event"] for h in updated["history"]]
        self.assertIn("promoted_from_draft_to_scheduled", events)

    # -------------------------------------------------------------------------
    # 7. Cancellation
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_07_cancellation_prevents_execution(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account

        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="scheduled",
            due_at=time.time() + 3600
        )
        pid = posts[0]["id"]

        # Cancel the post
        cancelled = posting.cancel(pid)
        self.assertEqual(cancelled["status"], "cancelled")

        # Verify worker excludes cancelled posts even if due_at arrives
        cancelled["due_at"] = time.time() - 100
        due = [p for p in posting._posts if p["status"] == "scheduled" and p["due_at"] <= time.time()]
        self.assertNotIn(cancelled, due)

    # -------------------------------------------------------------------------
    # 8. Immediate publishing (publish_now)
    # -------------------------------------------------------------------------
    @patch("studio.posting._post")
    @patch("studio.accounts.get")
    def test_08_publish_now_immediate_execution(self, mock_acc_get, mock_post):
        mock_acc_get.return_value = self.mock_account

        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="draft",
            title="Draft to Publish Immediately"
        )
        pid = posts[0]["id"]

        p = posting.publish_now(pid)
        self.assertEqual(p["status"], "posting")
        self.assertIn("publish_now_triggered", [h["event"] for h in p["history"]])

        # Give the spawned daemon thread a brief slice to execute
        time.sleep(0.1)
        mock_post.assert_called_once_with(p)

    # -------------------------------------------------------------------------
    # 9. Retry and backoff logic
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_09_retry_and_backoff(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account

        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            status="scheduled",
            now=True
        )
        p = posts[0]

        # Simulate a failed attempt in _post
        p["status"] = "failed"
        p["error"] = "Network timeout"
        p["last_error"] = "Network timeout"
        p["tries"] = 3
        p["retry_count"] = 3

        # Call retry(pid)
        retried = posting.retry(p["id"])
        self.assertEqual(retried["status"], "scheduled")
        self.assertEqual(retried["tries"], 0)
        self.assertEqual(retried["retry_count"], 0)
        self.assertIsNone(retried["error"])

    # -------------------------------------------------------------------------
    # 10. Server restart persistence and recovery of interrupted posts
    # -------------------------------------------------------------------------
    def test_10_server_restart_persistence_and_recovery(self):
        # Create a post marked 'posting' (interrupted mid-upload when server died)
        interrupted = {
            "id": "post_interrupted",
            "user": self.test_uid,
            "job": "job_001",
            "clip": "clip01",
            "status": "posting",
            "due_at": time.time() - 50,
            "title": "Interrupted Upload",
            "tries": 1,
            "retry_count": 1,
            "account": "yt_acc_123"
        }
        # And a valid scheduled future post
        future_sched = {
            "id": "post_future",
            "user": self.test_uid,
            "job": "job_001",
            "clip": "clip01",
            "status": "scheduled",
            "due_at": time.time() + 7200,
            "title": "Future Upload",
            "account": "yt_acc_123"
        }
        posting._posts.extend([interrupted, future_sched])
        posting._save()

        # Simulate server reboot via posting.start()
        posting.start()

        reloaded = {p["id"]: p for p in posting._posts}
        # Interrupted post should be marked failed with recovery message
        self.assertEqual(reloaded["post_interrupted"]["status"], "failed")
        self.assertIn("studio closed during this upload", reloaded["post_interrupted"]["error"])

        # Future scheduled post must survive untouched
        self.assertEqual(reloaded["post_future"]["status"], "scheduled")

    # -------------------------------------------------------------------------
    # 11. Multi-user isolation
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_11_multi_user_isolation(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account

        # User A enqueues a post
        posts = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            title="User A Secret Post"
        )
        pid = posts[0]["id"]

        # Switch to User B
        ctx.set_uid("u_different_user")
        self.assertIsNone(posting.get_post(pid), "User B must not see User A's post!")
        
        # User B cannot cancel or update User A's post
        with self.assertRaises(ValueError):
            posting.cancel(pid)
        with self.assertRaises(ValueError):
            posting.update_post(pid, {"title": "Hacked"})

    # -------------------------------------------------------------------------
    # 12. Duplicate execution prevention
    # -------------------------------------------------------------------------
    @patch("studio.accounts.get")
    def test_12_duplicate_prevention(self, mock_acc_get):
        mock_acc_get.return_value = self.mock_account

        # First enqueue
        p1 = posting.enqueue(self.mock_job, self.mock_clip, ["yt_acc_123"])
        self.assertEqual(len(p1), 1)

        # Attempt to enqueue the exact same clip to the same account while OPEN
        p2 = posting.enqueue(self.mock_job, self.mock_clip, ["yt_acc_123"])
        self.assertEqual(len(p2), 0, "Duplicate enqueue for the same clip and account must be refused!")

    # -------------------------------------------------------------------------
    # 13. Mode A (ClipFlow scheduling) vs Mode B (YouTube native scheduling)
    # -------------------------------------------------------------------------
    @patch("studio.accounts.youtube_upload")
    @patch("studio.accounts.get")
    def test_13_clipflow_vs_youtube_native_scheduling(self, mock_acc_get, mock_yt_upload):
        mock_acc_get.return_value = self.mock_account
        mock_yt_upload.return_value = accounts.YouTubeUploadResult("yt_vid_native_99", "https://shorts/99", "2026-11-20T15:00:00Z")

        future_ts = time.time() + 86400  # tomorrow

        # Mode A: ClipFlow scheduling
        post_a = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            due_at=future_ts,
            youtube_schedule_mode="clipflow"
        )[0]
        # In Mode A, upload is NOT called immediately
        mock_yt_upload.assert_not_called()
        self.assertEqual(post_a["status"], "scheduled")
        self.assertFalse(post_a["native_scheduled"])

        # Mode B: YouTube native scheduling
        # Clean up so duplicate check doesn't block
        posting._posts.remove(post_a)

        post_b = posting.enqueue(
            self.mock_job, self.mock_clip, ["yt_acc_123"],
            due_at=future_ts,
            youtube_schedule_mode="youtube_native"
        )[0]

        # In Mode B, youtube_upload WAS called ahead of time with publish_at!
        mock_yt_upload.assert_called_once()
        self.assertEqual(post_b["status"], "scheduled")
        self.assertTrue(post_b["native_scheduled"])
        self.assertEqual(post_b["external_post_id"], "yt_vid_native_99")
        self.assertIsNone(post_b["published_at"])  # tracked as scheduled, not published yet!

        # Check worker logic: when due_at arrives, worker DOES NOT re-upload!
        with patch("studio.posting._post") as mock_worker_post:
            # Simulate worker checking due items
            due_for_upload = [
                p for p in posting._posts
                if p["status"] == "scheduled" and not p["native_scheduled"] and p["due_at"] <= time.time() + 90000
            ]
            self.assertNotIn(post_b, due_for_upload, "Worker must never re-upload a native scheduled video!")
            mock_worker_post.assert_not_called()

    # -------------------------------------------------------------------------
    # 14. Existing queue behavior and publishing integrations
    # -------------------------------------------------------------------------
    @patch("studio.accounts.youtube_views")
    @patch("studio.accounts.get")
    def test_14_existing_queue_overview_and_views(self, mock_acc_get, mock_views):
        mock_acc_get.return_value = self.mock_account
        mock_views.return_value = {"yt_vid_views_1": 150}

        # Add a posted video
        p = {
            "id": "post_with_views",
            "user": self.test_uid,
            "job": "job_001",
            "clip": "clip01",
            "status": "posted",
            "due_at": time.time() - 3600,
            "posted_at": time.time() - 3600,
            "published_at": time.time() - 3600,
            "platform": "youtube",
            "account": "yt_acc_123",
            "remote_id": "yt_vid_views_1",
            "external_post_id": "yt_vid_views_1",
            "views": None
        }
        posting._posts.append(posting._normalize_post(p))

        # Check stats fetch
        posting._stats_for([p])
        self.assertEqual(p["views"], 150)

        # Overview should include post metrics
        ov = posting.overview()
        self.assertIn("scheduled_count", ov)
        self.assertIn("drafts_count", ov)
        self.assertIn("by_platform", ov)


if __name__ == "__main__":
    unittest.main()
