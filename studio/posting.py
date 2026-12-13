"""Post queue: decides when each finished clip goes to which account, posts it, and tracks views."""
import datetime
import json
import re
import secrets
import threading
import time
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

from . import accounts, alerts, config, creators, ctx, jobs, live

_lock = threading.RLock()
_FILE = config.DATA_DIR / "posts.json"
SCHEDULE_RULES_FILE = config.DATA_DIR / "schedule_rules.json"
try:
    _raw_posts: list = json.loads(_FILE.read_text(encoding="utf-8")) if _FILE.exists() else []
except ValueError:
    _raw_posts = []

try:
    _raw_schedule_rules: dict = json.loads(SCHEDULE_RULES_FILE.read_text(encoding="utf-8")) if SCHEDULE_RULES_FILE.exists() else {}
except ValueError:
    _raw_schedule_rules = {}

OPEN = ("scheduled", "posting")
STATUSES = ("draft", "scheduled", "posting", "posted", "failed", "cancelled")


def _normalize_post(p: dict) -> dict:
    """Ensure older post objects have default values for extended fields without breaking schema."""
    p.setdefault("status", "scheduled")
    p.setdefault("timezone", "UTC")
    p.setdefault("title", "Clip")
    p.setdefault("description", "")
    tags = p.get("tags") or p.get("hashtags") or []
    p["tags"] = [str(t).lstrip("#").strip() for t in tags if str(t).strip()]
    p["hashtags"] = list(p["tags"])
    p.setdefault("privacy", "public")
    p.setdefault("youtube_schedule_mode", "clipflow")
    p.setdefault("platform_settings", {})
    p.setdefault("history", [])
    
    # Aliased fields: keep synchronized
    retry_count = p.get("retry_count", p.get("tries", 0))
    p["retry_count"] = retry_count
    p["tries"] = retry_count
    
    last_error = p.get("last_error", p.get("error"))
    p["last_error"] = last_error
    p["error"] = last_error
    
    published_at = p.get("published_at", p.get("posted_at"))
    p["published_at"] = published_at
    p["posted_at"] = published_at
    
    ext_id = p.get("external_post_id", p.get("remote_id", ""))
    p["external_post_id"] = ext_id
    p["remote_id"] = ext_id
    
    p.setdefault("native_scheduled", False)
    return p


_posts = [_normalize_post(p) for p in _raw_posts]


def _mine() -> list:
    u = ctx.uid()
    return [p for p in _posts if p.get("user") == u]


def _save():
    with _lock:
        tmp = _FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_posts, indent=1), encoding="utf-8")
        tmp.replace(_FILE)


def _save_schedule_rules():
    with _lock:
        tmp = SCHEDULE_RULES_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_raw_schedule_rules, indent=1), encoding="utf-8")
        tmp.replace(SCHEDULE_RULES_FILE)


def get_schedule_rules(user_id: str) -> dict:
    """Return per-platform schedule rules for a user (spacing + daily caps)."""
    rules = _raw_schedule_rules.get(user_id, {})
    # Defaults if nothing saved yet
    defaults = {
        "tiktok": {"min_gap_minutes": 120, "daily_cap": 5},
        "instagram": {"min_gap_minutes": 180, "daily_cap": 4},
        "youtube": {"min_gap_minutes": 240, "daily_cap": 3},
        "x": {"min_gap_minutes": 60, "daily_cap": 10},
    }
    for plat, d in defaults.items():
        rules.setdefault(plat, dict(d))
    return rules


def set_schedule_rules(user_id: str, rules: dict):
    """Save per-platform schedule rules for a user."""
    with _lock:
        _raw_schedule_rules[user_id] = rules
        _save_schedule_rules()


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def parse_schedule_time(val, tz_name="UTC", default_now=False) -> float | None:
    """Parse a date/time input (epoch, datetime, or ISO string) to a UTC epoch timestamp."""
    if val is None:
        return time.time() if default_now else None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, datetime.datetime):
        if val.tzinfo is None:
            if ZoneInfo and tz_name and tz_name != "UTC":
                try:
                    val = val.replace(tzinfo=ZoneInfo(tz_name))
                except Exception:
                    val = val.replace(tzinfo=datetime.timezone.utc)
            else:
                val = val.replace(tzinfo=datetime.timezone.utc)
        return val.astimezone(datetime.timezone.utc).timestamp()
    
    val_str = str(val).strip()
    if not val_str:
        return time.time() if default_now else None
    try:
        return float(val_str)
    except ValueError:
        pass
    
    # Parse ISO / RFC 3339 string
    has_tz = val_str.endswith("Z") or val_str.endswith("z") or bool(re.search(r"[+-]\d{2}:?\d{2}$", val_str))
    clean_str = val_str[:-1] + "+00:00" if (val_str.endswith("Z") or val_str.endswith("z")) else val_str
    try:
        dt = datetime.datetime.fromisoformat(clean_str)
    except Exception as e:
        raise ValueError(f"Invalid date/time format '{val_str}': {e}") from e

    if not has_tz:
        if ZoneInfo and tz_name and tz_name != "UTC":
            try:
                dt = dt.replace(tzinfo=ZoneInfo(tz_name))
            except Exception:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
        else:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc).timestamp()


