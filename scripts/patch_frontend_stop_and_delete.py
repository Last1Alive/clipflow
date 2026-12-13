import re
from pathlib import Path

html_file = Path("web/index.html")
html_text = html_file.read_text(encoding="utf-8")

# 1. Update liveHtml to add delete button
old_live_btn = '<button class="btn danger sm" data-act="stoplive" data-j="${j.id}">${ic("stop")}Stop</button>'
new_live_btn = '<button class="btn danger sm" data-act="stoplive" data-j="${j.id}">${ic("stop")}Stop</button>\n        <button class="btn sm icon ghost" data-act="deljob" data-j="${j.id}" title="Stop and permanently delete all data for this stream" aria-label="Delete this stream and its data" style="color:#F87171">${ic("trash")}</button>'

if 'data-act="deljob" data-j="${j.id}" title="Stop and permanently delete all data for this stream"' not in html_text:
    html_text = html_text.replace(old_live_btn, new_live_btn, 1)
    print("Added deljob button to liveHtml")

# 2. Update jobHtml
old_job_html_pat = re.compile(r'function jobHtml\(j\)\s*\{.*?(?=/\* ---- selecting several videos)', re.DOTALL)

new_job_html = """function jobHtml(j) {
  if (j.status === "live") return liveHtml(j);
  const busy = j.status === "queued" || j.status === "running";
  const who = !creatorId() && j.creator ? S.creators.find(c => c.id === j.creator)?.name : "";
  const meta = [who, j.uploader, j.duration ? fmt(j.duration) + " long" : "", j.clips.length ? j.clips.length + (j.clips.length === 1 ? " clip" : " clips") : "",
                j.took ? "made in " + fmt(j.took) : "", j.kind === "live" ? "recording, " + j.stage.toLowerCase() : ""].filter(Boolean).map(esc).join(" · ");
  const pic = j.thumb ? `<img src="/media/${esc(j.id)}/thumb.jpg" alt="" loading="lazy">` : ic(j.source?.type === "file" ? "film" : "link");
  return `<div class="job-head"><div class="jt"><span class="jthumb">${pic}${j.duration ? `<span class="du">${fmt(j.duration)}</span>` : ""}</span><div style="min-width:0"><h3>${esc(j.title || j.source.name)}</h3><p class="sub">${meta}</p></div></div>
      <div class="row" style="flex-wrap:nowrap;gap:6px;align-items:center">
        ${busy ? `
          <button class="btn sm danger" data-act="stopjob" data-j="${j.id}" title="Stop processing this video immediately" style="font-size:12px;padding:0 10px;gap:5px;font-weight:600">${ic("stop")}Stop</button>
          <button class="btn sm icon ghost" data-act="deljob" data-j="${j.id}" title="Stop and permanently delete all data for this video" aria-label="Delete this video and all its data" style="color:#F87171">${ic("trash")}</button>
        ` : `
          ${j.status === "cancelled" ? `<span class="pill warn" style="font-size:11px;padding:2px 8px">${ic("warn")}Cancelled</span>` : ""}
          ${j.kind === "live" && j.buffer_mb > 0 ? `<button class="btn sm" data-act="customcut" data-j="${j.id}" title="Cut more clips from this recording's buffer" style="font-size:12px;padding:0 9px;gap:5px">${ic("scissors")}Cut More Clips</button>
          <button class="btn sm ghost" data-act="purgelive" data-j="${j.id}" title="Delete the heavy raw recording video to free disk space (keeps all your clips safe)" style="color:#F87171;font-size:12px;padding:0 9px;gap:5px">${ic("trash")}Purge Raw Video (${j.buffer_mb} MB)</button>` : ""}
          ${j.kind === "live" && j.buffer_purged ? `<span class="pill ok" title="Raw stream recording was deleted to save space. All finished clips preserved." style="font-size:11px;padding:2px 8px">${ic("check")}Raw video purged (${j.buffer_freed_mb || "300+"} MB freed)</span>` : ""}
          ${j.clips.some(c => c.status === "done") ? `<button class="btn sm icon ghost" data-act="dlall" data-j="${j.id}" title="Download all clips of this video" aria-label="Download all clips of this video">${ic("down")}</button>` : ""}
          <button class="btn sm icon ghost" data-act="deljob" data-j="${j.id}" title="Delete this video and its data" aria-label="Delete this video and its clips">${ic("trash")}</button>
          <label class="selck" title="Select this video and its clips"><input type="checkbox" data-sel="j:${j.id}" ${sel().has("j:" + j.id) ? "checked" : ""} aria-label="Select this video"></label>
        `}</div></div>
    ${busy ? `<div class="bar"><i style="width:${Math.round(j.progress * 100)}%"></i></div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:4px">
        <p class="sub" style="margin:0">${esc(j.stage)} · ${Math.round(j.progress * 100)}%</p>
        <button class="btn sm danger ghost" data-act="stopjob" data-j="${j.id}" style="font-size:11px;padding:2px 8px;gap:4px">
          ${ic("stop")}Stop process
        </button>
      </div>` : ""}
    ${j.status === "cancelled" ? `<p class="sub" style="margin-top:6px;color:var(--dim)">${esc(j.stage || "Stopped by you")} · <button class="btn sm ghost" data-act="deljob" data-j="${j.id}" style="font-size:11px;padding:0 6px;color:#F87171;margin-left:4px">${ic("trash")}Clear all data</button></p>` : ""}
    ${j.status === "done" && !j.clips.length ? `<p class="sub">${esc(j.stage)}</p>` : ""}
    ${j.error ? `<div class="err">${esc(j.error)}<button class="rep" data-act="report" data-ctx="${esc("Video failed: " + (j.title || j.source.name || "") + " | " + j.error)}">Report this</button></div>` : ""}${j.ai?.note ? `<p class="sub">${esc(j.ai.note)}</p>` : ""}
    ${j.clips.length ? `<div class="grid">${j.clips.map(c => clipHtml(j, c)).join("")}</div>` : ""}`;
}
"""

