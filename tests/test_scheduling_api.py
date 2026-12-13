"""Tests for Phase C: REST API Endpoints and Bulk Scheduling.

Covers:
- Authentication & Gate enforcement
- User ownership & multi-user isolation
- GET /api/posts (filtering, search, month/year, pagination, envelope, headers)
- GET /api/posts/{pid}
- POST /api/posts (validation, timestamps, accounts, modes, duplicates)
- PUT /api/posts/{pid} (editing, draft promotion, rescheduling, state transitions)
- DELETE /api/posts/{pid} (safe deletion, external video protection note)
- POST /api/posts/{pid}/publish_now (concurrency, duplicate prevention)
- POST /api/posts/bulk (staggered intervals, explicit timestamps, partial failures)
- YouTube native scheduling (Mode B) API behavior
- Backward compatibility for actions (/cancel, /retry)
"""
import os
import sys
import time
import json
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Set up test environment before importing ClipFlow
TEMP_DIR = tempfile.mkdtemp(prefix="pc-test-sched-api-")
os.environ["CLIPFLOW_DATA"] = TEMP_DIR
os.environ.update(
    DATABASE_URL="",
    CLIPFLOW_ACCOUNTS="1",
    CLIPFLOW_PUBLIC_URL="https://clips.example.com",
    CLIPFLOW_VERIFY_EMAIL="0"
)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from studio import accounts, auth, config, ctx, db, jobs, posting, server
from studio.accounts import YouTubeUploadResult

db.init()


class TestSchedulingAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orig_accounts = config.ACCOUNTS
        cls.orig_public_url = config.PUBLIC_URL
        cls.orig_data_dir = config.DATA_DIR

        config.ACCOUNTS = True
        config.PUBLIC_URL = "http://testserver"

        # Create two test users: Alice (primary) and Bob (secondary)
        run_id = secrets.token_hex(4)
        cls.alice, _ = auth._create(f"alice_{run_id}@example.com", f"alice_{run_id}", password_hash="secret")
        cls.bob, _ = auth._create(f"bob_{run_id}@example.com", f"bob_{run_id}", password_hash="secret")

        cls.base_url = "http://testserver"
        cls.headers_origin = {"Origin": cls.base_url}

        # Client for Alice
        cls.client_alice = TestClient(server.app, base_url=cls.base_url, follow_redirects=False)
        cls.client_alice.cookies.set(auth.COOKIE, auth.start_session(cls.alice.id))

        # Client for Bob
        cls.client_bob = TestClient(server.app, base_url=cls.base_url, follow_redirects=False)
        cls.client_bob.cookies.set(auth.COOKIE, auth.start_session(cls.bob.id))

        # Unauthenticated client
        cls.client_anon = TestClient(server.app, base_url=cls.base_url, follow_redirects=False)

    @classmethod
    def tearDownClass(cls):
        config.ACCOUNTS = cls.orig_accounts
        config.PUBLIC_URL = cls.orig_public_url

    def setUp(self):
        # Reset posts before each test
        with posting._lock:
            posting._posts.clear()
            posting._save()

        # Set up Alice's workspace with a mock job, clip, and accounts
        with ctx.as_user(self.alice.id):
            self.job_dir = Path(TEMP_DIR) / "alice_job_001"
            (self.job_dir / "clips").mkdir(parents=True, exist_ok=True)
            clip_file = self.job_dir / "clips" / "clip_0.mp4"
            clip_file.write_bytes(b"\x00" * 1024)

            self.alice_job = {
                "id": "job_alice_001",
                "user": self.alice.id,
                "dir": str(self.job_dir),
                "creator": "c_alice",
                "clips": [
                    {
                        "id": "c_001",
                        "title": "Alice Viral Clip 1",
                        "hook": "Hook 1",
                        "description": "Awesome clip description",
                        "hashtags": ["viral", "funny"],
                        "file": "clip_0.mp4",
                        "status": "done",
                        "score": 92
                    },
                    {
                        "id": "c_002",
                        "title": "Alice Viral Clip 2",
                        "hook": "Hook 2",
                        "description": "Second viral clip",
                        "hashtags": ["comedy"],
                        "file": "clip_0.mp4",
                        "status": "done",
                        "score": 85
                    },
                    {
                        "id": "c_003",
                        "title": "Alice In-Progress Clip",
                        "hook": "Rendering",
                        "file": "clip_0.mp4",
                        "status": "rendering",
                        "score": 70
                    }
                ]
            }
            jobs._jobs[self.alice_job["id"]] = self.alice_job

            # Add connected accounts for Alice
            self.alice_yt_acc = {
                "id": "acc_yt_alice",
                "platform": "youtube",
                "name": "Alice YouTube",
                "added": time.time(),
                "token": "yt_token_123"
            }
            self.alice_tt_acc = {
                "id": "acc_tt_alice",
                "platform": "tiktok",
                "name": "Alice TikTok",
                "added": time.time(),
                "token": "tt_token_123"
            }
            accounts._put(self.alice_yt_acc)
            accounts._put(self.alice_tt_acc)

        # Set up Bob's workspace with Bob's job & account
        with ctx.as_user(self.bob.id):
            self.bob_job_dir = Path(TEMP_DIR) / "bob_job_001"
            (self.bob_job_dir / "clips").mkdir(parents=True, exist_ok=True)
            bob_clip_file = self.bob_job_dir / "clips" / "bob_clip.mp4"
            bob_clip_file.write_bytes(b"\x00" * 1024)

            self.bob_job = {
                "id": "job_bob_001",
                "user": self.bob.id,
                "dir": str(self.bob_job_dir),
                "creator": "c_bob",
                "clips": [
                    {
                        "id": "c_bob_001",
                        "title": "Bob Clip",
                        "file": "bob_clip.mp4",
                        "status": "done",
                        "score": 80
                    }
                ]
            }
            jobs._jobs[self.bob_job["id"]] = self.bob_job

            self.bob_yt_acc = {
                "id": "acc_yt_bob",
                "platform": "youtube",
                "name": "Bob YouTube",
                "added": time.time(),
                "token": "bob_token"
            }
            accounts._put(self.bob_yt_acc)

    def tearDown(self):
        jobs._jobs.pop(self.alice_job["id"], None)
        jobs._jobs.pop(self.bob_job["id"], None)

    # -------------------------------------------------------------------------
    # 1. Authentication Failures
    # -------------------------------------------------------------------------
    def test_01_unauthenticated_access_rejected(self):
        """Unauthenticated requests must be denied with 401."""
        endpoints = [
            ("GET", "/api/posts"),
            ("GET", "/api/posts/some_pid"),
            ("POST", "/api/posts"),
            ("PUT", "/api/posts/some_pid"),
            ("DELETE", "/api/posts/some_pid"),
            ("POST", "/api/posts/some_pid/publish_now"),
            ("POST", "/api/posts/bulk")
        ]
        for method, path in endpoints:
            if method == "GET":
                r = self.client_anon.get(path)
            elif method == "POST":
                r = self.client_anon.post(path, json={}, headers=self.headers_origin)
            elif method == "PUT":
                r = self.client_anon.put(path, json={}, headers=self.headers_origin)
            elif method == "DELETE":
                r = self.client_anon.delete(path, headers=self.headers_origin)
            self.assertEqual(r.status_code, 401, f"{method} {path} should return 401 for anonymous client.")

    # -------------------------------------------------------------------------
    # 2. Draft Creation & Retrieval
    # -------------------------------------------------------------------------
    def test_02_create_and_get_draft_post(self):
        """Creating a draft post stores it without scheduling, retrievable via GET."""
        payload = {
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "draft": True,
            "title": "Draft Video Title",
            "description": "Draft Description",
            "tags": ["draft", "testing"],
            "privacy": "unlisted"
        }
        res = self.client_alice.post("/api/posts", json=payload, headers=self.headers_origin)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["queued"], 1)
        post = data["posts"][0]
        pid = post["id"]
        self.assertEqual(post["status"], "draft")
        self.assertEqual(post["title"], "Draft Video Title")
        self.assertEqual(post["privacy"], "unlisted")

        # GET /api/posts/{pid}
        res_single = self.client_alice.get(f"/api/posts/{pid}")
        self.assertEqual(res_single.status_code, 200)
        single_post = res_single.json()
        self.assertEqual(single_post["id"], pid)
        self.assertEqual(single_post["status"], "draft")
        self.assertTrue(len(single_post["history"]) >= 1)
        self.assertEqual(single_post["history"][0]["event"], "created")

        # GET /api/posts?status=draft
        res_list = self.client_alice.get("/api/posts?status=draft")
        self.assertEqual(res_list.status_code, 200)
        posts_list = res_list.json()
        self.assertTrue(any(p["id"] == pid for p in posts_list))

    # -------------------------------------------------------------------------
    # 3. Scheduled Post with Future Time & Timezone
    # -------------------------------------------------------------------------
    def test_03_create_scheduled_post_with_timezone(self):
        """Schedule a post with future time and custom timezone."""
        future_iso = "2026-11-25T14:30:00"  # naive, should be interpreted in America/New_York
        payload = {
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "status": "scheduled",
            "due_at": future_iso,
            "timezone": "America/New_York",
            "title": "Scheduled NY Video"
        }
        res = self.client_alice.post("/api/posts", json=payload, headers=self.headers_origin)
        self.assertEqual(res.status_code, 200)
        post = res.json()["posts"][0]
        self.assertEqual(post["status"], "scheduled")
        self.assertEqual(post["timezone"], "America/New_York")
        # Check that due_at is a future UTC timestamp
        self.assertTrue(post["due_at"] > time.time())

    # -------------------------------------------------------------------------
    # 4. Multi-User Isolation & Cross-User Protection
    # -------------------------------------------------------------------------
    def test_04_cross_user_access_strictly_isolated(self):
        """Bob cannot view, update, delete, or publish Alice's post."""
        # Alice creates a post
        with ctx.as_user(self.alice.id):
            p = posting.enqueue(
                self.alice_job, self.alice_job["clips"][0], ["acc_yt_alice"],
                status="draft", title="Alice Private Draft"
            )[0]
            alice_pid = p["id"]

        # Bob attempts GET /api/posts/{pid}
        res = self.client_bob.get(f"/api/posts/{alice_pid}")
        self.assertEqual(res.status_code, 404, "Bob must receive 404 when querying Alice's post.")

        # Bob attempts PUT /api/posts/{pid}
        res = self.client_bob.put(f"/api/posts/{alice_pid}", json={"title": "Hacked Title"}, headers=self.headers_origin)
        self.assertEqual(res.status_code, 404, "Bob must receive 404 when editing Alice's post.")

        # Bob attempts DELETE /api/posts/{pid}
        res = self.client_bob.delete(f"/api/posts/{alice_pid}", headers=self.headers_origin)
        self.assertEqual(res.status_code, 404, "Bob must receive 404 when deleting Alice's post.")

        # Bob attempts POST /api/posts/{pid}/publish_now
        res = self.client_bob.post(f"/api/posts/{alice_pid}/publish_now", headers=self.headers_origin)
        self.assertEqual(res.status_code, 404, "Bob must receive 404 when attempting publish_now on Alice's post.")

        # Alice's post should not appear in Bob's GET /api/posts
        res_bob_list = self.client_bob.get("/api/posts")
        self.assertEqual(res_bob_list.status_code, 200)
        self.assertFalse(any(p["id"] == alice_pid for p in res_bob_list.json()))

    # -------------------------------------------------------------------------
    # 5. Timestamp Validation
    # -------------------------------------------------------------------------
    def test_05_invalid_timestamps_rejected(self):
        """Past timestamps and unparseable date strings are rejected with 400."""
        # Past timestamp for scheduled post
        past_time = time.time() - 3600
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "status": "scheduled",
            "due_at": past_time
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Scheduled publication time must be in the future", res.json()["detail"])

        # Unparseable date string
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "status": "scheduled",
            "due_at": "not-a-real-date"
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid date/time format", res.json()["detail"])

    # -------------------------------------------------------------------------
    # 6. Invalid Platform / Account Combinations
    # -------------------------------------------------------------------------
    def test_06_invalid_platform_account_combinations_rejected(self):
        """Account mismatches, invalid modes, and unauthorized accounts are rejected."""
        future_time = time.time() + 7200

        # Non-existent account
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_does_not_exist",
            "due_at": future_time
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("not found or not connected", res.json()["detail"])

        # Platform mismatch (Alice's YT account requested with platform='tiktok')
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "platform": "tiktok",
            "due_at": future_time
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("is on youtube, not tiktok", res.json()["detail"])

        # YouTube native scheduling requested on TikTok account
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_tt_alice",
            "youtube_schedule_mode": "youtube_native",
            "due_at": future_time
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("YouTube native scheduling can only be used with YouTube accounts", res.json()["detail"])

        # Invalid scheduling mode
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "youtube_schedule_mode": "unsupported_mode",
            "due_at": future_time
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid youtube_schedule_mode", res.json()["detail"])

        # Clip not finished rendering
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_003",  # status: rendering
            "account": "acc_yt_alice",
            "due_at": future_time
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("not ready", res.json()["detail"])

    # -------------------------------------------------------------------------
    # 7. Draft Promotion & Rescheduling via PUT
    # -------------------------------------------------------------------------
    def test_07_draft_promotion_and_rescheduling(self):
        """Promote a draft to scheduled and reschedule publication time."""
        # 1. Create draft
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "draft": True,
            "title": "Initial Draft Title"
        }, headers=self.headers_origin)
        self.assertEqual(res.status_code, 200)
        pid = res.json()["posts"][0]["id"]

        # 2. Reschedule & promote to scheduled
        future_time = time.time() + 86400
        res_put = self.client_alice.put(f"/api/posts/{pid}", json={
            "status": "scheduled",
            "due_at": future_time,
            "title": "Promoted to Scheduled",
            "tags": ["promoted", "ready"]
        }, headers=self.headers_origin)
        self.assertEqual(res_put.status_code, 200)
        updated = res_put.json()
        self.assertEqual(updated["status"], "scheduled")
        self.assertEqual(updated["title"], "Promoted to Scheduled")
        self.assertEqual(updated["tags"], ["promoted", "ready"])
        self.assertEqual(updated["due_at"], future_time)

        # 3. Check history entries
        events = [h["event"] for h in updated["history"]]
        self.assertIn("created", events)
        self.assertIn("rescheduled", events)
        self.assertIn("promoted_from_draft_to_scheduled", events)

    # -------------------------------------------------------------------------
    # 8. Editing Restrictions on Published or Posting Posts
    # -------------------------------------------------------------------------
    def test_08_editing_restrictions_on_posted_posts(self):
        """Cannot edit a post that has already been published."""
        # Inject an already published post
        with ctx.as_user(self.alice.id):
            p = posting.enqueue(
                self.alice_job, self.alice_job["clips"][0], ["acc_yt_alice"],
                status="draft"
            )[0]
            p.update(status="posted", published_at=time.time())
            posting._save()
            pid = p["id"]

        res = self.client_alice.put(f"/api/posts/{pid}", json={"title": "New Title"}, headers=self.headers_origin)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Cannot edit a post that has already been published", res.json()["detail"])

    # -------------------------------------------------------------------------
    # 9. Cancellation and Safe Deletion
    # -------------------------------------------------------------------------
    def test_09_cancellation_and_safe_deletion(self):
        """Cancel a scheduled post, delete it, and verify external video protection."""
        future_time = time.time() + 7200
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "status": "scheduled",
            "due_at": future_time
        }, headers=self.headers_origin)
        pid = res.json()["posts"][0]["id"]

        # Cancel via legacy action endpoint
        res_cancel = self.client_alice.post(f"/api/posts/{pid}/cancel", headers=self.headers_origin)
        self.assertEqual(res_cancel.status_code, 200)

        # Verify status is cancelled
        p = self.client_alice.get(f"/api/posts/{pid}").json()
        self.assertEqual(p["status"], "cancelled")

        # Delete post
        res_del = self.client_alice.delete(f"/api/posts/{pid}", headers=self.headers_origin)
        self.assertEqual(res_del.status_code, 200)
        self.assertEqual(res_del.json()["ok"], True)

        # Subsequent GET should return 404
        self.assertEqual(self.client_alice.get(f"/api/posts/{pid}").status_code, 404)

        # Deleting a posted post returns clear external notice
        with ctx.as_user(self.alice.id):
            p2 = posting.enqueue(
                self.alice_job, self.alice_job["clips"][0], ["acc_tt_alice"],
                status="draft"
            )[0]
            p2.update(status="posted", published_at=time.time())
            posting._save()
            p2_id = p2["id"]

        res_del_posted = self.client_alice.delete(f"/api/posts/{p2_id}", headers=self.headers_origin)
        self.assertEqual(res_del_posted.status_code, 200)
        del_data = res_del_posted.json()
        self.assertEqual(del_data["ok"], True)
        self.assertEqual(del_data["external_deleted"], False)
        self.assertIn("External published video was not deleted", del_data["note"])

    # -------------------------------------------------------------------------
    # 10. Immediate Publishing (POST /publish_now)
    # -------------------------------------------------------------------------
    def test_10_immediate_publishing_and_concurrency_prevention(self):
        """Immediately publish eligible post and prevent duplicate concurrent triggers."""
        res = self.client_alice.post("/api/posts", json={
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "draft": True
        }, headers=self.headers_origin)
        pid = res.json()["posts"][0]["id"]

        with patch("studio.posting._post") as mock_post:
            res_pub = self.client_alice.post(f"/api/posts/{pid}/publish_now", headers=self.headers_origin)
            self.assertEqual(res_pub.status_code, 200)
            self.assertEqual(res_pub.json()["ok"], True)

            # Post status should now be posting
            p = self.client_alice.get(f"/api/posts/{pid}").json()
            self.assertEqual(p["status"], "posting")

            # Duplicate call while uploading must be rejected
            res_pub_again = self.client_alice.post(f"/api/posts/{pid}/publish_now", headers=self.headers_origin)
            self.assertEqual(res_pub_again.status_code, 400)
            self.assertIn("already in the process of uploading", res_pub_again.json()["detail"])

    # -------------------------------------------------------------------------
    # 11. Bulk Scheduling with Staggered Intervals
    # -------------------------------------------------------------------------
    def test_11_bulk_scheduling_staggered_intervals(self):
        """Bulk schedule multiple clips with automatic staggered interval calculation."""
        start_time = time.time() + 3600
        interval_min = 60  # 1 hour gap

        bulk_payload = {
            "start_due_at": start_time,
            "interval_minutes": interval_min,
            "accounts": ["acc_yt_alice"],
            "items": [
                {"job": "job_alice_001", "clip": "c_001", "title": "Bulk Clip 1"},
                {"job": "job_alice_001", "clip": "c_002", "title": "Bulk Clip 2"}
            ]
        }
        res = self.client_alice.post("/api/posts/bulk", json=bulk_payload, headers=self.headers_origin)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["all_successful"])
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["queued"], 2)
        self.assertEqual(data["successful_clips"], 2)
        self.assertEqual(data["failed_clips"], 0)

        # Check calculated due_at timestamps
        posts = data["posts"]
        self.assertAlmostEqual(posts[0]["due_at"], start_time, delta=2)
        self.assertAlmostEqual(posts[1]["due_at"], start_time + 3600, delta=2)

    def test_11b_bulk_scheduling_custom_individual_timestamps(self):
        """Bulk schedule multiple clips with custom individual due_at timestamps per clip."""
        t1 = time.time() + 1800
        t2 = time.time() + 7200  # 2 hours later (different from 60m interval)
        bulk_payload = {
            "start_due_at": t1,
            "interval_minutes": 60,
            "accounts": ["acc_yt_alice"],
            "items": [
                {"job": "job_alice_001", "clip": "c_001", "title": "Bulk Clip 1", "due_at": t1},
                {"job": "job_alice_001", "clip": "c_002", "title": "Bulk Clip 2", "due_at": t2},
            ]
        }
        res = self.client_alice.post("/api/posts/bulk", json=bulk_payload, headers=self.headers_origin)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["all_successful"])
        self.assertEqual(data["queued"], 2)
        posts = data["posts"]
        self.assertAlmostEqual(posts[0]["due_at"], t1, delta=2)
        self.assertAlmostEqual(posts[1]["due_at"], t2, delta=2)

    # -------------------------------------------------------------------------
    # 12. Partial Bulk Failures
    # -------------------------------------------------------------------------
    def test_12_bulk_scheduling_partial_failures_reported(self):
        """Partial bulk failures are accurately tracked per item."""
        start_time = time.time() + 3600
        bulk_payload = {
            "start_due_at": start_time,
            "interval_minutes": 30,
            "accounts": ["acc_yt_alice"],
            "items": [
                {"job": "job_alice_001", "clip": "c_001", "title": "Valid Clip"},
                {"job": "job_alice_001", "clip": "non_existent_clip", "title": "Invalid Clip"},
                {"job": "job_alice_001", "clip": "c_003", "title": "Rendering Clip"}
            ]
        }
        res = self.client_alice.post("/api/posts/bulk", json=bulk_payload, headers=self.headers_origin)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertFalse(data["all_successful"])
        self.assertEqual(data["total"], 3)
        self.assertEqual(data["queued"], 1)
        self.assertEqual(data["successful_clips"], 1)
        self.assertEqual(data["failed_clips"], 2)

        results = data["results"]
        self.assertTrue(results[0]["ok"])
        self.assertFalse(results[1]["ok"])
        self.assertIn("Clip 'non_existent_clip' not found", results[1]["error"])
        self.assertFalse(results[2]["ok"])
        self.assertIn("Clip is not finished rendering", results[2]["error"])

    # -------------------------------------------------------------------------
    # 13. Duplicate Prevention
    # -------------------------------------------------------------------------
    def test_13_duplicate_prevention(self):
        """Submitting the exact same clip to the same account twice returns 409 Conflict."""
        payload = {
            "job": "job_alice_001",
            "clip": "c_001",
            "account": "acc_yt_alice",
            "draft": True
        }
        res1 = self.client_alice.post("/api/posts", json=payload, headers=self.headers_origin)
        self.assertEqual(res1.status_code, 200)

        # Duplicate attempt
        res2 = self.client_alice.post("/api/posts", json=payload, headers=self.headers_origin)
        self.assertEqual(res2.status_code, 409)
        self.assertIn("already been queued or posted", res2.json()["detail"])

    # -------------------------------------------------------------------------
    # 14. YouTube Native Scheduling (Mode B) API Behavior
    # -------------------------------------------------------------------------
    def test_14_youtube_native_scheduling_behavior(self):
        """Mode B uploads video ahead of time with publishAt, flagged as native_scheduled."""
        future_time = time.time() + 7200
        mock_result = YouTubeUploadResult("yt_vid_999", "https://youtu.be/yt_vid_999", "2026-11-20T18:00:00Z")

        with patch("studio.accounts.youtube_upload", return_value=mock_result) as mock_yt_upload:
            res = self.client_alice.post("/api/posts", json={
                "job": "job_alice_001",
                "clip": "c_001",
                "account": "acc_yt_alice",
                "status": "scheduled",
                "due_at": future_time,
                "youtube_schedule_mode": "youtube_native",
                "title": "YouTube Native Premiere"
            }, headers=self.headers_origin)
            self.assertEqual(res.status_code, 200)
            mock_yt_upload.assert_called_once()

            post = res.json()["posts"][0]
            pid = post["id"]
            self.assertEqual(post["status"], "scheduled")
            self.assertEqual(post["native_scheduled"], True)
            self.assertEqual(post["remote_id"], "yt_vid_999")
            self.assertEqual(post["url"], "https://youtu.be/yt_vid_999")

            # Rescheduling a natively scheduled post is blocked
            res_put = self.client_alice.put(f"/api/posts/{pid}", json={
                "due_at": future_time + 3600
            }, headers=self.headers_origin)
            self.assertEqual(res_put.status_code, 400)
            self.assertIn("Cannot reschedule", res_put.json()["detail"])

    # -------------------------------------------------------------------------
    # 15. GET /api/posts Filtering, Pagination & Envelope
    # -------------------------------------------------------------------------
    def test_15_get_posts_filters_pagination_and_envelope(self):
        """Test GET /api/posts with status, platform, search, pagination, and envelope mode."""
        now = time.time()
        with ctx.as_user(self.alice.id):
            p1 = posting.enqueue(self.alice_job, self.alice_job["clips"][0], ["acc_yt_alice"], status="draft", title="Alpha Post")[0]
            p2 = posting.enqueue(self.alice_job, self.alice_job["clips"][1], ["acc_tt_alice"], status="draft", title="Beta Post")[0]

        # Filter by platform
        res_yt = self.client_alice.get("/api/posts?platform=youtube")
        self.assertEqual(res_yt.status_code, 200)
        self.assertEqual(len(res_yt.json()), 1)
        self.assertEqual(res_yt.json()[0]["platform"], "youtube")

        # Filter by search
        res_search = self.client_alice.get("/api/posts?search=Alpha")
        self.assertEqual(res_search.status_code, 200)
        self.assertEqual(len(res_search.json()), 1)
        self.assertEqual(res_search.json()[0]["title"], "Alpha Post")

        # Pagination with envelope=true
        res_paginated = self.client_alice.get("/api/posts?limit=1&offset=0&envelope=true")
        self.assertEqual(res_paginated.status_code, 200)
        env = res_paginated.json()
        self.assertIn("posts", env)
        self.assertIn("total", env)
        self.assertEqual(env["limit"], 1)
        self.assertEqual(env["offset"], 0)
        self.assertEqual(len(env["posts"]), 1)
        self.assertEqual(env["total"], 2)
        self.assertEqual(res_paginated.headers.get("X-Total-Count"), "2")


if __name__ == "__main__":
    unittest.main()