# Alias for internal backwards compatibility
_parse_due = parse_schedule_time


def _mirror(p: dict):
    """Copy the post's state onto its clip so the clip card can show it."""
    job = jobs.get(p.get("job"))
    clip = next((c for c in job["clips"] if c["id"] == p.get("clip")), None) if job else None
    if clip is not None:
        clip.setdefault("posts", {})[p["id"]] = {
            "account_name": p.get("account_name"),
            "platform": p.get("platform"),
            "status": p.get("status"),
            "url": p.get("url"),
            "due_at": p.get("due_at"),
            "error": p.get("last_error") or p.get("error"),
            "title": p.get("title"),
            "native_scheduled": p.get("native_scheduled", False)
        }
        jobs.save(job)


def _next_slot(account_id, platform=None, gap_min=None, cap=None):
    """Earliest time that respects the gap between posts and the daily cap for this account.

    Uses per-platform schedule rules from the user's settings when available,
    falling back to the gap_min/cap parameters (from creator settings).
    """
    # Resolve per-platform schedule rules
    if gap_min is None or cap is None:
        try:
            rules = get_schedule_rules(ctx.uid())
            plat_rules = rules.get(platform or "youtube", {})
            if gap_min is None:
                gap_min = plat_rules.get("min_gap_minutes", 30)
            if cap is None:
                cap = plat_rules.get("daily_cap", 10)
        except Exception:
            pass
    gap_min = gap_min or 30
    cap = cap or 10

    mine = [p for p in _mine() if p.get("account") == account_id and p.get("status") in OPEN + ("posted",)]
    t = max(time.time(), max((p.get("published_at") or p.get("posted_at") or p.get("due_at", 0) for p in mine), default=0) + gap_min * 60)
    for _ in range(30):
        if sum(1 for p in mine if _day(p.get("published_at") or p.get("posted_at") or p.get("due_at", 0)) == _day(t)) < cap:
            break
        lt = time.localtime(t + 86400)
        t = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 9, 0, 0, 0, 0, -1))  # 9:00 next day
    return t


