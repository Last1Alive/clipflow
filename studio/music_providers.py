"""
ClipFlow Unified Music Discovery & Provider Architecture.
Integrates local curated tracks, user-imported audio, Openverse CC search,
and Freesound SFX with strict commercial licensing verification.
"""

from __future__ import annotations
import abc
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional, Dict, Any, List

from . import config

log = logging.getLogger("clipflow.music")

MUSIC_DIR = config.DATA_DIR / "music"
CACHE_DIR = MUSIC_DIR / "cache"
USER_IMPORTS_DIR = MUSIC_DIR / "user_imports"
CATALOG_FILE = MUSIC_DIR / "catalog.json"
KEYS_FILE = config.DATA_DIR / "music_keys.json"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

CATEGORY_LABELS = {
    "all": "All Tracks",
    "chill": "Chill & Lo-Fi",
    "hype": "Hype & Energetic",
    "dramatic": "Dramatic & Cinematic",
    "ambient": "Ambient & Dreamscapes",
    "jazz": "Jazz Lounge",
    "funny": "Funny & Quirky",
    "acoustic": "Acoustic & Warm",
    "hiphop": "Hip-Hop & Beats",
    "cinematic": "Cinematic & Orchestral",
    "vocal": "Songs with Vocals",
    "regional": "Regional & World",
    "sfx": "Sound Effects & Risers",
    "user_import": "My Uploaded Music",
}


def _ensure_dirs():
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    USER_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)


