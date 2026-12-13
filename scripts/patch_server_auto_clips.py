from pathlib import Path

server_path = Path("studio/server.py")
content = server_path.read_text(encoding="utf-8")

auto_clips_endpoint = """
@app.post("/api/live/{jid}/auto-clips")
def auto_clips_endpoint(jid: str, body: dict = Body(...)):
    _throttle("autoclips:" + ctx.uid(), 5, 60, "Give it a moment: clip generation is currently running.")
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "Recording not found.")
    try:
        count = int(body.get("count", 5))
        min_len = int(body.get("min_len", 15))
        max_len = int(body.get("max_len", 60))
        style = body.get("style")
        layout = body.get("layout")
        clips = live.auto_clip_recording(job, count=count, min_len=min_len, max_len=max_len, style=style, layout=layout)
        return {"ok": True, "count": len(clips), "clips": clips}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to generate clips: {e}")
"""

target = '@app.post("/api/live/{jid}/purge-buffer")'
if "/api/live/{jid}/auto-clips" not in content:
    idx = content.find(target)
    if idx != -1:
        new_content = content[:idx] + auto_clips_endpoint + "\n\n" + content[idx:]
        server_path.write_text(new_content, encoding="utf-8")
        print("Added /api/live/{jid}/auto-clips successfully!")
    else:
        print("Target not found in studio/server.py")
else:
    print("Already present in studio/server.py")
