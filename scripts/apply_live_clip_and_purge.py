import re
from pathlib import Path

# =========================================================================
# 1. Update studio/live.py
# =========================================================================
live_path = Path("studio/live.py")
live_code = live_path.read_text(encoding="utf-8")

# Extend clip_last and add clip_range in Session
OLD_CLIP_LAST = """    def clip_last(self, seconds):
        end = self.samples / SR
        if end < 5:
            raise ValueError("Nothing has been recorded yet.")
        self.manual.append({"start": max(0.0, end - seconds), "end": end})"""

NEW_CLIP_LAST = """    def clip_last(self, seconds, title=None):
        end = self.samples / SR
        if end < 5:
            raise ValueError("Nothing has been recorded yet.")
        sec = max(5.0, min(float(seconds), end))
        req = {"start": max(0.0, end - sec), "end": end}
        if title:
            req["why"] = str(title).strip()
        self.manual.append(req)

    def clip_range(self, start, end, title=None):
        total = self.samples / SR
        if total < 5:
            raise ValueError("Nothing has been recorded yet.")
        s = max(0.0, float(start))
        e = min(total, float(end))
        if e <= s:
            raise ValueError("End time must be after start time.")
        if e - s < 3:
            raise ValueError("Clip duration must be at least 3 seconds.")
        if e - s > 900:
            raise ValueError("Single clip duration cannot exceed 15 minutes.")
        req = {"start": s, "end": e}
        if title:
            req["why"] = str(title).strip()
        self.manual.append(req)"""

if OLD_CLIP_LAST in live_code:
    live_code = live_code.replace(OLD_CLIP_LAST, NEW_CLIP_LAST)

# Add clip_stopped_job function at the end of studio/live.py
STOPPED_CLIP_FUNC = """
def clip_stopped_job(job, start=None, end=None, seconds=None, title=None):
    \"\"\"Cut a clip from a stopped live stream recording whose buffer has not been purged.\"\"\"
    p = Path(job["dir"])
    buf = p / "buffer"
    ts_files = list(buf.glob("p*.ts")) if buf.exists() else []
    if not buf.exists() or not ts_files:
        raise ValueError("The raw video buffer for this recording is no longer on disk (it was purged).")

    c = creators.get(job["creator"]) or dict(creators.DEFAULTS)
    segments = []
    seg_clock = 0.0
    for f in sorted(buf.glob("p*.csv")):
        rows = [r.split(",") for r in f.read_text(encoding="utf-8", errors="ignore").splitlines() if r.count(",") >= 2]
        for name, a, b in (r[:3] for r in rows):
            try:
                dur = max(0.0, float(b) - float(a))
            except ValueError:
                continue
            ts_path = buf / name
            if ts_path.exists():
                segments.append((ts_path, seg_clock, seg_clock + dur))
                seg_clock += dur

    if not segments:
        raise ValueError("No video segments found in buffer.")

    total_dur = segments[-1][2]
    if seconds is not None and start is None:
        sec = float(seconds)
        end = total_dur
        start = max(0.0, end - sec)
    else:
        start = max(0.0, float(start or 0.0))
        end = min(total_dur, float(end or total_dur))

    if end <= start:
        raise ValueError("End time must be after start time.")
    if end - start < 3:
        raise ValueError("Clip must be at least 3 seconds long.")

    words = []
    wj = p / "words.json"
    if wj.exists():
        try:
            words = json.loads(wj.read_text(encoding="utf-8"))
        except Exception:
            words = []

    matching_words = [w for w in words if start <= w["s"] <= end]
    text = " ".join(w["w"] for w in matching_words)
    usage.set_context(job.get("creator"), job.get("title") or "Live stream")
    clip_meta = brain.describe(text, job.get("title"), job.get("uploader"))

    existing_ids = [clip.get("id") for clip in job.get("clips", []) if clip.get("id")]
    n = len(existing_ids) + 1
    while f"clip{n:03d}" in existing_ids:
        n += 1
    cid = f"clip{n:03d}"

    clip_meta.update(
        id=cid,
        start=round(start, 2),
        end=round(end, 2),
        score=0,
        style=c.get("style", "bounce"),
        layout=c.get("layout", "blur"),
        status="queued",
        version=0,
        made_at=time.time()
    )
    if title:
        clip_meta["reason"] = str(title).strip()
        clip_meta["title"] = str(title).strip()

    job["clips"].append(clip_meta)
    jobs.save(job)

    PAD = 8
    segs = [s for s in segments if s[2] > start - PAD and s[1] < end + PAD and s[0].exists()]
    if not segs:
        clip_meta.update(status="error", error="Requested time range is not in the recording buffer.")
        jobs.save(job)
        return clip_meta

    (p / "clips").mkdir(exist_ok=True)
    lst = p / "clips" / f"{cid}.txt"
    lst.write_text("".join(f"file '{s[0].as_posix()}'\\n" for s in segs), encoding="utf-8")
    src = p / "clips" / f"{cid}.src.ts"
    try:
        media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                   "-c", "copy", str(src)])
    except Exception as e:
        clip_meta.update(status="error", error=media_safe(e))
        jobs.save(job)
        return clip_meta
    finally:
        lst.unlink(missing_ok=True)

    dur = segs[-1][2] - segs[0][1]
    clip_meta.update(src=str(src), src_offset=round(segs[0][1], 2), src_end=round(segs[0][1] + dur, 2))
    clip_meta["start"] = max(clip_meta["start"], clip_meta["src_offset"])
    clip_meta["end"] = min(clip_meta["end"], clip_meta["src_end"])

    jobs.submit_live(lambda: jobs.render_one(job, clip_meta, words))
    return clip_meta
"""