html_text = old_job_html_pat.sub(new_job_html, html_text)
print("Updated jobHtml in web/index.html")

# 3. Update click handlers
old_del_handler = """    if (a === "deljob") {
      if (!await ask("Delete this video?", "The video and all of its clips are permanently deleted. This cannot be undone.", "Delete", true)) return;
      await api(`/api/jobs/${d.j}`, {method:"DELETE"}); toast("Deleted"); return tick();
    }"""

new_del_handler = """    if (a === "stopjob") {
      if (!await ask("Stop processing this video?", "ClipFlow will immediately halt downloading, transcribing, and clip generation for this video.", "Stop process", true)) return;
      try {
        await api(`/api/jobs/${d.j}/stop`, {method: "POST"});
        toast("Processing stopped", "ok");
        return tick();
      } catch (err) {
        toast(err.message || "Failed to stop processing.", "bad");
      }
      return;
    }
    if (a === "deljob") {
      const targetJob = jobOf(d.j);
      const isWorking = targetJob && (targetJob.status === "running" || targetJob.status === "queued" || targetJob.status === "live");
      const title = isWorking ? "Stop and delete this video?" : "Delete this video & all data?";
      const msg = isWorking 
        ? "This will immediately halt processing and permanently remove the video, transcripts, temporary cache, and all its clips from disk."
        : "The video, all transcripts, and all of its clips will be permanently deleted from disk. This cannot be undone.";
      if (!await ask(title, msg, "Delete & clear data", true)) return;
      try {
        await api(`/api/jobs/${d.j}`, {method: "DELETE"});
        toast("Video and all related data deleted", "ok");
        return tick();
      } catch (err) {
        toast(err.message || "Failed to delete video.", "bad");
      }
      return;
    }"""

if 'if (a === "stopjob")' not in html_text:
    html_text = html_text.replace(old_del_handler, new_del_handler, 1)
    print("Added stopjob and enhanced deljob handlers")

html_file.write_text(html_text, encoding="utf-8")
print("Finished patching web/index.html")