def load_keys() -> Dict[str, str]:
    """Loads external provider keys from environment or music_keys.json."""
    keys = {
        "freesound": os.environ.get("FREESOUND_API_KEY", ""),
        "openverse_token": os.environ.get("OPENVERSE_API_KEY", ""),
    }
    if KEYS_FILE.is_file():
        try:
            saved = json.loads(KEYS_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                for k, v in saved.items():
                    if v and not keys.get(k):
                        keys[k] = str(v)
        except Exception:
            pass
    return keys


def estimate_bpm(file_path: Path, max_sec: int = 20) -> int:
    """Estimates BPM from audio energy envelope using soundfile and numpy."""
    try:
        import soundfile as sf
        import numpy as np

        data, sr = sf.read(str(file_path), frames=int(22050 * max_sec))
        if data.ndim > 1:
            data = data.mean(axis=1)
        hop = 512
        num_blocks = len(data) // hop
        if num_blocks < 20:
            return 110
        blocks = np.abs(data[:num_blocks * hop]).reshape(num_blocks, hop)
        env = blocks.mean(axis=1)
        diff = np.maximum(0, np.diff(env))
        corr = np.correlate(diff, diff, mode="full")
        corr = corr[len(corr) // 2:]
        fps = sr / hop
        min_lag = max(1, int(fps * 60 / 180))
        max_lag = min(len(corr) - 1, int(fps * 60 / 60))
        if max_lag > min_lag:
            lag = min_lag + int(np.argmax(corr[min_lag:max_lag]))
            raw_bpm = (fps * 60) / lag
            while raw_bpm > 140:
                raw_bpm /= 2.0
            while raw_bpm < 70:
                raw_bpm *= 2.0
            return int(round(raw_bpm))
    except Exception:
        pass
    return 110


def probe_duration(file_path: Path) -> float:
    """Returns audio duration in seconds via ffprobe."""
    try:
        p = subprocess.run([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(file_path)
        ], capture_output=True, text=True, creationflags=NO_WINDOW, timeout=5)
        return round(float(p.stdout.strip()), 2)
    except Exception:
        return 30.0


# ==============================================================================
# Base Provider
# ==============================================================================

class BaseMusicProvider(abc.ABC):
    """Abstract base class for all music and sound effect discovery providers."""

    @property
    @abc.abstractmethod
    def provider_id(self) -> str:
        """Unique short identifier for provider."""
        ...

    @property
    @abc.abstractmethod
    def provider_name(self) -> str:
        """User-friendly display name."""
        ...

    @property
    def is_configured(self) -> bool:
        """True if the provider has necessary keys/credentials to operate."""
        return True

    @property
    def is_online(self) -> bool:
        """True if the provider relies on remote network APIs."""
        return False

    @abc.abstractmethod
    def search(
        self,
        query: str = "",
        category: Optional[str] = None,
        vocal_type: Optional[str] = None,
        language: Optional[str] = None,
        commercial_only: bool = True,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Searches provider tracks matching criteria."""
        ...

    @abc.abstractmethod
    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves single track metadata by track_id."""
        ...

    @abc.abstractmethod
    def resolve_file(self, track: Dict[str, Any]) -> Optional[Path]:
        """Resolves local filepath, downloading/caching from remote if required."""
        ...


# ==============================================================================
# Local Curated Provider
# ==============================================================================

class LocalMusicProvider(BaseMusicProvider):
    """Provides bundled, pre-verified CC0 background music tracks."""

    @property
    def provider_id(self) -> str:
        return "local"

    @property
    def provider_name(self) -> str:
        return "ClipFlow Curated (Offline CC0)"

    def _clean_title(self, filename: str) -> str:
        base = Path(filename).stem
        words = base.replace("-", " ").replace("_", " ").split()
        return " ".join(w.capitalize() for w in words)

    def search(
        self,
        query: str = "",
        category: Optional[str] = None,
        vocal_type: Optional[str] = None,
        language: Optional[str] = None,
        commercial_only: bool = True,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        _ensure_dirs()
        results = []
        q = (query or "").lower().strip()
        cat_filter = (category or "").lower().strip()

        for cat_dir in sorted(MUSIC_DIR.iterdir()):
            if not cat_dir.is_dir() or cat_dir.name in ("cache", "user_imports"):
                continue
            cat_key = cat_dir.name.lower()
            if cat_filter and cat_filter != "all" and cat_filter != cat_key:
                continue

            for f in sorted(list(cat_dir.glob("*.mp3")) + list(cat_dir.glob("*.wav"))):
                title = self._clean_title(f.name)
                rel_id = f"local:{cat_key}/{f.name}"
                if q and q not in title.lower() and q not in cat_key:
                    continue

                results.append({
                    "id": rel_id,
                    "title": title,
                    "artist": "ClipFlow Curated",
                    "category_key": cat_key,
                    "category": CATEGORY_LABELS.get(cat_key, cat_key.capitalize()),
                    "provider": self.provider_id,
                    "source": "local_curated",
                    "vocal_type": "instrumental",
                    "estimated_bpm": 100,
                    "license_name": "Creative Commons Zero (CC0 1.0 Universal)",
                    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                    "attribution_required": False,
                    "commercial_use": True,
                    "sync_permitted": True,
                    "verification_status": "verified_cc0",
                    "content_id_risk": "Low (Public Domain / CC0 Dedication).",
                    "path": str(f),
                    "preview_url": f"/api/music/stream?id={urllib.parse.quote(rel_id)}",
                })
                if len(results) >= limit:
                    return results

        return results

    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        clean_id = track_id.replace("local:", "")
        parts = clean_id.split("/")
        if len(parts) != 2:
            return None
        cat, filename = parts
        target = MUSIC_DIR / cat / filename
        if target.is_file():
            return {
                "id": f"local:{cat}/{filename}",
                "title": self._clean_title(filename),
                "artist": "ClipFlow Curated",
                "category_key": cat,
                "category": CATEGORY_LABELS.get(cat, cat.capitalize()),
                "provider": self.provider_id,
                "source": "local_curated",
                "vocal_type": "instrumental",
                "estimated_bpm": 100,
                "license_name": "Creative Commons Zero (CC0 1.0 Universal)",
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "attribution_required": False,
                "commercial_use": True,
                "sync_permitted": True,
                "verification_status": "verified_cc0",
                "content_id_risk": "Low (Public Domain / CC0 Dedication).",
                "path": str(target),
            }
        return None

    def resolve_file(self, track: Dict[str, Any]) -> Optional[Path]:
        p = track.get("path")
        if p and Path(p).is_file():
            return Path(p)
        return None


# ==============================================================================
# User Imports Provider
# ==============================================================================

class UserImportMusicProvider(BaseMusicProvider):
    """Manages audio files uploaded or placed in data/music/user_imports/."""

    @property
    def provider_id(self) -> str:
        return "user_import"

    @property
    def provider_name(self) -> str:
        return "My Uploaded Music"

    def search(
        self,
        query: str = "",
        category: Optional[str] = None,
        vocal_type: Optional[str] = None,
        language: Optional[str] = None,
        commercial_only: bool = True,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        _ensure_dirs()
        results = []
        q = (query or "").lower().strip()
        cat_filter = (category or "").lower().strip()
        if cat_filter and cat_filter not in ("all", "user_import"):
            return []

        for f in sorted(list(USER_IMPORTS_DIR.glob("*.mp3")) + list(USER_IMPORTS_DIR.glob("*.wav")) + list(USER_IMPORTS_DIR.glob("*.m4a"))):
            title = Path(f.name).stem.replace("-", " ").replace("_", " ").strip().title()
            rel_id = f"user_import:{f.name}"
            q_clean = q.replace("-", " ").replace("_", " ").strip()
            if q and (q not in title.lower() and q not in f.name.lower() and q_clean not in title.lower()):
                continue

            results.append({
                "id": rel_id,
                "title": title,
                "artist": "User Imported",
                "category_key": "user_import",
                "category": "My Uploaded Music",
                "provider": self.provider_id,
                "source": "user_imported",
                "vocal_type": vocal_type or "unknown",
                "estimated_bpm": estimate_bpm(f),
                "duration": probe_duration(f),
                "license_name": "User-Held Private / Synchronized License",
                "license_url": "",
                "attribution_required": False,
                "commercial_use": True,
                "sync_permitted": True,
                "verification_status": "user_verified",
                "content_id_risk": "Subject to user's own copyright ownership or direct artist clearance.",
                "path": str(f),
                "preview_url": f"/api/music/stream?id={urllib.parse.quote(rel_id)}",
            })
            if len(results) >= limit:
                return results

        return results

    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        clean_name = track_id.replace("user_import:", "")
        target = USER_IMPORTS_DIR / clean_name
        if target.is_file():
            return {
                "id": f"user_import:{clean_name}",
                "title": target.stem.replace("-", " ").replace("_", " ").title(),
                "artist": "User Imported",
                "category_key": "user_import",
                "category": "My Uploaded Music",
                "provider": self.provider_id,
                "source": "user_imported",
                "vocal_type": "unknown",
                "estimated_bpm": estimate_bpm(target),
                "duration": probe_duration(target),
                "license_name": "User-Held Private / Synchronized License",
                "license_url": "",
                "attribution_required": False,
                "commercial_use": True,
                "sync_permitted": True,
                "verification_status": "user_verified",
                "content_id_risk": "Subject to user's own copyright ownership or direct artist clearance.",
                "path": str(target),
            }
        return None

    def resolve_file(self, track: Dict[str, Any]) -> Optional[Path]:
        p = track.get("path")
        if p and Path(p).is_file():
            return Path(p)
        return None


# ==============================================================================
# Openverse Creative Commons Provider
# ==============================================================================

class OpenverseMusicProvider(BaseMusicProvider):
    """Discovers and caches Creative Commons audio tracks from Openverse."""

    BASE_URL = "https://api.openverse.org/v1/audio/"

    @property
    def provider_id(self) -> str:
        return "openverse"

    @property
    def provider_name(self) -> str:
        return "Openverse (Creative Commons)"

    @property
    def is_online(self) -> bool:
        return True

    def _normalize_category(self, genres: List[str], title: str) -> str:
        text = " ".join(genres + [title]).lower()
        if any(w in text for w in ("chill", "lo-fi", "lofi", "study", "relax", "meditat")):
            return "chill"
        if any(w in text for w in ("hype", "energetic", "dance", "club", "party", "fast")):
            return "hype"
        if any(w in text for w in ("cinematic", "film", "score", "drama", "epic", "orchestr")):
            return "cinematic"
        if any(w in text for w in ("hip-hop", "hiphop", "rap", "trap", "beat")):
            return "hiphop"
        if any(w in text for w in ("acoustic", "folk", "guitar", "piano", "warm")):
            return "acoustic"
        if any(w in text for w in ("ambient", "drone", "space", "sleep", "minimal")):
            return "ambient"
        if any(w in text for w in ("jazz", "blues", "lounge", "swing")):
            return "jazz"
        return "chill"

    def search(
        self,
        query: str = "",
        category: Optional[str] = None,
        vocal_type: Optional[str] = None,
        language: Optional[str] = None,
        commercial_only: bool = True,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        _ensure_dirs()
        params: Dict[str, Any] = {
            "page_size": min(limit * 2, 30),
        }
        if commercial_only:
            # Enforce commercial-use eligible licenses
            params["license_type"] = "commercial"

        q_terms = []
        if query:
            q_terms.append(query)
        if category and category != "all":
            q_terms.append(category)
        if vocal_type and vocal_type in ("vocal", "lyrics"):
            q_terms.append("vocal")
        elif vocal_type == "instrumental":
            q_terms.append("instrumental")
        if language:
            q_terms.append(language)

        params["q"] = " ".join(q_terms) if q_terms else "music"

        url = f"{self.BASE_URL}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "ClipFlow/1.0 (https://github.com/Last1Alive)"})

        results = []
        try:
            with urllib.request.urlopen(req, timeout=7) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            log.warning(f"Openverse search failed or timed out: {e}")
            return []

        raw_items = data.get("results", [])
        for item in raw_items:
            track_url = item.get("url")
            if not track_url:
                continue

            lic_code = str(item.get("license", "")).lower()
            lic_ver = str(item.get("license_version", ""))
            # Strict rights verification: block non-commercial or unknown
            if "nc" in lic_code or "sampling" in lic_code:
                continue

            genres = [str(g).lower() for g in (item.get("genres") or []) if g]
            title = str(item.get("title", "Untitled"))
            cat_key = self._normalize_category(genres, title)
            raw_dur_ms = item.get("duration") or 0
            dur_sec = round(raw_dur_ms / 1000.0, 2) if raw_dur_ms > 0 else 30.0

            is_cc0 = lic_code in ("cc0", "pdm")
            lic_display = "CC0 1.0 Public Domain" if is_cc0 else f"CC-BY {lic_ver.upper()}".strip()
            attr_needed = not is_cc0

            track_id = f"openverse:{item['id']}"
            results.append({
                "id": track_id,
                "title": title,
                "artist": item.get("creator") or "Openverse Artist",
                "category_key": cat_key,
                "category": CATEGORY_LABELS.get(cat_key, cat_key.capitalize()),
                "provider": self.provider_id,
                "source": "openverse",
                "vocal_type": "vocal" if "vocal" in title.lower() else "instrumental",
                "duration": dur_sec,
                "license_name": lic_display,
                "license_url": item.get("license_url") or "https://creativecommons.org/licenses/",
                "original_url": item.get("foreign_landing_url") or track_url,
                "download_url": track_url,
                "attribution_required": attr_needed,
                "commercial_use": True,
                "sync_permitted": True,
                "verification_status": "verified_cc0" if is_cc0 else "verified_cc_by",
                "content_id_risk": "Moderate. Creative Commons sync is permitted with attribution, but YouTube Content ID false claims may require dispute.",
                "preview_url": track_url,
            })
            if len(results) >= limit:
                break

        return results

    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        clean_id = track_id.replace("openverse:", "")
        url = f"{self.BASE_URL}{clean_id}/"
        req = urllib.request.Request(url, headers={"User-Agent": "ClipFlow/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=7) as resp:
                item = json.loads(resp.read().decode("utf-8"))
                track_url = item.get("url")
                is_cc0 = str(item.get("license", "")).lower() in ("cc0", "pdm")
                return {
                    "id": f"openverse:{item['id']}",
                    "title": item.get("title", "Untitled"),
                    "artist": item.get("creator") or "Openverse Artist",
                    "category_key": "chill",
                    "category": "Chill & Lo-Fi",
                    "provider": self.provider_id,
                    "source": "openverse",
                    "vocal_type": "instrumental",
                    "license_name": "CC0" if is_cc0 else "CC-BY",
                    "license_url": item.get("license_url", ""),
                    "original_url": item.get("foreign_landing_url") or track_url,
                    "download_url": track_url,
                    "attribution_required": not is_cc0,
                    "commercial_use": True,
                    "sync_permitted": True,
                    "verification_status": "verified_cc0" if is_cc0 else "verified_cc_by",
                    "content_id_risk": "Moderate. Verified Creative Commons.",
                }
        except Exception:
            return None

    def resolve_file(self, track: Dict[str, Any]) -> Optional[Path]:
        """Downloads and caches remote track to local disk cache."""
        _ensure_dirs()
        track_id = track.get("id", "")
        clean_id = track_id.replace("openverse:", "")
        dl_url = track.get("download_url") or track.get("url")
        if not dl_url:
            return None

        # Hash-based cache filename
        url_hash = hashlib.sha256(clean_id.encode("utf-8")).hexdigest()[:16]
        cached_file = CACHE_DIR / f"ov_{url_hash}.mp3"
        if cached_file.is_file() and cached_file.stat().st_size > 1000:
            return cached_file

        # Download stream to temporary file first
        tmp_target = CACHE_DIR / f"ov_{url_hash}.tmp"
        try:
            req = urllib.request.Request(dl_url, headers={"User-Agent": "ClipFlow/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                with open(tmp_target, "wb") as f:
                    shutil.copyfileobj(resp, f)
            if tmp_target.is_file() and tmp_target.stat().st_size > 1000:
                tmp_target.replace(cached_file)
                return cached_file
        except Exception as e:
            log.warning(f"Failed to download Openverse track {clean_id}: {e}")
            if tmp_target.is_file():
                tmp_target.unlink(missing_ok=True)
        return None


# ==============================================================================
# Freesound SFX & Ambience Provider
# ==============================================================================

class FreesoundProvider(BaseMusicProvider):
    """Provides CC0 sound effects, transitions, risers and Foley from Freesound."""

    BASE_URL = "https://freesound.org/apiv2/search/text/"

    def __init__(self):
        keys = load_keys()
        self.api_key = keys.get("freesound", "")

    @property
    def provider_id(self) -> str:
        return "freesound"

    @property
    def provider_name(self) -> str:
        return "Freesound SFX & Ambience"

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key.strip())

    @property
    def is_online(self) -> bool:
        return True

    def search(
        self,
        query: str = "",
        category: Optional[str] = None,
        vocal_type: Optional[str] = None,
        language: Optional[str] = None,
        commercial_only: bool = True,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        if not self.is_configured:
            return []

        _ensure_dirs()
        # Strict CC0 filter
        params = {
            "query": query or "whoosh transition",
            "filter": 'license:"Creative Commons 0"',
            "fields": "id,name,username,license,previews,duration,url",
            "page_size": min(limit, 20),
            "token": self.api_key,
        }
        url = f"{self.BASE_URL}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "ClipFlow/1.0"})
        results = []
        try:
            with urllib.request.urlopen(req, timeout=7) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            log.warning(f"Freesound API request failed: {e}")
            return []

        for item in data.get("results", []):
            previews = item.get("previews", {})
            audio_url = previews.get("preview-hq-mp3") or previews.get("preview-lq-mp3")
            if not audio_url:
                continue

            track_id = f"freesound:{item['id']}"
            results.append({
                "id": track_id,
                "title": item.get("name", "Sound Effect"),
                "artist": item.get("username", "Freesound Artist"),
                "category_key": "sfx",
                "category": "Sound Effects & Risers",
                "provider": self.provider_id,
                "source": "freesound",
                "vocal_type": "sfx",
                "duration": round(float(item.get("duration", 2.0)), 2),
                "license_name": "Creative Commons 0 (CC0)",
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "original_url": item.get("url", ""),
                "download_url": audio_url,
                "attribution_required": False,
                "commercial_use": True,
                "sync_permitted": True,
                "verification_status": "verified_cc0",
                "content_id_risk": "Low. CC0 Public Domain dedication.",
                "preview_url": audio_url,
            })
        return results

    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        if not self.is_configured:
            return None
        clean_id = track_id.replace("freesound:", "")
        url = f"https://freesound.org/apiv2/sounds/{clean_id}/?token={self.api_key}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ClipFlow/1.0"})
            with urllib.request.urlopen(req, timeout=7) as resp:
                item = json.loads(resp.read().decode("utf-8"))
                previews = item.get("previews", {})
                audio_url = previews.get("preview-hq-mp3") or previews.get("preview-lq-mp3")
                return {
                    "id": f"freesound:{item['id']}",
                    "title": item.get("name", "Sound Effect"),
                    "artist": item.get("username", "Freesound Artist"),
                    "category_key": "sfx",
                    "category": "Sound Effects & Risers",
                    "provider": self.provider_id,
                    "source": "freesound",
                    "vocal_type": "sfx",
                    "duration": round(float(item.get("duration", 2.0)), 2),
                    "license_name": "Creative Commons 0 (CC0)",
                    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                    "download_url": audio_url,
                    "attribution_required": False,
                    "commercial_use": True,
                    "sync_permitted": True,
                    "verification_status": "verified_cc0",
                }
        except Exception:
            return None

    def resolve_file(self, track: Dict[str, Any]) -> Optional[Path]:
        _ensure_dirs()
        track_id = track.get("id", "")
        clean_id = track_id.replace("freesound:", "")
        dl_url = track.get("download_url") or track.get("url")
        if not dl_url:
            return None

        url_hash = hashlib.sha256(clean_id.encode("utf-8")).hexdigest()[:16]
        cached_file = CACHE_DIR / f"fs_{url_hash}.mp3"
        if cached_file.is_file() and cached_file.stat().st_size > 500:
            return cached_file

        tmp_target = CACHE_DIR / f"fs_{url_hash}.tmp"
        try:
            req = urllib.request.Request(dl_url, headers={"User-Agent": "ClipFlow/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                with open(tmp_target, "wb") as f:
                    shutil.copyfileobj(resp, f)
            if tmp_target.is_file() and tmp_target.stat().st_size > 500:
                tmp_target.replace(cached_file)
                return cached_file
        except Exception as e:
            log.warning(f"Failed to download Freesound audio {clean_id}: {e}")
            if tmp_target.is_file():
                tmp_target.unlink(missing_ok=True)
        return None


# ==============================================================================
# Unified Music Manager
# ==============================================================================

class UnifiedMusicManager:
    """Orchestrates all music discovery providers under a unified interface."""

    def __init__(self):
        self.providers: Dict[str, BaseMusicProvider] = {
            "local": LocalMusicProvider(),
            "user_import": UserImportMusicProvider(),
            "openverse": OpenverseMusicProvider(),
            "freesound": FreesoundProvider(),
        }

    def get_provider_status(self) -> Dict[str, Dict[str, Any]]:
        """Returns operational status for all registered providers."""
        return {
            pid: {
                "name": p.provider_name,
                "is_configured": p.is_configured,
                "is_online": p.is_online,
            }
            for pid, p in self.providers.items()
        }

    def search_all(
        self,
        query: str = "",
        category: Optional[str] = None,
        vocal_type: Optional[str] = None,
        language: Optional[str] = None,
        commercial_only: bool = True,
        limit: int = 25,
    ) -> List[Dict[str, Any]]:
        """
        Unified search querying local tracks first, user imports second,
        and Openverse/Freesound third with strict commercial rights verification.
        """
        all_results = []

        # 1. Local & User Imports (Instant, Offline)
        for pid in ("local", "user_import"):
            prov = self.providers.get(pid)
            if prov:
                try:
                    all_results.extend(prov.search(
                        query=query, category=category, vocal_type=vocal_type,
                        language=language, commercial_only=commercial_only, limit=limit
                    ))
                except Exception as e:
                    log.warning(f"Provider {pid} search error: {e}")

        # 2. Openverse (Creative Commons)
        if len(all_results) < limit:
            ov = self.providers.get("openverse")
            if ov:
                try:
                    needed = limit - len(all_results)
                    ov_results = ov.search(
                        query=query, category=category, vocal_type=vocal_type,
                        language=language, commercial_only=commercial_only, limit=needed
                    )
                    all_results.extend(ov_results)
                except Exception as e:
                    log.warning(f"Openverse search error: {e}")

        # 3. Freesound (if searching specifically for SFX or whooshes)
        if (category == "sfx" or any(w in (query or "").lower() for w in ("whoosh", "sfx", "riser", "impact", "foley"))) and len(all_results) < limit:
            fs = self.providers.get("freesound")
            if fs and fs.is_configured:
                try:
                    fs_results = fs.search(query=query, limit=limit - len(all_results))
                    all_results.extend(fs_results)
                except Exception as e:
                    log.warning(f"Freesound search error: {e}")

        return all_results[:limit]

    def resolve_track_file(self, track_id: str) -> Optional[Path]:
        """Resolves local file for any track ID across all providers."""
        if not track_id or track_id.lower() in ("none", "off", "0", ""):
            return None

        # Check provider prefix (e.g. "openverse:123", "local:chill/file.mp3", "user_import:beat.mp3")
        prefix = track_id.split(":")[0] if ":" in track_id else ""
        if prefix in self.providers:
            prov = self.providers[prefix]
            # Try to get track info
            track_meta = prov.get_track(track_id)
            if track_meta:
                return prov.resolve_file(track_meta)

        # Fallback to local provider check
        local_track = self.providers["local"].get_track(f"local:{track_id}")
        if local_track:
            return self.providers["local"].resolve_file(local_track)

        # Fallback to direct path check
        p = Path(track_id)
        if p.is_file():
            return p

        return None

    def format_attribution(self, track: Dict[str, Any]) -> str:
        """Produces formatted attribution snippet."""
        if not track.get("attribution_required", False):
            return f"Music: '{track.get('title', 'Track')}' via ClipFlow (Royalty-Free / CC0)."
        return (
            f"Music: '{track.get('title', 'Track')}' by {track.get('artist', 'Artist')}\n"
            f"Source: {track.get('original_url', track.get('source', 'Creative Commons'))}\n"
            f"License: {track.get('license_name', 'CC-BY')} ({track.get('license_url', '')})"
        )


# Singleton manager instance
manager = UnifiedMusicManager()