if "def clip_stopped_job(" not in live_code:
    live_code += "\n" + STOPPED_CLIP_FUNC.strip() + "\n"

live_path.write_text(live_code, encoding="utf-8")
print("Updated studio/live.py!")

# =========================================================================
# 2. Update studio/jobs.py
# =========================================================================
jobs_path = Path("studio/jobs.py")
jobs_code = jobs_path.read_text(encoding="utf-8")

# Add buffer_size_mb and purge functions
PURGE_FUNCS = """
def buffer_size_mb(job) -> float:
    if job.get("kind") != "live":
        return 0.0
    p = Path(job.get("dir", ""))
    buf = p / "buffer"
    total = 0
    if buf.exists():
        total += sum(f.stat().st_size for f in buf.glob("*") if f.is_file())
    clips_dir = p / "clips"
    if clips_dir.exists():
        total += sum(f.stat().st_size for f in clips_dir.glob("*.src.*") if f.is_file())
    return round(total / 1e6, 1)

def purge_live_buffer(jid) -> dict:
    job = get(jid)
    if not job:
        raise ValueError("Recording not found.")
    p = Path(job["dir"])
    buf = p / "buffer"
    clips_dir = p / "clips"
    freed = 0
    if buf.exists():
        for f in buf.glob("*"):
            if f.is_file():
                try:
                    freed += f.stat().st_size
                    f.unlink(missing_ok=True)
                except OSError:
                    pass
    if clips_dir.exists():
        for f in clips_dir.glob("*.src.*"):
            if f.is_file():
                base = f.name.split(".src.")[0]
                mp4 = clips_dir / f"{base}.mp4"
                if mp4.exists():
                    try:
                        freed += f.stat().st_size
                        f.unlink(missing_ok=True)
                    except OSError:
                        pass
    freed_mb = round(freed / 1e6, 1)
    with _lock:
        job["buffer_purged"] = True
        job["buffer_freed_mb"] = round((job.get("buffer_freed_mb") or 0.0) + freed_mb, 1)
    save(job)
    return {"ok": True, "freed_mb": freed_mb, "clips_count": len(job.get("clips") or [])}

def purge_all_live_buffers() -> dict:
    u = ctx.uid()
    count = 0
    total_freed = 0.0
    with _lock:
        my_jobs = [j for j in _by_user.get(u, {}).values() if j.get("kind") == "live" and j.get("status") != "live"]
    for j in my_jobs:
        try:
            res = purge_live_buffer(j["id"])
            if res.get("freed_mb", 0) > 0:
                count += 1
                total_freed += res["freed_mb"]
        except Exception:
            pass
    return {"ok": True, "total_freed_mb": round(total_freed, 1), "purged_count": count}
"""