def enqueue(job, clip, account_ids, now=False, due_at=None, status="scheduled",
            title=None, description=None, tags=None, hashtags=None, privacy="public",
            youtube_schedule_mode="clipflow", platform_settings=None, timezone="UTC") -> list:
    c = creators.get(job.get("creator")) or creators.DEFAULTS
    if status not in STATUSES:
        status = "scheduled"

    parsed_due = parse_schedule_time(due_at, tz_name=timezone or "UTC")
    
    # Mode validation
    if youtube_schedule_mode == "youtube_native":
        # Native scheduling is strictly supported only on YouTube
        for aid in account_ids:
            acc = accounts.get(aid)
            if acc and acc.get("platform") != "youtube":
                raise ValueError("YouTube native scheduling can only be applied to YouTube accounts.")

    # Validation: Scheduled posts must be in the future (unless now=True)
    if status == "scheduled" and not now and parsed_due is not None:
        if parsed_due <= time.time():
            raise ValueError(f"Scheduled publication time must be in the future (got {parsed_due:.0f} <= now {time.time():.0f})")

    meta = None
    if title is None or description is None or tags is None:
        try:
            from . import metadata
            meta = metadata.build_creator_metadata(job, clip, creator=c, custom_tags=tags or hashtags)
        except Exception as meta_err:
            print(f"Warning: metadata generation error: {meta_err}")

    if tags is not None or hashtags is not None:
        all_tags = [str(t).lstrip("#").strip() for t in (tags or hashtags) if str(t).strip()]
    elif meta and meta.get("tags"):
        all_tags = [str(t).lstrip("#").strip() for t in meta["tags"] if str(t).strip()]
    else:
        all_tags = [str(t).lstrip("#").strip() for t in clip.get("hashtags", []) if str(t).strip()]

    post_title = (title if title is not None else (meta["title"] if meta else (clip.get("title") or clip.get("hook") or "Clip"))).strip()
    post_desc = description if description is not None else (meta["description"] if meta else clip.get("description", ""))
    post_privacy = privacy or c.get("privacy", "public")
    post_settings = dict(platform_settings or {})

    made = []
    with _lock:
        for aid in account_ids:
            acc = accounts.get(aid)
            if not acc:
                continue
            # Duplicate prevention: never post or queue the exact same clip to the same account twice
            if any(p.get("job") == job["id"] and p.get("clip") == clip["id"] and p.get("account") == aid
                   and p.get("status") in ("draft", "scheduled", "posting", "posted") for p in _mine()):
                continue

            if now:
                due = time.time()
            elif parsed_due is not None:
                due = parsed_due
            else:
                due = _next_slot(aid, acc.get("platform", "youtube"), c.get("post_gap_min", 30), c.get("daily_cap", 10))

            p = {
                "id": secrets.token_hex(8),
                "user": ctx.uid(),
                "job": job["id"],
                "clip": clip["id"],
                "creator": job.get("creator") or "",
                "account": aid,
                "account_name": acc.get("name", "Account"),
                "platform": acc.get("platform", "youtube"),
                "status": status,
                "due_at": due,
                "created": time.time(),
                "title": post_title,
                "description": post_desc,
                "tags": all_tags,
                "hashtags": list(all_tags),
                "privacy": post_privacy,
                "youtube_schedule_mode": youtube_schedule_mode or "clipflow",
                "platform_settings": post_settings,
                "timezone": timezone or "UTC",
                "score": clip.get("score", 0),
                "tries": 0,
                "retry_count": 0,
                "url": "",
                "remote_id": "",
                "external_post_id": "",
                "error": None,
                "last_error": None,
                "published_at": None,
                "posted_at": None,
                "native_scheduled": False,
                "views": None,
                "history": [{
                    "time": time.time(),
                    "event": "created",
                    "status": status,
                    "due_at": due,
                    "youtube_schedule_mode": youtube_schedule_mode or "clipflow"
                }]
            }
            _normalize_post(p)
            _posts.append(p)
            made.append(p)
        _save()

    for p in made:
        _mirror(p)
        if now:
            with _lock:
                p["status"] = "posting"
                p["history"].append({"time": time.time(), "event": "publish_now_triggered"})
                _save()
            _mirror(p)
            threading.Thread(target=_post, args=(p,), daemon=True).start()
        elif p["status"] == "scheduled" and p.get("youtube_schedule_mode") == "youtube_native" and p["platform"] == "youtube":
            _post_youtube_native(p)

    return made


def on_clip_ready(job, clip):
    """Called once when a clip first finishes rendering."""
    c = creators.get(job.get("creator"))
    if not c or not c.get("autopost") or not c.get("accounts"):
        return
    if clip.get("score", 0) < c.get("post_min_score", 0):
        return  # hand-made or low score clips wait for user approval
    made = enqueue(job, clip, c["accounts"])
    if made:
        creators.log(c["id"], f"Queued for {len(made)} account(s): {clip.get('title') or clip.get('hook')}")


def _caption(clip, creator, custom_description=None, custom_tags=None):
    if custom_description is not None and "#" in custom_description:
        return custom_description
    if custom_tags is not None:
        tags = " ".join("#" + str(h).lstrip("#") for h in custom_tags if str(h).strip())
    else:
        tags = " ".join("#" + str(h).lstrip("#") for h in clip.get("hashtags", []) if str(h).strip())
    desc = custom_description if custom_description is not None else clip.get("description", "")
    return "\n\n".join(x for x in (desc, tags, creator.get("post_footer", "")) if x)


