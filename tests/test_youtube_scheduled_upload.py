"""Tests for YouTube Native Scheduled Upload Support in studio/accounts.py."""
import datetime
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio import accounts


class TestYouTubeScheduledUpload(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.test_video = Path(self.tmp_dir.name) / "test_clip.mp4"
        self.test_video.write_bytes(b"fake video data 12345")
        self.mock_acc = {
            "id": "yt_test_channel",
            "platform": "youtube",
            "name": "Test Channel",
            "access_token": "valid_access_token_123",
            "refresh_token": "valid_refresh_token_456",
            "expires": time.time() + 3600
        }

    def tearDown(self):
        self.tmp_dir.cleanup()

    # 1. Existing immediate YouTube upload compatibility
    @patch("studio.accounts.httpx.put")
    @patch("studio.accounts.httpx.post")
    def test_immediate_upload_compatibility(self, mock_post, mock_put):
        # Mock initiate resumable upload
        mock_init = MagicMock()
        mock_init.status_code = 200
        mock_init.headers = {"Location": "https://www.googleapis.com/upload/session/123"}
        mock_post.return_value = mock_init

        # Mock video chunk upload
        mock_done = MagicMock()
        mock_done.status_code = 200
        mock_done.json.return_value = {
            "id": "yt_video_001",
            "snippet": {"title": "Immediate Clip"},
            "status": {"privacyStatus": "public"}
        }
        mock_put.return_value = mock_done

        # Call with existing signature (no publish_at)
        res = accounts.youtube_upload(
            self.mock_acc, self.test_video, "Immediate Clip", "Description text", ["tag1", "tag2"], "public"
        )

        # Verify tuple unpacking works exactly as existing callers expect
        video_id, url = res
        self.assertEqual(video_id, "yt_video_001")
        self.assertEqual(url, "https://www.youtube.com/shorts/yt_video_001")
        self.assertIsNone(res.scheduled_at)

        # Verify metadata sent to YouTube
        init_call = mock_post.call_args
        sent_json = init_call.kwargs["json"]
        self.assertEqual(sent_json["snippet"]["title"], "Immediate Clip")
        self.assertEqual(sent_json["status"]["privacyStatus"], "public")
        self.assertNotIn("publishAt", sent_json["status"])

    # 2. Scheduled upload metadata & RFC 3339 UTC conversion
    @patch("studio.accounts.httpx.put")
    @patch("studio.accounts.httpx.post")
    def test_scheduled_upload_metadata_and_format(self, mock_post, mock_put):
        future_ts = time.time() + 86400  # tomorrow
        dt_utc = datetime.datetime.fromtimestamp(future_ts, tz=datetime.timezone.utc)
        expected_rfc3339 = dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

        mock_init = MagicMock()
        mock_init.status_code = 200
        mock_init.headers = {"Location": "https://www.googleapis.com/upload/session/456"}
        mock_post.return_value = mock_init

        mock_done = MagicMock()
        mock_done.status_code = 200
        mock_done.json.return_value = {
            "id": "yt_scheduled_002",
            "status": {
                "privacyStatus": "private",
                "publishAt": expected_rfc3339
            }
        }
        mock_put.return_value = mock_done

        res = accounts.youtube_upload(
            self.mock_acc, self.test_video, "Scheduled Clip", "Scheduled desc", ["shorts"], "public",
            publish_at=future_ts
        )

        video_id, url = res
        self.assertEqual(video_id, "yt_scheduled_002")
        self.assertEqual(url, "https://www.youtube.com/shorts/yt_scheduled_002")
        self.assertEqual(res.scheduled_at, expected_rfc3339)

        # Verify YouTube Data API payload: privacyStatus MUST be private when scheduled
        sent_json = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent_json["status"]["privacyStatus"], "private")
        self.assertEqual(sent_json["status"]["publishAt"], expected_rfc3339)

    # 3. Privacy status override when publishAt is provided
    @patch("studio.accounts.httpx.put")
    @patch("studio.accounts.httpx.post")
    def test_enforces_private_privacy_status_when_scheduled(self, mock_post, mock_put):
        future_iso = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

        mock_init = MagicMock(status_code=200, headers={"Location": "https://test.upload"})
        mock_post.return_value = mock_init
        mock_done = MagicMock(status_code=200)
        mock_done.json.return_value = {"id": "vid_priv", "status": {"privacyStatus": "private", "publishAt": future_iso}}
        mock_put.return_value = mock_done

        # Caller asks for "unlisted", but specifies publish_at
        accounts.youtube_upload(
            self.mock_acc, self.test_video, "Title", "Desc", [], "unlisted", publish_at=future_iso
        )

        sent_json = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent_json["status"]["privacyStatus"], "private")
        self.assertEqual(sent_json["status"]["publishAt"], future_iso)

    # 4. Input types: timezone-aware datetime & string with offset
    def test_format_publish_at_various_valid_inputs(self):
        # 1. Float timestamp
        now = time.time()
        t1 = now + 7200
        res1 = accounts.format_publish_at(t1)
        self.assertTrue(res1.endswith("Z"))

        # 2. Timezone-aware datetime (UTC)
        t2 = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5)
        res2 = accounts.format_publish_at(t2)
        self.assertEqual(res2, t2.strftime("%Y-%m-%dT%H:%M:%SZ"))

        # 3. Timezone-aware datetime with non-UTC offset (+05:30)
        tz_ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        t3 = datetime.datetime.now(tz_ist) + datetime.timedelta(hours=3)
        res3 = accounts.format_publish_at(t3)
        self.assertTrue(res3.endswith("Z"))
        expected_utc = t3.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(res3, expected_utc)

        # 4. String with 'Z'
        t4_str = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        res4 = accounts.format_publish_at(t4_str)
        self.assertEqual(res4, t4_str)

        # 5. String with offset e.g. +02:00
        t5_dt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)
        t5_offset_dt = t5_dt.astimezone(datetime.timezone(datetime.timedelta(hours=2)))
        t5_str = t5_offset_dt.strftime("%Y-%m-%dT%H:%M:%S+02:00")
        res5 = accounts.format_publish_at(t5_str)
        self.assertEqual(res5, t5_dt.strftime("%Y-%m-%dT%H:%M:%SZ"))

    # 5. Invalid, past, and ambiguous timestamps rejection
    def test_rejects_past_and_ambiguous_timestamps(self):
        # Past timestamp
        with self.assertRaises(ValueError) as ctx_err:
            accounts.format_publish_at(time.time() - 3600)
        self.assertIn("must be at least 1 minute in the future", str(ctx_err.exception))

        # Too close to now (< 60s)
        with self.assertRaises(ValueError) as ctx_err:
            accounts.format_publish_at(time.time() + 30)
        self.assertIn("must be at least 1 minute in the future", str(ctx_err.exception))

        # Timezone-naive datetime
        naive_dt = datetime.datetime.now() + datetime.timedelta(days=1)
        with self.assertRaises(ValueError) as ctx_err:
            accounts.format_publish_at(naive_dt)
        self.assertIn("must be timezone-aware", str(ctx_err.exception))

        # Timezone-naive string without Z or offset
        naive_str = "2026-12-01T14:30:00"
        with self.assertRaises(ValueError) as ctx_err:
            accounts.format_publish_at(naive_str)
        self.assertIn("Ambiguous timestamp", str(ctx_err.exception))

        # Empty string
        with self.assertRaises(ValueError):
            accounts.format_publish_at("   ")

        # Invalid type
        with self.assertRaises(TypeError):
            accounts.format_publish_at(["not", "a", "date"])

    # 6. YouTube API confirmation validation
    @patch("studio.accounts.httpx.put")
    @patch("studio.accounts.httpx.post")
    def test_raises_when_youtube_does_not_confirm_scheduled_status(self, mock_post, mock_put):
        future_iso = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

        mock_init = MagicMock(status_code=200, headers={"Location": "https://test.upload"})
        mock_post.return_value = mock_init

        # YouTube returned video id, but status is missing publishAt
        mock_done = MagicMock(status_code=200)
        mock_done.json.return_value = {
            "id": "vid_unconfirmed",
            "status": {"privacyStatus": "private"}  # missing publishAt!
        }
        mock_put.return_value = mock_done

        with self.assertRaises(RuntimeError) as ctx_err:
            accounts.youtube_upload(
                self.mock_acc, self.test_video, "Test", "Desc", [], "private", publish_at=future_iso
            )
        self.assertIn("did not confirm scheduled publication", str(ctx_err.exception))

    # 7. Upload HTTP failure handling
    @patch("studio.accounts.httpx.post")
    def test_handles_initiate_http_error(self, mock_post):
        mock_err = MagicMock(status_code=403, text="The user has exceeded upload quota.")
        mock_post.return_value = mock_err

        with self.assertRaises(RuntimeError) as ctx_err:
            accounts.youtube_upload(self.mock_acc, self.test_video, "Title", "Desc", [], "public")
        self.assertIn("Starting the YouTube upload failed (403)", str(ctx_err.exception))

    @patch("studio.accounts.httpx.put")
    @patch("studio.accounts.httpx.post")
    def test_handles_chunk_put_http_error(self, mock_post, mock_put):
        mock_init = MagicMock(status_code=200, headers={"Location": "https://upload.session"})
        mock_post.return_value = mock_init

        mock_err = MagicMock(status_code=500, text="Internal backend error during media upload")
        mock_put.return_value = mock_err

        with self.assertRaises(RuntimeError) as ctx_err:
            accounts.youtube_upload(self.mock_acc, self.test_video, "Title", "Desc", [], "public")
        self.assertIn("Uploading to YouTube failed (500)", str(ctx_err.exception))

    # 8. OAuth token auto-refresh behavior
    @patch("studio.accounts._put")
    @patch("studio.accounts.app_keys")
    @patch("studio.accounts.httpx.post")
    def test_token_auto_refresh_when_expired(self, mock_post, mock_app_keys, mock_put):
        expired_acc = {
            "id": "yt_expired",
            "platform": "youtube",
            "name": "Expired Acc",
            "access_token": "old_token",
            "refresh_token": "refresh_secret_123",
            "expires": time.time() - 100  # expired
        }
        mock_app_keys.return_value = ("google_client_id", "google_client_secret")

        mock_tok_resp = MagicMock(status_code=200)
        mock_tok_resp.json.return_value = {
            "access_token": "freshly_minted_token_789",
            "expires_in": 3600
        }
        mock_post.return_value = mock_tok_resp

        tok = accounts._yt_token(expired_acc)

        self.assertEqual(tok, "freshly_minted_token_789")
        self.assertEqual(expired_acc["access_token"], "freshly_minted_token_789")
        self.assertGreater(expired_acc["expires"], time.time())
        mock_put.assert_called_once_with(expired_acc)


if __name__ == "__main__":
    unittest.main()