if "def buffer_size_mb(" not in jobs_code:
    jobs_code += "\n" + PURGE_FUNCS.strip() + "\n"

# In public(job), expose buffer metadata
OLD_PUBLIC_RETURN = """    if job.get("status") == "queued":"""
NEW_PUBLIC_METADATA = """    if job.get("kind") == "live":
        out["buffer_mb"] = buffer_size_mb(job)
        out["buffer_purged"] = bool(job.get("buffer_purged", False))
        out["buffer_freed_mb"] = job.get("buffer_freed_mb", 0.0)
    if job.get("status") == "queued":"""

if OLD_PUBLIC_RETURN in jobs_code and "out[\"buffer_mb\"]" not in jobs_code:
    jobs_code = jobs_code.replace(OLD_PUBLIC_RETURN, NEW_PUBLIC_METADATA)

jobs_path.write_text(jobs_code, encoding="utf-8")
print("Updated studio/jobs.py!")

# =========================================================================
# 3. Update studio/server.py
# =========================================================================
server_path = Path("studio/server.py")
server_code = server_path.read_text(encoding="utf-8")

OLD_CLIP_ENDPOINT = """@app.post("/api/live/{jid}/clip")
def clip_now(jid: str, body: dict = Body(...)):
    s = live.mine(jid)
    if not s or s.ended:
        raise HTTPException(404, "This recording has already ended")
    _throttle("clipnow:" + ctx.uid(), 6, 60, "Give it a moment: your last clips are still being made.")
    if len(s.manual) >= 3:
        raise HTTPException(429, "Give it a moment: your last clips are still being made.")
    try:
        s.clip_last(max(5, min(180, float(body.get("seconds", 30)))))
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    return {"ok": True}"""

NEW_CLIP_ENDPOINT = """@app.post("/api/live/{jid}/clip")
def clip_now(jid: str, body: dict = Body(...)):
    s = live.mine(jid)
    _throttle("clipnow:" + ctx.uid(), 10, 60, "Give it a moment: your last clips are still being made.")
    
    # 1. Active live session
    if s and not s.ended:
        if len(s.manual) >= 5:
            raise HTTPException(429, "Give it a moment: several clips are currently being prepared.")
        try:
            if "start" in body and body["start"] is not None and "end" in body and body["end"] is not None:
                s.clip_range(float(body["start"]), float(body["end"]), body.get("title"))
            else:
                sec = float(body.get("seconds", 30))
                s.clip_last(sec, body.get("title"))
            return {"ok": True, "active": True}
        except (ValueError, TypeError) as e:
            raise HTTPException(400, str(e))
            
    # 2. Stopped live recording with buffer still on disk
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "Recording not found.")
    try:
        clip_res = live.clip_stopped_job(
            job,
            start=body.get("start"),
            end=body.get("end"),
            seconds=body.get("seconds"),
            title=body.get("title")
        )
        return {"ok": True, "active": False, "clip": clip_res}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/live/{jid}/purge-buffer")
def purge_single_live_buffer(jid: str):
    try:
        res = jobs.purge_live_buffer(jid)
        return res
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.post("/api/live/purge-all")
def purge_all_buffers_endpoint():
    res = jobs.purge_all_live_buffers()
    return res


@app.get("/api/live/{jid}/stream-info")
def get_stream_info(jid: str):
    s = live.mine(jid)
    if s and not s.ended:
        elapsed = s.samples / live.SR
        return {"active": True, "elapsed": round(elapsed, 1), "buffer_mb": jobs.buffer_size_mb(s.job)}
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "Recording not found.")
    return {
        "active": False,
        "duration": job.get("duration", 0),
        "buffer_mb": jobs.buffer_size_mb(job),
        "buffer_purged": bool(job.get("buffer_purged", False)),
        "clips_count": len(job.get("clips") or [])
    }"""

if OLD_CLIP_ENDPOINT in server_code:
    server_code = server_code.replace(OLD_CLIP_ENDPOINT, NEW_CLIP_ENDPOINT)

server_path.write_text(server_code, encoding="utf-8")
print("Updated studio/server.py!")

# =========================================================================
# 4. Update web/index.html with Custom Cut and Purge controls
# =========================================================================
index_path = Path("web/index.html")
index_code = index_path.read_text(encoding="utf-8")