def _post_youtube_native(p: dict):
    """Execute Mode B: Upload video to YouTube ahead of time with publishAt."""
    user = p.get("user") or "u_local"
    with ctx.as_user(user):
        job = jobs.get(p.get("job"))
        clip = next((c for c in job["clips"] if c["id"] == p.get("clip")), None) if job else None
        acc = accounts.get(p.get("account"))
        try:
            if not clip or clip.get("status") != "done":
                raise RuntimeError("The clip no longer exists or is not finished.")
            if not acc:
                raise RuntimeError("That account was disconnected.")

            path = Path(job["dir"]) / "clips" / clip["file"]
            creator = creators.get(job.get("creator")) or dict(creators.DEFAULTS, name="clips")
            title = p.get("title") or clip.get("title") or clip.get("hook") or "Clip"
            cap = _caption(clip, creator, p.get("description"), p.get("tags"))
            tags_list = p.get("tags") or clip.get("hashtags", [])

            # Upgrade & validate with YouTube Metadata Engine
            try:
                from . import metadata
                c_info = metadata.resolve_creator_identity(creator, job.get("uploader", ""))
                g_info = metadata.detect_game_and_niche(job.get("title", ""), "", clip.get("hook", ""), tags_list, c_info.get("default_niche", ""))
                if not p.get("title") or title in ("Clip", "Loud moment"):
                    meta = metadata.build_creator_metadata(job, clip, creator=creator, custom_tags=tags_list)
                    title = meta["title"]
                    cap = meta["description"]
                    tags_list = meta["tags"]
                else:
                    is_valid, logs, verified = metadata.validate_youtube_metadata(title, cap, tags_list, c_info, g_info)
                    title = verified["title"]
                    cap = verified["description"]
                    tags_list = verified["tags"]
            except Exception as yt_meta_err:
                print(f"Warning: YouTube metadata optimization fallback: {yt_meta_err}")

            with _lock:
                p["status"] = "posting"
                p["history"].append({
                    "time": time.time(), "event": "native_upload_started", "publish_at": p["due_at"]
                })
                _save()
            _mirror(p)

            # Upload ahead of time with publish_at set to due_at
            res = accounts.youtube_upload(
                acc, path, title, cap, tags_list, privacy="private", publish_at=p["due_at"]
            )
            rid, url = res[0], res[1]

            with _lock:
                p.update({
                    "status": "scheduled",
                    "native_scheduled": True,
                    "remote_id": rid,
                    "external_post_id": rid,
                    "url": url,
                    "error": None,
                    "last_error": None,
                    "published_at": None,
                    "posted_at": None
                })
                p["history"].append({
                    "time": time.time(),
                    "event": "native_scheduled_on_youtube",
                    "remote_id": rid,
                    "publish_at": res.scheduled_at or p["due_at"]
                })
                _save()
            _mirror(p)
            creators.log(p.get("creator"), f"Scheduled on YouTube ({acc['name']}): {title}")
        except Exception as e:  # noqa: BLE001
            err_msg = str(e)[-300:]
            with _lock:
                p["status"] = "failed"
                p["tries"] = p.get("tries", 0) + 1
                p["retry_count"] = p["tries"]
                p["error"] = err_msg
                p["last_error"] = err_msg
                p["history"].append({
                    "time": time.time(), "event": "native_schedule_failed", "error": err_msg
                })
                _save()
            _mirror(p)
            creators.log(p.get("creator"), f"YouTube native schedule failed: {err_msg}")
            alerts.notify(f"YouTube native schedule failed on {p.get('account_name')}: {err_msg[:200]}", kind="post")


def _post(p: dict):
    """Execute Mode A: Standard upload at scheduled time."""
    user = p.get("user") or "u_local"
    with ctx.as_user(user):
        job = jobs.get(p.get("job"))
        clip = next((c for c in job["clips"] if c["id"] == p.get("clip")), None) if job else None
        acc = accounts.get(p.get("account"))
        try:
            if not clip or clip.get("status") != "done":
                raise RuntimeError("The clip no longer exists or is not finished.")
            if not acc:
                raise RuntimeError("That account was disconnected.")

            path = Path(job["dir"]) / "clips" / clip["file"]
            creator = creators.get(job.get("creator")) or dict(creators.DEFAULTS, name="clips")
            title = p.get("title") or clip.get("title") or clip.get("hook") or "Clip"
            cap = _caption(clip, creator, p.get("description"), p.get("tags"))
            tags_list = p.get("tags") or clip.get("hashtags", [])
            privacy = p.get("privacy") or creator.get("privacy", "public")

            p["history"].append({
                "time": time.time(), "event": "upload_started", "platform": acc["platform"]
            })

            if acc["platform"] == "youtube":
                try:
                    from . import metadata
                    c_info = metadata.resolve_creator_identity(creator, job.get("uploader", ""))
                    g_info = metadata.detect_game_and_niche(job.get("title", ""), "", clip.get("hook", ""), tags_list, c_info.get("default_niche", ""))
                    if not p.get("title") or title in ("Clip", "Loud moment"):
                        meta = metadata.build_creator_metadata(job, clip, creator=creator, custom_tags=tags_list)
                        title = meta["title"]
                        cap = meta["description"]
                        tags_list = meta["tags"]
                    else:
                        is_valid, logs, verified = metadata.validate_youtube_metadata(title, cap, tags_list, c_info, g_info)
                        title = verified["title"]
                        cap = verified["description"]
                        tags_list = verified["tags"]
                except Exception as yt_meta_err:
                    print(f"Warning: YouTube metadata optimization fallback: {yt_meta_err}")
                res = accounts.youtube_upload(acc, path, title, cap, tags_list, privacy, publish_at=None)
                rid, url = res[0], res[1]
            elif acc["platform"] == "instagram":
                rid, url = accounts.instagram_upload(acc, path, f"{title}\n\n{cap}", job["id"])
            elif acc["platform"] == "tiktok":
                rid, url = accounts.tiktok_upload(acc, path, f"{title}\n\n{cap}", privacy)
            else:
                raise RuntimeError("That kind of account is no longer supported.")

            now_ts = time.time()
            p.update({
                "status": "posted",
                "posted_at": now_ts,
                "published_at": now_ts,
                "remote_id": rid,
                "external_post_id": rid,
                "url": url,
                "error": None,
                "last_error": None
            })
            p["history"].append({
                "time": now_ts, "event": "published", "remote_id": rid, "url": url
            })
            creators.log(p.get("creator"), f"Posted to {acc['name']}: {title}")
        except Exception as e:  # noqa: BLE001
            p["tries"] = p.get("tries", 0) + 1
            p["retry_count"] = p["tries"]
            err_msg = str(e)[-300:]
            p["error"] = err_msg
            p["last_error"] = err_msg
            p["history"].append({
                "time": time.time(), "event": "error", "error": err_msg, "tries": p["tries"]
            })
            if p["tries"] < 3 and clip and acc:
                p.update(status="scheduled", due_at=time.time() + 600)  # retry in 10 mins
                p["history"].append({"time": time.time(), "event": "retry_scheduled", "due_at": p["due_at"]})
            else:
                p["status"] = "failed"
                creators.log(p.get("creator"), f"Post failed on {p.get('account_name')}: {err_msg}")
                alerts.notify(f"post failed on {p.get('account_name')} ({p.get('title')}): {err_msg[:200]}", kind="post")
        _save()
        _mirror(p)


