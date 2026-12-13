import re
from pathlib import Path

# ==============================================================================
# 1. PATCH studio/jobs.py
# ==============================================================================
jobs_file = Path("studio/jobs.py")
jobs_text = jobs_file.read_text(encoding="utf-8")

cancellation_definitions = """
_cancelled_jobs: set = set()
_cancel_lock = threading.Lock()

class JobCancelled(Exception):
    pass

def cancel_job(jid: str, note: str = "Stopped by you") -> bool:
    \"\"\"Signals a running or queued job to stop immediately.\"\"\"
    with _cancel_lock:
        _cancelled_jobs.add(jid)

    # 1. Stop active live session if applicable
    try:
        from . import live
        if jid in live.SESSIONS:
            live.SESSIONS[jid].stop(note)
    except Exception:
        pass

    # 2. Update in-memory job state so UI updates immediately
    with _lock:
        job = _jobs.get(jid)
        if job:
            for c in job.get("clips", []):
                if c.get("status") in ("queued", "rendering"):
                    c.update(status="cancelled", error="Cancelled by user")
            _set(job, status="cancelled", stage=note, error=None)
            ctx.bump(job["user"])
            save(job)
            return True
    return False

def is_cancelled(jid: str) -> bool:
    with _cancel_lock:
        return jid in _cancelled_jobs

def clear_cancellation(jid: str):
    with _cancel_lock:
        _cancelled_jobs.discard(jid)
"""

if "_cancelled_jobs" not in jobs_text:
    idx = jobs_text.find("on_clip_ready: list = []")
    if idx != -1:
        jobs_text = jobs_text[:idx] + cancellation_definitions + "\n" + jobs_text[idx:]
        print("Added cancellation definitions to studio/jobs.py")

# Update delete(jid)
old_delete_pat = re.compile(r'def delete\(jid\):.*?(?=def request_render)', re.DOTALL)
new_delete = """def delete(jid):
    cancel_job(jid, "Deleted by user")
    with _lock:
        job = _jobs.pop(jid, None)
        if job:
            _by_user.get(job["user"], {}).pop(jid, None)
    if job:
        ctx.bump(job["user"])
        job_dir = Path(job["dir"])
        def _wipe():
            for _ in range(8):
                try:
                    if job_dir.exists():
                        shutil.rmtree(job_dir, ignore_errors=True)
                    if not job_dir.exists():
                        break
                except Exception:
                    pass
                time.sleep(0.4)
            clear_cancellation(jid)
        threading.Thread(target=_wipe, daemon=True).start()
    else:
        clear_cancellation(jid)
    return bool(job)


"""
jobs_text = old_delete_pat.sub(new_delete, jobs_text)

# Add cancellation check in _run_job
if "if is_cancelled(job[\"id\"]):" not in jobs_text:
    target = 'resuming = bool(job.pop("resume", False)) and (d / "words.json").is_file()'
    replacement = 'if is_cancelled(job["id"]):\n        raise JobCancelled("Stopped by you")\n    ' + target
    jobs_text = jobs_text.replace(target, replacement, 1)

    # In audio download callback
    old_audio_dl = 'audio_file = media.download_audio(src["url"], d, lambda p: _set(job, progress=0.03 + 0.1 * p))'
    new_audio_dl = '''def _audio_p(p):
            if is_cancelled(job["id"]): raise JobCancelled("Stopped by you")
            _set(job, progress=0.03 + 0.1 * p)
        audio_file = media.download_audio(src["url"], d, _audio_p)'''
    jobs_text = jobs_text.replace(old_audio_dl, new_audio_dl, 1)

    # In blocks loop
    target_block = 'for bi, (a, b) in enumerate(blocks):'
    replacement_block = '''for bi, (a, b) in enumerate(blocks):
        if is_cancelled(job["id"]):
            ahead.shutdown(wait=False, cancel_futures=True)
            renders.shutdown(wait=False, cancel_futures=True)
            raise JobCancelled("Stopped by you")'''
    jobs_text = jobs_text.replace(target_block, replacement_block, 1)

    # In _worker exception handling
    target_worker_exc = 'except Exception as e:  # noqa: BLE001'
    replacement_worker_exc = '''except JobCancelled as e:
            if kind == "job":
                for c in job.get("clips", []):
                    if c.get("status") in ("queued", "rendering"):
                        c.update(status="cancelled", error="Cancelled by user")
                _set(job, status="cancelled", stage=str(e), error=None)
                creators.log(job["creator"], f"Video stopped: {e}")
        except Exception as e:  # noqa: BLE001'''
    jobs_text = jobs_text.replace(target_worker_exc, replacement_worker_exc, 1)
    print("Added cancellation hooks in _run_job and _worker")

jobs_file.write_text(jobs_text, encoding="utf-8")


# ==============================================================================
# 2. PATCH studio/server.py
# ==============================================================================
server_file = Path("studio/server.py")
server_text = server_file.read_text(encoding="utf-8")

# Replace delete_job
old_del_job_pat = re.compile(r'@app\.delete\("/api/jobs/\{jid\}"\)\s*def delete_job\(jid: str\):.*?(?=def _pairs)', re.DOTALL)
new_del_job = """@app.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    job = _job_or_404(jid)
    # 1. Stop if live stream
    if jid in live.SESSIONS:
        try:
            live.SESSIONS[jid].stop("Deleted by user")
        except Exception:
            pass
    # 2. Stop if running/queued video
    jobs.cancel_job(jid, "Deleted by user")
    # 3. Permanently wipe all files and data
    jobs.delete(jid)
    return {"ok": True}


@app.post("/api/jobs/{jid}/stop")
@app.post("/api/jobs/{jid}/cancel")
def stop_single_job(jid: str):
    job = _job_or_404(jid)
    if jid in live.SESSIONS:
        try:
            live.SESSIONS[jid].stop("Stopped by you")
            return {"ok": True, "status": "stopped"}
        except Exception as e:
            raise HTTPException(400, str(e))
    stopped = jobs.cancel_job(jid, "Stopped by you")
    return {"ok": stopped, "status": "cancelled"}


"""
server_text = old_del_job_pat.sub(new_del_job, server_text)
server_file.write_text(server_text, encoding="utf-8")
print("Updated /api/jobs/{jid} and added /api/jobs/{jid}/stop in studio/server.py")