# Update liveHtml(j) action buttons
OLD_LIVE_ACTS = """      <div class="lc-acts"><button class="btn primary" data-act="clipnow" data-j="${j.id}" data-s="30">${ic("scissors")}Clip last 30s</button>
        <button class="btn" data-act="clipnow" data-j="${j.id}" data-s="60">Last 60s</button>
        <button class="btn danger" data-act="stoplive" data-j="${j.id}">${ic("stop")}Stop</button></div></div>"""

NEW_LIVE_ACTS = """      <div class="lc-acts" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
        <button class="btn primary sm" data-act="clipnow" data-j="${j.id}" data-s="30" title="Clip last 30 seconds">${ic("scissors")}30s</button>
        <button class="btn sm" data-act="clipnow" data-j="${j.id}" data-s="60" title="Clip last 60 seconds">60s</button>
        <button class="btn sm" data-act="clipnow" data-j="${j.id}" data-s="120" title="Clip last 2 minutes">2 min</button>
        <button class="btn sm" data-act="clipnow" data-j="${j.id}" data-s="300" title="Clip last 5 minutes">5 min</button>
        <button class="btn sm" data-act="customcut" data-j="${j.id}" title="Cut custom duration or time range from this stream" style="background:var(--brand-soft);color:var(--brand);border-color:var(--brand-line);font-weight:600">${ic("scissors")}Custom Cut...</button>
        <button class="btn danger sm" data-act="stoplive" data-j="${j.id}">${ic("stop")}Stop</button>
      </div></div>"""

if OLD_LIVE_ACTS in index_code:
    index_code = index_code.replace(OLD_LIVE_ACTS, NEW_LIVE_ACTS)

# Update jobHtml(j) for finished live jobs to add "Cut More Clips" and "Purge Raw Recording"
OLD_JOB_HEAD_ACTIONS = """${j.clips.some(c => c.status === "done") ? `<button class="btn sm icon ghost" data-act="dlall" data-j="${j.id}" title="Download all clips of this video" aria-label="Download all clips of this video">${ic("down")}</button>` : ""}
        <button class="btn sm icon ghost" data-act="deljob" data-j="${j.id}" title="Delete" aria-label="Delete this video and its clips">${ic("trash")}</button>"""

NEW_JOB_HEAD_ACTIONS = """${j.kind === "live" && j.buffer_mb > 0 ? `<button class="btn sm" data-act="customcut" data-j="${j.id}" title="Cut more clips from this recording's buffer" style="font-size:12px;padding:0 9px;gap:5px">${ic("scissors")}Cut More Clips</button>
        <button class="btn sm ghost" data-act="purgelive" data-j="${j.id}" title="Delete the heavy raw recording video to free disk space (keeps all your clips safe)" style="color:#F87171;font-size:12px;padding:0 9px;gap:5px">${ic("trash")}Purge Raw Video (${j.buffer_mb} MB)</button>` : ""}
        ${j.kind === "live" && j.buffer_purged ? `<span class="pill ok" title="Raw stream recording was deleted to save space. All finished clips preserved." style="font-size:11px;padding:2px 8px">${ic("check")}Raw video purged (${j.buffer_freed_mb || "300+"} MB freed)</span>` : ""}
        ${j.clips.some(c => c.status === "done") ? `<button class="btn sm icon ghost" data-act="dlall" data-j="${j.id}" title="Download all clips of this video" aria-label="Download all clips of this video">${ic("down")}</button>` : ""}
        <button class="btn sm icon ghost" data-act="deljob" data-j="${j.id}" title="Delete" aria-label="Delete this video and its clips">${ic("trash")}</button>"""

if OLD_JOB_HEAD_ACTIONS in index_code:
    index_code = index_code.replace(OLD_JOB_HEAD_ACTIONS, NEW_JOB_HEAD_ACTIONS)