def _run():
    while True:
        time.sleep(15)
        now_ts = time.time()

        # 1. Check native scheduled YouTube posts that reached publication time
        with _lock:
            for p in list(_posts):
                if p.get("native_scheduled") and p.get("status") == "scheduled" and p.get("due_at", 0) <= now_ts:
                    p["status"] = "posted"
                    p["published_at"] = p.get("due_at", now_ts)
                    p["posted_at"] = p["published_at"]
                    p["history"].append({
                        "time": now_ts, "event": "published_by_youtube", "remote_id": p.get("remote_id")
                    })
                    _mirror(p)
            _save()

        # 2. Check ClipFlow scheduled posts due for upload
        # (Drafts, cancelled, failed, and native_scheduled posts are EXCLUDED)
        due = [
            p for p in list(_posts)
            if p.get("status") == "scheduled"
            and not p.get("native_scheduled")
            and p.get("due_at", 0) <= now_ts
            and p.get("user")
        ]

        for p in due:
            try:
                with ctx.as_user(p["user"]):
                    if accounts.settings().get("paused", False):
                        continue
                    with _lock:
                        if p.get("status") != "scheduled" or p.get("native_scheduled"):
                            continue
                        p["status"] = "posting"
                        p["history"].append({"time": time.time(), "event": "worker_started_posting"})
                        _save()
                    _post(p)
            except Exception:  # noqa: BLE001
                pass


def _stats_for(recent):
    for aid in {p["account"] for p in recent if p.get("platform") == "youtube"}:
        acc = accounts.get(aid)
        if acc:
            views = accounts.youtube_views(acc, [p["remote_id"] for p in recent if p.get("account") == aid and p.get("remote_id")])
            for p in recent:
                if p.get("account") == aid and p.get("remote_id") in views:
                    p["views"] = views[p["remote_id"]]
    for p in recent:
        acc = accounts.get(p["account"]) if p.get("platform") == "instagram" else None
        if acc and p.get("remote_id"):
            v = accounts.instagram_views(acc, p["remote_id"])
            if v is not None:
                p["views"] = v


def _stats():
    while True:
        for uid in {p.get("user") for p in _posts if p.get("user")}:
            try:
                with ctx.as_user(uid):
                    _stats_for([p for p in _mine() if p.get("status") == "posted" and time.time() - (p.get("published_at") or p.get("posted_at") or 0) < 14 * 86400])
            except Exception:  # noqa: BLE001
                pass
        _save()
        time.sleep(1800)


