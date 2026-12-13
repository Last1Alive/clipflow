"""ClipFlow Video Downloader Engine
Uses ClipFlow's core media ingestion technology (media.info, media.preview, media.download).
Supports YouTube, Instagram (Reels & Posts), TikTok, Twitch, Kick, Twitter/X.
Provides URL inspection, quality selection (Best, 1080p, 720p, 480p, Audio MP3),
background downloads with live progress tracking, and file streaming.
"""
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from . import config, ctx, media

# In-memory download task state: task_id -> task_dict
_DOWNLOADS: Dict[str, Dict[str, Any]] = {}
_LOCK = threading.RLock()


def _downloads_dir(uid: str) -> Path:
    p = config.user_dir(uid) / "downloads"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _safe_name(name: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]', "", name).strip()
    return cleaned[:100] or "video"


def detect_platform(url: str) -> str:
    h = (urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
    if "youtube" in h or h == "youtu.be":
        return "YouTube"
    if "instagram" in h or "instagr.am" in h:
        return "Instagram"
    if "tiktok" in h:
        return "TikTok"
    if "twitter" in h or h == "x.com":
        return "Twitter / X"
    if "twitch" in h:
        return "Twitch"
    if "kick" in h:
        return "Kick"
    return "Web Video"


def _fmt_duration(sec: Optional[int]) -> str:
    if not sec or sec <= 0:
        return ""
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def inspect_video(url: str) -> Dict[str, Any]:
    """Inspects a video URL using ClipFlow's core media.info engine to retrieve metadata and available formats."""
    raw_url = url.strip()
    if not raw_url:
        raise ValueError("Please paste a video link.")
    if "://" not in raw_url:
        raw_url = "https://" + raw_url

    platform = detect_platform(raw_url)

    # Use media.info with full details
    try:
        info = media.info(raw_url, full_details=True)
    except Exception as e:
        err = str(e)
        if "login" in err.lower() or "private" in err.lower() or "empty media" in err.lower():
            raise ValueError(f"This {platform} video is private or restricted. Make sure it is public.")
        raise ValueError(f"Could not open {platform} video: {err[:180]}")

    title = info.get("title") or f"{platform} Video"
    uploader = info.get("uploader") or platform
    thumbnail = info.get("thumbnail") or ""
    duration_sec = info.get("duration") or 0
    duration_str = _fmt_duration(duration_sec)

    # Inspect available heights from raw formats
    heights = set()
    for f in info.get("formats_raw", []):
        h = f.get("height")
        if isinstance(h, int) and h > 0:
            heights.add(h)

    formats = [
        {
            "id": "best",
            "label": "Best Quality",
            "sub": f"Original / {max(heights)}p" if heights else "Original / 1080p+",
            "quality": f"{max(heights)}p" if heights else "Best",
            "badge": "Recommended"
        }
    ]

    if any(h >= 1080 for h in heights):
        formats.append({
            "id": "1080",
            "label": "1080p Full HD",
            "sub": "Crisp 1080p high definition",
            "quality": "1080p",
            "badge": "1080p"
        })

    if any(h >= 720 for h in heights):
        formats.append({
            "id": "720",
            "label": "720p HD",
            "sub": "Fast download, high compatibility",
            "quality": "720p",
            "badge": "720p"
        })

    formats.append({
        "id": "480",
        "label": "480p SD",
        "sub": "Lightweight, data saver",
        "quality": "480p",
        "badge": "480p"
    })

    formats.append({
        "id": "audio",
        "label": "MP3 Audio",
        "sub": "High quality sound extraction",
        "quality": "Audio",
        "badge": "Audio"
    })

    return {
        "url": raw_url,
        "platform": platform,
        "title": title,
        "uploader": uploader,
        "thumbnail": thumbnail,
        "duration": duration_str,
        "duration_sec": duration_sec,
        "formats": formats
    }


def _save_task(task: Dict[str, Any]):
    uid = task.get("user")
    did = task.get("id")
    if not uid or not did:
        return
    ddir = _downloads_dir(uid) / did
    ddir.mkdir(parents=True, exist_ok=True)
    f = ddir / "download.json"
    with _LOCK:
        _DOWNLOADS[did] = task
    try:
        f.write_text(json.dumps(task, indent=2), encoding="utf-8")
    except Exception:
        pass


def start_download(url: str, format_id: str = "best", title: str = "", quality_label: str = "") -> Dict[str, Any]:
    raw_url = url.strip()
    if not raw_url:
        raise ValueError("Please paste a video link.")
    if "://" not in raw_url:
        raw_url = "https://" + raw_url

    uid = ctx.uid()
    did = uuid.uuid4().hex[:12]
    ddir = _downloads_dir(uid) / did
    ddir.mkdir(parents=True, exist_ok=True)

    platform = detect_platform(raw_url)

    task = {
        "id": did,
        "user": uid,
        "url": raw_url,
        "platform": platform,
        "format_id": format_id,
        "title": title or "Video Download",
        "quality_label": quality_label or "Best Quality",
        "status": "downloading",
        "progress": 0.0,
        "speed": "Starting...",
        "eta": "calculating",
        "downloaded_mb": 0.0,
        "total_mb": 0.0,
        "error": None,
        "filename": None,
        "file_path": None,
        "size_mb": 0.0,
        "created_at": time.time(),
    }

    with _LOCK:
        _DOWNLOADS[did] = task
    _save_task(task)

    # Launch background worker using context binding
    threading.Thread(target=ctx.bind(_run_download), args=(task,), daemon=True).start()
    return dict(task)


def _run_download(task: Dict[str, Any]):
    uid = task["user"]
    did = task["id"]
    ddir = _downloads_dir(uid) / did
    raw_url = task["url"]
    fid = task.get("format_id", "best")

    def on_progress(d):
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            speed_val = d.get("speed") or 0
            eta_val = d.get("eta")

            if total > 0:
                pct = round(downloaded / total * 100, 1)
                task["progress"] = min(99.0, pct)
                task["total_mb"] = round(total / 1024 / 1024, 1)
                task["downloaded_mb"] = round(downloaded / 1024 / 1024, 1)

            if speed_val and speed_val > 0:
                task["speed"] = f"{speed_val / 1024 / 1024:.1f} MB/s" if speed_val >= 1024 * 1024 else f"{speed_val / 1024:.0f} KB/s"

            if eta_val is not None:
                task["eta"] = f"{int(eta_val)}s left" if eta_val < 60 else f"{int(eta_val // 60)}m {int(eta_val % 60)}s left"

            _save_task(task)

    try:
        # Determine format
        if fid == "audio":
            # Extract audio
            def audio_hook(p):
                task["progress"] = min(99.0, round(p * 100, 1))
                task["speed"] = "Extracting audio..."
                _save_task(task)

            out_file = media.download_audio(raw_url, ddir, on_progress=audio_hook)
            # Convert to mp3 if needed using ffmpeg
            if out_file.suffix.lower() != ".mp3":
                mp3_file = ddir / (out_file.stem + ".mp3")
                media.run(["ffmpeg", "-y", "-i", str(out_file), "-vn", "-b:a", "192k", str(mp3_file)])
                if mp3_file.is_file():
                    out_file.unlink(missing_ok=True)
                    out_file = mp3_file
        else:
            height = 1080 if fid == "1080" else 720 if fid == "720" else 480 if fid == "480" else 2160
            format_spec = media._video_format(height) if fid != "best" else "bv*+ba/b"
            out_file = media.download(raw_url, ddir, height=height, on_progress=on_progress, format_spec=format_spec)

        if out_file and out_file.is_file():
            # Get video metadata to ensure title and thumbnail are updated
            try:
                info = media.info(raw_url)
                if info.get("title"):
                    task["title"] = info["title"]
                if info.get("thumbnail"):
                    task["thumbnail"] = info["thumbnail"]
                if info.get("duration"):
                    task["duration_str"] = _fmt_duration(info["duration"])
            except Exception:
                pass

            task["filename"] = out_file.name
            task["file_path"] = str(out_file)
            task["size_mb"] = round(out_file.stat().st_size / 1024 / 1024, 2)
            task["progress"] = 100.0
            task["status"] = "ready"
        else:
            task["status"] = "error"
            task["error"] = "Downloaded file not found on disk"
    except Exception as e:
        task["status"] = "error"
        task["error"] = str(e)[:250]
    finally:
        _save_task(task)


def get_download(did: str) -> Optional[Dict[str, Any]]:
    uid = ctx.uid()
    with _LOCK:
        t = _DOWNLOADS.get(did)
        if t and t.get("user") == uid:
            return dict(t)

    # Check disk
    f = _downloads_dir(uid) / did / "download.json"
    if f.is_file():
        try:
            task = json.loads(f.read_text(encoding="utf-8"))
            if task.get("user") == uid:
                with _LOCK:
                    _DOWNLOADS[did] = task
                return task
        except Exception:
            pass
    return None


def list_downloads(limit: int = 50) -> List[Dict[str, Any]]:
    uid = ctx.uid()
    out = []
    root = _downloads_dir(uid)
    for d in root.iterdir():
        if d.is_dir() and (d / "download.json").is_file():
            try:
                task = json.loads((d / "download.json").read_text(encoding="utf-8"))
                if task.get("user") == uid:
                    out.append(task)
            except Exception:
                pass
    out.sort(key=lambda t: t.get("created_at", 0), reverse=True)
    return out[:limit]


def delete_download(did: str) -> bool:
    uid = ctx.uid()
    ddir = _downloads_dir(uid) / did
    with _LOCK:
        _DOWNLOADS.pop(did, None)
    if ddir.is_dir():
        shutil.rmtree(ddir, ignore_errors=True)
        return True
    return False


def get_download_file(did: str) -> Optional[Path]:
    task = get_download(did)
    if not task or task.get("status") != "ready":
        return None
    p = Path(task.get("file_path", ""))
    if p.is_file():
        return p
    return None