# Add customcut and purgelive click handlers and custom cut modal function
STREAM_CUT_JS = """
function openStreamCutModal(jid) {
  const j = jobOf(jid);
  if (!j) return toast("Recording not found.", "bad");
  const d = $("#formdlg");
  if (!d) return;

  const isLive = j.status === "live";
  const durSec = isLive ? (j.live?.elapsed || 0) : (j.duration || 0);
  const durStr = fmt(durSec);
  const title = j.title || j.source?.name || "Live Stream Recording";

  d.innerHTML = `
    <form method="dialog" class="dlg" style="max-width:520px;width:95vw">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">
        <h2 style="margin:0;font-size:17px;display:flex;align-items:center;gap:8px">
          ${ic("scissors")}Cut Clip from Stream
        </h2>
        <span class="pill" style="background:var(--brand-soft);color:var(--brand);font-weight:600">${durStr} recorded</span>
      </div>
      <p class="help" style="margin-bottom:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
        <b>${esc(title)}</b> · Cut any custom moment or duration from this stream.
      </p>

      <div style="background:var(--muted);border:1px solid var(--line);border-radius:10px;padding:12px;margin-bottom:14px">
        <div style="display:flex;gap:8px;margin-bottom:10px;border-bottom:1px solid var(--line);padding-bottom:8px">
          <label style="cursor:pointer;display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600">
            <input type="radio" name="cut_mode" value="duration" checked onchange="document.getElementById('mode_dur_box').style.display='block';document.getElementById('mode_range_box').style.display='none'">
            Duration from End
          </label>
          <label style="cursor:pointer;display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;margin-left:12px">
            <input type="radio" name="cut_mode" value="range" onchange="document.getElementById('mode_dur_box').style.display='none';document.getElementById('mode_range_box').style.display='block'">
            Exact Time Range
          </label>
        </div>

        <div id="mode_dur_box">
          <label class="f" style="margin-bottom:8px">Quick presets:
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">
              <button type="button" class="btn sm" onclick="document.getElementById('cut_sec').value=30">30s</button>
              <button type="button" class="btn sm" onclick="document.getElementById('cut_sec').value=60">60s</button>
              <button type="button" class="btn sm" onclick="document.getElementById('cut_sec').value=120">2 min</button>
              <button type="button" class="btn sm" onclick="document.getElementById('cut_sec').value=180">3 min</button>
              <button type="button" class="btn sm" onclick="document.getElementById('cut_sec').value=300">5 min</button>
              <button type="button" class="btn sm" onclick="document.getElementById('cut_sec').value=600">10 min</button>
            </div>
          </label>
          <label class="f">Duration in seconds:
            <input type="number" id="cut_sec" min="5" max="900" value="60" style="font-weight:600">
          </label>
        </div>

        <div id="mode_range_box" style="display:none">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <label class="f">Start Time (sec):
              <input type="number" id="cut_start" min="0" max="${Math.round(durSec)}" value="${Math.max(0, Math.round(durSec - 60))}" style="font-weight:600">
            </label>
            <label class="f">End Time (sec):
              <input type="number" id="cut_end" min="5" max="${Math.round(durSec)}" value="${Math.round(durSec)}" style="font-weight:600">
            </label>
          </div>
          <small class="sub" style="margin-top:4px;display:block">Enter start & end timestamps in stream seconds (total stream: ${durStr}).</small>
        </div>
      </div>

      <label class="f" style="margin-bottom:16px">Clip Topic / Title (optional):
        <input id="cut_title" placeholder="e.g. Epic victory, Funny chat moment, Boss fight" maxlength="80">
      </label>

      <div class="dlg-foot" style="display:flex;justify-content:flex-end;gap:8px">
        <button class="btn" value="cancel" type="button" onclick="document.getElementById('formdlg').close()">Cancel</button>
        <button class="btn primary" id="btnDoCut" type="button" style="font-weight:600">
          ${ic("scissors")}Create Clip
        </button>
      </div>
    </form>
  `;

  document.getElementById("btnDoCut").onclick = async () => {
    const btn = document.getElementById("btnDoCut");
    btn.disabled = true;
    btn.innerText = "Queuing clip...";

    const mode = document.querySelector('input[name="cut_mode"]:checked')?.value || "duration";
    const titleVal = document.getElementById("cut_title")?.value?.trim() || "";
    let payload = {};

    if (mode === "duration") {
      const sec = Number(document.getElementById("cut_sec")?.value || 60);
      payload = {seconds: sec, title: titleVal || undefined};
    } else {
      const s = Number(document.getElementById("cut_start")?.value || 0);
      const e = Number(document.getElementById("cut_end")?.value || 60);
      if (e <= s) {
        btn.disabled = false;
        btn.innerText = "Create Clip";
        return toast("End time must be greater than start time.", "bad");
      }
      payload = {start: s, end: e, title: titleVal || undefined};
    }

    try {
      await send(`/api/live/${jid}/clip`, payload);
      d.close();
      toast("Clip queued and rendering! It will appear in your clips below.", "ok");
      tick();
    } catch (err) {
      toast(err.message || "Failed to create clip.", "bad");
      btn.disabled = false;
      btn.innerText = "Create Clip";
    }
  };

  d.returnValue = "ok";
  d.showModal();
}

async function purgeLiveBuffer(jid) {
  const j = jobOf(jid);
  const mb = j?.buffer_mb || "raw";
  if (!await ask("Purge raw recording video?", `Delete the ${mb} MB raw stream buffer to free disk space? All your finished clips stay safe and fully playable.`, "Purge raw video", true)) return;
  try {
    const res = await send(`/api/live/${jid}/purge-buffer`, {});
    toast(`Purged ${res.freed_mb || mb} MB of raw stream video! All ${res.clips_count || 0} clips preserved.`, "ok");
    tick();
  } catch (err) {
    toast(err.message || "Failed to purge buffer.", "bad");
  }
}
"""