def cancel(pid: str):
    with _lock:
        p = next((p for p in _mine() if p["id"] == pid), None)
        if not p:
            raise ValueError("Post not found.")
        if p.get("status") not in ("scheduled", "draft"):
            raise ValueError(f"Only posts that are waiting or drafts can be cancelled (current status: '{p.get('status')}').")
        if p.get("native_scheduled"):
            raise ValueError("Cannot cancel a post that has already been submitted to YouTube's native scheduler.")
        p["status"] = "cancelled"
        p["history"].append({"time": time.time(), "event": "cancelled"})
        _save()
    _mirror(p)
    return p


def retry(pid: str):
    with _lock:
        p = next((p for p in _mine() if p["id"] == pid), None)
        if not p:
            raise ValueError("Post not found.")
        if p.get("status") not in ("failed", "cancelled"):
            raise ValueError(f"Only failed or cancelled posts can be retried (current status: '{p.get('status')}').")

        # Duplicate Prevention Check:
        # If the post already has a remote_id on YouTube, check if it already exists on YouTube before re-uploading
        existing_rid = p.get("external_post_id") or p.get("remote_id")
        if existing_rid and p.get("platform") == "youtube":
            acc = accounts.get(p.get("account"))
            if acc:
                try:
                    views = accounts.youtube_views(acc, [existing_rid])
                    if existing_rid in views:
                        now_ts = time.time()
                        p.update({
                            "status": "posted",
                            "published_at": now_ts,
                            "posted_at": now_ts,
                            "error": None,
                            "last_error": None
                        })
                        p["history"].append({
                            "time": now_ts,
                            "event": "retry_resolved_existing_youtube_video",
                            "remote_id": existing_rid
                        })
                        _save()
                        _mirror(p)
                        return p
                except Exception:
                    pass

        p.update({
            "status": "scheduled",
            "due_at": time.time(),
            "tries": 0,
            "retry_count": 0,
            "error": None,
            "last_error": None
        })
        p["history"].append({"time": time.time(), "event": "retried_scheduled_now"})
        _save()
    _mirror(p)
    return p


def publish_now(pid: str):
    """Immediately trigger publication for a waiting, draft, or failed post."""
    with _lock:
        p = next((p for p in _mine() if p["id"] == pid), None)
        if not p:
            raise ValueError("Post not found.")
        if p.get("status") not in ("draft", "scheduled", "failed", "cancelled"):
            raise ValueError(f"This post cannot be published right now (current status: '{p.get('status')}').")
        if p.get("native_scheduled"):
            raise ValueError("This video is already scheduled natively on YouTube.")

        p.update(status="posting", due_at=time.time(), error=None, last_error=None)
        p["history"].append({"time": time.time(), "event": "publish_now_triggered"})
        _save()
    _mirror(p)
    threading.Thread(target=_post, args=(p,), daemon=True).start()
    return p


def update_post(pid: str, data: dict) -> dict:
    with _lock:
        p = next((p for p in _mine() if p["id"] == pid), None)
        if not p:
            raise ValueError("Post not found.")
        if p.get("status") == "posting":
            raise ValueError("Cannot edit a post while it is uploading.")
        if p.get("status") == "posted":
            raise ValueError("Cannot edit a post that has already been published.")
        if p.get("native_scheduled") and "due_at" in data:
            raise ValueError("Cannot reschedule a post that is already queued natively on YouTube.")

        if "title" in data and data["title"] is not None:
            p["title"] = str(data["title"]).strip() or "Clip"
        if "description" in data and data["description"] is not None:
            p["description"] = str(data["description"])
        if "tags" in data and data["tags"] is not None:
            all_tags = [str(t).lstrip("#").strip() for t in data["tags"] if str(t).strip()]
            p["tags"] = all_tags
            p["hashtags"] = list(all_tags)
        if "hashtags" in data and data["hashtags"] is not None:
            all_tags = [str(t).lstrip("#").strip() for t in data["hashtags"] if str(t).strip()]
            p["tags"] = all_tags
            p["hashtags"] = list(all_tags)
        if "privacy" in data and data["privacy"] is not None:
            p["privacy"] = str(data["privacy"])
        if "timezone" in data and data["timezone"] is not None:
            p["timezone"] = str(data["timezone"])
        if "youtube_schedule_mode" in data and data["youtube_schedule_mode"] is not None:
            p["youtube_schedule_mode"] = str(data["youtube_schedule_mode"])
        if "platform_settings" in data and isinstance(data["platform_settings"], dict):
            p["platform_settings"].update(data["platform_settings"])

        # Reschedule time
        if "due_at" in data and data["due_at"] is not None:
            new_due = parse_schedule_time(data["due_at"], tz_name=p.get("timezone", "UTC"))
            if new_due is not None:
                if p.get("status") == "scheduled" and new_due <= time.time():
                    raise ValueError(f"Scheduled time must be in the future (got {new_due:.0f} <= now {time.time():.0f})")
                p["due_at"] = new_due
                p["history"].append({"time": time.time(), "event": "rescheduled", "due_at": new_due})

        # Status transition
        if "status" in data and data["status"] is not None:
            new_st = str(data["status"]).lower()
            old_st = p.get("status")
            if new_st not in ("draft", "scheduled", "cancelled"):
                raise ValueError(f"Invalid target status '{new_st}' (must be 'draft', 'scheduled', or 'cancelled').")

            if old_st != new_st:
                # Draft promotion to scheduled
                if old_st == "draft" and new_st == "scheduled":
                    if p.get("due_at", 0) <= time.time():
                        raise ValueError("Cannot schedule a draft with a past time. Set a future due_at first.")
                    p["status"] = "scheduled"
                    p["history"].append({"time": time.time(), "event": "promoted_from_draft_to_scheduled", "due_at": p["due_at"]})
                    # If Mode B, trigger native schedule
                    if p.get("youtube_schedule_mode") == "youtube_native" and p["platform"] == "youtube" and not p.get("native_scheduled"):
                        _post_youtube_native(p)
                elif new_st == "draft":
                    if p.get("native_scheduled"):
                        raise ValueError("Cannot revert a video to draft once submitted to YouTube's native scheduler.")
                    p["status"] = "draft"
                    p["history"].append({"time": time.time(), "event": "demoted_to_draft"})
                elif new_st == "cancelled":
                    p["status"] = "cancelled"
                    p["history"].append({"time": time.time(), "event": "cancelled"})

        _save()
    _mirror(p)
    return p


