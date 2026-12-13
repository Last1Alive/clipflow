import os
from pathlib import Path

code = '''

def auto_clip_recording(job, count=5, min_len=15, max_len=60, style=None, layout=None):
    """Automatically find and generate `count` clips from a live stream recording using AI or loudness peaks."""
    p = Path(job["dir"])
    buf = p / "buffer"
    if not buf.exists() or not list(buf.glob("p*.ts")):
        raise ValueError("The raw video buffer for this recording is no longer on disk (it was purged).")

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
    count = max(1, min(20, int(count or 5)))
    min_len = max(5, int(min_len or 15))
    max_len = max(min_len + 5, int(max_len or 60))

    words = []
    wj = p / "words.json"
    if wj.exists():
        try:
            words = json.loads(wj.read_text(encoding="utf-8"))
        except Exception:
            words = []

    c = creators.get(job.get("creator")) or dict(creators.DEFAULTS)
    clip_style = style or c.get("style", "bounce")
    clip_layout = layout or c.get("layout", "blur")

    db = [0.0] * int(total_dur + 1)
    for w in words:
        s_idx = min(len(db) - 1, max(0, int(w.get("s", 0))))
        e_idx = min(len(db) - 1, max(0, int(w.get("e", 0))))
        for idx in range(s_idx, e_idx + 1):
            db[idx] = min(30.0, db[idx] + 8.0)

    cands = []
    try:
        usage.set_context(job.get("creator"), job.get("title") or "Live stream")
        found, ai_info = brain.find_clips(
            words=words,
            db=db,
            duration=total_dur,
            title=job.get("title", ""),
            uploader=job.get("uploader", ""),
            max_clips=count,
            min_len=min_len,
            max_len=max_len,
        )
        cands = found or []
    except Exception:
        cands = []

    if len(cands) < count:
        target_span = (max_len + min_len) / 2
        avail_step = total_dur / (count + 1)
        existing_ranges = [(x["start"], x["end"]) for x in cands]

        for i in range(1, count + 1):
            if len(cands) >= count:
                break
            center = avail_step * i
            s = max(0.0, center - target_span / 2)
            e = min(total_dur, s + target_span)

            win_words = [w for w in words if s - 5 <= w["s"] <= e + 5]
            if win_words:
                s = max(0.0, win_words[0]["s"])
                e = min(total_dur, win_words[-1]["e"])
                if e - s < min_len:
                    e = min(total_dur, s + target_span)

            overlap = False
            for rs, re in existing_ranges:
                if not (e <= rs or s >= re):
                    overlap = True
                    break
            if not overlap and (e - s >= 5):
                text_snippet = " ".join(w["w"] for w in win_words[:10]) if win_words else ""
                title_desc = f"Highlight #{len(cands) + 1}" + (f" - {text_snippet[:26]}..." if text_snippet else "")
                cands.append({
                    "start": round(s, 2),
                    "end": round(e, 2),
                    "score": 88 - len(cands) * 2,
                    "title": title_desc,
                    "reason": f"Highlight moment at {int(s//60)}m {int(s%60)}s",
                    "category": "highlight",
                    "hook": text_snippet[:35] if text_snippet else "Stream highlight"
                })
                existing_ranges.append((s, e))

    cands.sort(key=lambda x: x["start"])
    created_clips = []
    (p / "clips").mkdir(exist_ok=True)
    existing_ids = set(clip.get("id") for clip in job.get("clips", []) if clip.get("id"))

    for c_item in cands[:count]:
        n = 1
        while f"clip{n:03d}" in existing_ids:
            n += 1
        cid = f"clip{n:03d}"
        existing_ids.add(cid)

        c_start = c_item["start"]
        c_end = c_item["end"]

        PAD = 8
        segs = [s for s in segments if s[2] > c_start - PAD and s[1] < c_end + PAD and s[0].exists()]
        if not segs:
            continue

        lst = p / "clips" / f"{cid}.txt"
        lst.write_text("".join(f"file '{s[0].as_posix()}'\\n" for s in segs), encoding="utf-8")
        src = p / "clips" / f"{cid}.src.ts"
        try:
            media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                       "-c", "copy", str(src)])
        except Exception:
            continue
        finally:
            lst.unlink(missing_ok=True)

        dur = segs[-1][2] - segs[0][1]
        clip_dict = {
            "id": cid,
            "start": round(c_start, 2),
            "end": round(c_end, 2),
            "score": c_item.get("score", 85),
            "title": c_item.get("title", f"Clip {cid}"),
            "reason": c_item.get("reason", "Live stream highlight"),
            "category": c_item.get("category", "highlight"),
            "hook": c_item.get("hook", ""),
            "style": clip_style,
            "layout": clip_layout,
            "status": "queued",
            "version": 0,
            "made_at": time.time(),
            "src": str(src),
            "src_offset": round(segs[0][1], 2),
            "src_end": round(segs[0][1] + dur, 2)
        }
        clip_dict["start"] = max(clip_dict["start"], clip_dict["src_offset"])
        clip_dict["end"] = min(clip_dict["end"], clip_dict["src_end"])

        job["clips"].append(clip_dict)
        created_clips.append(clip_dict)

        jobs.submit_live(lambda cl=clip_dict: jobs.render_one(job, cl, words))

    jobs.save(job)
    return created_clips
'''

live_path = Path("studio/live.py")
content = live_path.read_text(encoding="utf-8")
if "def auto_clip_recording" not in content:
    with open(live_path, "a", encoding="utf-8") as f:
        f.write(code)
    print("Added auto_clip_recording to studio/live.py successfully!")
else:
    print("Already present in studio/live.py")