if "function openStreamCutModal(" not in index_code:
    index_code = index_code.replace("function jobHtml(j) {", STREAM_CUT_JS + "\nfunction jobHtml(j) {")

# Add click handlers for customcut and purgelive
OLD_ACT_ROUTER = """    if (a === "clipnow") { await send(`/api/live/${d.j}/clip`, {seconds:Number(d.s)}); return toast(`Clipping the last ${d.s} seconds…`, "ok"); }"""
NEW_ACT_ROUTER = """    if (a === "customcut") return openStreamCutModal(d.j);
    if (a === "purgelive") return purgeLiveBuffer(d.j);
    if (a === "purgeallbuffers") {
      if (!await ask("Purge all stream buffers?", "Delete raw recording video files across all finished streams to free gigabytes of disk space? All your finished clips stay safe.", "Purge all", true)) return;
      try {
        const r = await send("/api/live/purge-all", {});
        toast(`Purged ${r.total_freed_mb} MB across ${r.purged_count} streams! All clips preserved.`, "ok");
        if (typeof drawSettings === "function") drawSettings(); else tick();
      } catch (e) { toast(e.message, "bad"); }
      return;
    }
    if (a === "clipnow") { await send(`/api/live/${d.j}/clip`, {seconds:Number(d.s)}); return toast(`Clipping the last ${d.s} seconds…`, "ok"); }"""

if OLD_ACT_ROUTER in index_code:
    index_code = index_code.replace(OLD_ACT_ROUTER, NEW_ACT_ROUTER)

# In Settings -> Storage, add Purge all buffers card
OLD_STOR_CHANGE = """${s.fixed ? `<p class="sub" style="margin-top:16px">This folder is set with CLIPFLOW_DATA in the .env file."""
NEW_STOR_CHANGE = """<div class="card" style="margin-top:16px;background:var(--muted);border:1px solid var(--line);border-radius:10px;padding:14px">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
              <div>
                <h3 style="margin:0;font-size:14px;color:var(--text);display:flex;align-items:center;gap:6px">${ic("trash")}Purge Raw Stream Buffers</h3>
                <p class="sub" style="margin:3px 0 0">Free up disk space on C: by deleting raw video files from finished live streams. All finished clips stay safe.</p>
              </div>
              <button class="btn sm danger" data-act="purgeallbuffers">${ic("trash")}Purge All Stream Buffers</button>
            </div>
          </div>
          ${s.fixed ? `<p class="sub" style="margin-top:16px">This folder is set with CLIPFLOW_DATA in the .env file."""

if OLD_STOR_CHANGE in index_code and "Purge Raw Stream Buffers" not in index_code:
    index_code = index_code.replace(OLD_STOR_CHANGE, NEW_STOR_CHANGE)

index_path.write_text(index_code, encoding="utf-8")
print("Updated web/index.html!")
print("ALL FILES UPDATED SUCCESSFULLY!")