def delete_post(pid: str) -> bool:
    with _lock:
        p = next((p for p in _mine() if p["id"] == pid), None)
        if not p:
            raise ValueError("Post not found.")
        if p.get("status") == "posting":
            raise ValueError("Cannot delete a post currently uploading.")
        _posts.remove(p)
        _save()

    # clean up mirror on clip
    job = jobs.get(p.get("job"))
    clip = next((c for c in job["clips"] if c["id"] == p.get("clip")), None) if job else None
    if clip and "posts" in clip and pid in clip["posts"]:
        del clip["posts"][pid]
        jobs.save(job)
    return True


def delete_posts_for_job(jid: str) -> int:
    """Removes all scheduled, draft, or queued posts referencing this job when the video is deleted."""
    deleted_count = 0
    with _lock:
        to_remove = [p for p in _posts if p.get("job") == jid]
        for p in to_remove:
            try:
                _posts.remove(p)
                deleted_count += 1
            except ValueError:
                pass
        if deleted_count:
            _save()
    return deleted_count


def get_post(pid: str) -> dict | None:
    p = next((p for p in _mine() if p["id"] == pid), None)
    return dict(p) if p else None


def list_posts(status=None, platform=None, search=None, start_time=None, end_time=None,
               month=None, year=None, limit=None, offset=0) -> list:
    out = _mine()
    if status:
        st_set = {s.strip().lower() for s in status.split(",") if s.strip()}
        if st_set:
            out = [p for p in out if p.get("status", "").lower() in st_set]
    if platform:
        out = [p for p in out if p.get("platform", "").lower() == platform.strip().lower()]
    if search:
        s = search.strip().lower()
        out = [p for p in out if s in (p.get("title") or "").lower() or s in (p.get("account_name") or "").lower()]
    if start_time is not None:
        out = [p for p in out if (p.get("due_at") or 0) >= float(start_time)]
    if end_time is not None:
        out = [p for p in out if (p.get("due_at") or 0) <= float(end_time)]
    if year is not None or month is not None:
        filtered = []
        for p in out:
            due = p.get("due_at") or p.get("published_at") or p.get("posted_at") or p.get("created") or 0
            try:
                dt = datetime.datetime.fromtimestamp(due, tz=datetime.timezone.utc)
                if year is not None and dt.year != int(year):
                    continue
                if month is not None and dt.month != int(month):
                    continue
                filtered.append(p)
            except Exception:
                continue
        out = filtered
    out = sorted(out, key=lambda p: p.get("due_at", 0))
    if limit is not None:
        off = max(0, int(offset or 0))
        lim = max(1, int(limit))
        return out[off : off + lim]
    elif offset:
        return out[int(offset):]
    return out


def overview() -> dict:
    today = _day(time.time())
    my_posts = _mine()
    rows = []
    all_cs, all_js = creators.all_creators(), jobs.list_jobs()
    for c in all_cs:
        js = [j for j in all_js if j.get("creator") == c["id"]]
        clips = [k for j in js for k in j.get("clips", []) if k.get("status") == "done"]
        ps = [p for p in my_posts if p.get("creator") == c["id"]]
        views = sum(p.get("views") or 0 for p in ps)
        rows.append({
            "id": c["id"], "name": c["name"],
            "state": "recording" if live.active_for(c["id"]) else "waiting" if c.get("auto_watch") and c.get("channel") else "idle",
            "autopost": c.get("autopost") and bool(c.get("accounts")),
            "clips_today": sum(1 for k in clips if _day(k.get("made_at", 0)) == today), "clips_total": len(clips),
            "posted_today": sum(1 for p in ps if p.get("status") == "posted" and _day(p.get("published_at") or p.get("posted_at") or 0) == today),
            "posted_total": sum(1 for p in ps if p.get("status") == "posted"),
            "queued": sum(1 for p in ps if p.get("status") in OPEN),
            "drafts": sum(1 for p in ps if p.get("status") == "draft"),
            "failed": sum(1 for p in ps if p.get("status") == "failed"),
            "views": views, "earnings": round(views / 1000 * c.get("rate_per_1k", 0.0), 2)
        })
    names = {c["id"]: c["name"] for c in all_cs}
    queue = sorted((p for p in my_posts if p.get("status") in OPEN), key=lambda p: p.get("due_at", 0))
    drafts = sorted((p for p in my_posts if p.get("status") == "draft"), key=lambda p: -p.get("created", 0))
    done = sorted((p for p in my_posts if p.get("status") in ("posted", "failed")), key=lambda p: -(p.get("published_at") or p.get("posted_at") or p.get("due_at", 0)))[:25]
    show = [{**{k: v for k, v in p.items() if k != "user"}, "creator_name": names.get(p.get("creator"), "")} for p in queue + drafts + done]

    by_platform = {"youtube": 0, "instagram": 0, "tiktok": 0}
    for p in my_posts:
        plat = p.get("platform")
        if plat in by_platform:
            by_platform[plat] += 1

    next_due = queue[0].get("due_at") if queue else None

    # last 14 days, oldest first, for the home graph
    days = [_day(time.time() - 86400 * i) for i in range(13, -1, -1)]
    made, posted, views = {d: 0 for d in days}, {d: 0 for d in days}, {d: 0 for d in days}
    for j in all_js:
        for k in j.get("clips", []):
            d = _day(k.get("made_at") or j.get("created", 0))
            if k.get("status") == "done" and d in made:
                made[d] += 1
    for p in my_posts:
        p_day = _day(p.get("published_at") or p.get("posted_at") or 0)
        if p.get("status") == "posted" and p_day in posted:
            posted[p_day] += 1
            views[p_day] += p.get("views") or 0
    daily = [{"day": d, "clips": made[d], "posted": posted[d], "views": views[d]} for d in days]

    return {
        "paused": accounts.settings().get("paused", False),
        "creators": rows,
        "posts": show,
        "daily": daily,
        "drafts_count": len(drafts),
        "scheduled_count": len(queue),
        "next_due": next_due,
        "by_platform": by_platform,
        "alerts": alerts.configured(),
        "recording": len(live.active_mine())
    }


def digest_text() -> str:
    o = overview()
    lines = ["ClipFlow daily summary"]
    for r in o["creators"]:
        lines.append(f"- {r['name']}: {r['state']}, {r['clips_today']} clips today, {r['posted_today']} posted today, "
                     f"{r['queued']} waiting, {r['failed']} failed, {r['views']} views")
    if not o["creators"]:
        lines.append("No creators set up yet.")
    if o["paused"]:
        lines.append("Posting is paused.")
    return "\n".join(lines)


def start():
    with _lock:
        for p in _posts:
            if p.get("status") == "posting":  # interrupted mid-upload last time
                p["status"] = "failed"
                p["error"] = "The studio closed during this upload. Check the platform account before retrying to prevent duplicate uploads."
                p["last_error"] = p["error"]
                p.setdefault("history", []).append({
                    "time": time.time(),
                    "event": "server_restart_recovered_interrupted_upload",
                    "had_remote_id": bool(p.get("remote_id") or p.get("external_post_id"))
                })
        _save()
    jobs.on_clip_ready.append(on_clip_ready)
    threading.Thread(target=_run, daemon=True).start()
    threading.Thread(target=_stats, daemon=True).start()
    threading.Thread(target=alerts.digest_loop, args=(digest_text,), daemon=True).start()
    threading.Thread(target=alerts.keep_awake_loop,
                     args=(lambda: bool(live.active()) or any(p.get("status") in OPEN for p in _posts),), daemon=True).start()
