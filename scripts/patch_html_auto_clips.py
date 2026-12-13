from pathlib import Path

html_path = Path("web/index.html")
content = html_path.read_text(encoding="utf-8")

old_start = "function openStreamCutModal(jid) {"
old_end = "async function purgeLiveBuffer(jid)"

start_pos = content.find(old_start)
end_pos = content.find(old_end)

if start_pos == -1 or end_pos == -1:
    print(f"Error: could not locate function boundaries (start: {start_pos}, end: {end_pos})")
    exit(1)

new_modal_fn = '''function openStreamCutModal(jid) {
  const j = jobOf(jid);
  if (!j) return toast("Recording not found.", "bad");
  const d = $("#formdlg");
  if (!d) return;

  const isLive = j.status === "live";
  const durSec = isLive ? (j.live?.elapsed || 0) : (j.duration || 0);
  const durStr = fmt(durSec);
  const title = j.title || j.source?.name || "Live Stream Recording";

  d.innerHTML = `
    <form method="dialog" class="dlg" style="max-width:540px;width:95vw">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">
        <h2 style="margin:0;font-size:18px;display:flex;align-items:center;gap:8px">
          ${ic("scissors")}Make Clips from Stream
        </h2>
        <span class="pill" style="background:var(--brand-soft);color:var(--brand);font-weight:600">${durStr} recorded</span>
      </div>
      <p class="help" style="margin-bottom:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
        <b>${esc(title)}</b> · Choose how many clips to generate or cut exact moments.
      </p>

      <div style="background:var(--muted);border:1px solid var(--line);border-radius:10px;padding:12px;margin-bottom:14px">
        <div style="display:flex;gap:6px;margin-bottom:12px;border-bottom:1px solid var(--line);padding-bottom:10px;flex-wrap:wrap">
          <label style="cursor:pointer;display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;padding:4px 8px;border-radius:6px;background:rgba(255,139,51,0.12);color:var(--brand)">
            <input type="radio" name="cut_mode" value="autoclips" checked onchange="switchCutMode('autoclips')">
            ✨ Auto-Make Clips (Count)
          </label>
          <label style="cursor:pointer;display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;padding:4px 8px;border-radius:6px">
            <input type="radio" name="cut_mode" value="duration" onchange="switchCutMode('duration')">
            Duration Cut
          </label>
          <label style="cursor:pointer;display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;padding:4px 8px;border-radius:6px">
            <input type="radio" name="cut_mode" value="range" onchange="switchCutMode('range')">
            Exact Time Range
          </label>
        </div>

        <!-- MODE 1: AUTO CLIPS (SPECIFY NUMBER OF CLIPS) -->
        <div id="mode_autoclips_box">
          <label class="f" style="margin-bottom:10px">
            <span style="display:flex;justify-content:space-between;align-items:center">
              <span><b>Number of clips to make:</b></span>
              <span id="clip_count_label" style="font-weight:700;color:var(--brand);font-size:14px">5 clips</span>
            </span>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 8px">
              <button type="button" class="btn sm" onclick="setClipCount(1)">1 clip</button>
              <button type="button" class="btn sm" onclick="setClipCount(3)">3 clips</button>
              <button type="button" class="btn sm primary" id="btn_c5" onclick="setClipCount(5)">5 clips</button>
              <button type="button" class="btn sm" onclick="setClipCount(8)">8 clips</button>
              <button type="button" class="btn sm" onclick="setClipCount(10)">10 clips</button>
              <button type="button" class="btn sm" onclick="setClipCount(15)">15 clips</button>
            </div>
            <div style="display:flex;align-items:center;gap:10px;margin-top:6px">
              <input type="range" id="cut_count_range" min="1" max="20" value="5" style="flex:1;accent-color:var(--brand)" oninput="setClipCount(this.value)">
              <input type="number" id="cut_count" min="1" max="20" value="5" style="width:65px;font-weight:700;text-align:center" oninput="setClipCount(this.value)">
            </div>
          </label>

          <label class="f" style="margin-top:10px">Clip length preference:
            <select id="cut_len_preset" style="margin-top:4px">
              <option value="15_60" selected>Standard Shorts (15s – 60s)</option>
              <option value="15_30">Snappy Highlights (15s – 30s)</option>
              <option value="30_90">Extended Moments (30s – 90s)</option>
              <option value="45_120">Long Format (45s – 120s)</option>
            </select>
          </label>
          <small class="sub" style="display:block;margin-top:6px;line-height:1.4">
            AI scans the entire recording transcript and engagement peaks to automatically extract and caption the best moments.
          </small>
        </div>

        <!-- MODE 2: DURATION CUT -->
        <div id="mode_dur_box" style="display:none">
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
          <label class="f" style="margin-top:8px">Clip Title (optional):
            <input id="cut_title_dur" placeholder="e.g. Crazy moment at the end" maxlength="80">
          </label>
        </div>

        <!-- MODE 3: EXACT RANGE -->
        <div id="mode_range_box" style="display:none">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <label class="f">Start Time (sec):
              <input type="number" id="cut_start" min="0" max="${Math.round(durSec)}" value="${Math.max(0, Math.round(durSec - 60))}" style="font-weight:600">
            </label>
            <label class="f">End Time (sec):
              <input type="number" id="cut_end" min="5" max="${Math.round(durSec)}" value="${Math.round(durSec)}" style="font-weight:600">
            </label>
          </div>
          <small class="sub" style="margin-top:4px;display:block">Enter start & end timestamps in stream seconds (total: ${durStr}).</small>
          <label class="f" style="margin-top:8px">Clip Title (optional):
            <input id="cut_title_range" placeholder="e.g. Stream climax" maxlength="80">
          </label>
        </div>
      </div>

      <div class="dlg-foot" style="display:flex;justify-content:flex-end;gap:8px">
        <button class="btn" value="cancel" type="button" onclick="document.getElementById('formdlg').close()">Cancel</button>
        <button class="btn primary" id="btnDoCut" type="button" style="font-weight:600">
          ✨ Generate 5 Clips
        </button>
      </div>
    </form>
  `;

  window.setClipCount = function(n) {
    n = Math.max(1, Math.min(20, parseInt(n) || 1));
    const range = document.getElementById("cut_count_range");
    const num = document.getElementById("cut_count");
    const lbl = document.getElementById("clip_count_label");
    const btn = document.getElementById("btnDoCut");
    if (range) range.value = n;
    if (num) num.value = n;
    if (lbl) lbl.innerText = n + (n === 1 ? " clip" : " clips");
    const mode = document.querySelector('input[name="cut_mode"]:checked')?.value || "autoclips";
    if (mode === "autoclips" && btn) {
      btn.innerHTML = `✨ Generate ${n} ${n === 1 ? "Clip" : "Clips"}`;
    }
  };

  window.switchCutMode = function(m) {
    const bAuto = document.getElementById("mode_autoclips_box");
    const bDur = document.getElementById("mode_dur_box");
    const bRange = document.getElementById("mode_range_box");
    const btn = document.getElementById("btnDoCut");
    if (bAuto) bAuto.style.display = m === "autoclips" ? "block" : "none";
    if (bDur) bDur.style.display = m === "duration" ? "block" : "none";
    if (bRange) bRange.style.display = m === "range" ? "block" : "none";
    if (btn) {
      if (m === "autoclips") {
        const c = document.getElementById("cut_count")?.value || 5;
        btn.innerHTML = `✨ Generate ${c} ${c == 1 ? "Clip" : "Clips"}`;
      } else if (m === "duration") {
        btn.innerHTML = `${ic("scissors")}Cut Duration Clip`;
      } else {
        btn.innerHTML = `${ic("scissors")}Cut Range Clip`;
      }
    }
  };

  document.getElementById("btnDoCut").onclick = async () => {
    const btn = document.getElementById("btnDoCut");
    const mode = document.querySelector('input[name="cut_mode"]:checked')?.value || "autoclips";
    btn.disabled = true;

    if (mode === "autoclips") {
      const count = Math.max(1, Math.min(20, parseInt(document.getElementById("cut_count")?.value || 5)));
      const lenVal = document.getElementById("cut_len_preset")?.value || "15_60";
      const [minLen, maxLen] = lenVal.split("_").map(Number);
      btn.innerText = `Analyzing stream & creating ${count} clips...`;

      try {
        const res = await send(`/api/live/${jid}/auto-clips`, {
          count: count,
          min_len: minLen,
          max_len: maxLen
        });
        d.close();
        toast(`Success! Created ${res.count || count} clips. They are now rendering in your clips below.`, "ok");
        if (typeof tick === "function") tick();
      } catch (err) {
        toast(err.message || "Failed to auto-generate clips.", "bad");
        btn.disabled = false;
        btn.innerText = `✨ Generate ${count} Clips`;
      }
    } else if (mode === "duration") {
      btn.innerText = "Queuing clip...";
      const sec = Number(document.getElementById("cut_sec")?.value || 60);
      const titleVal = document.getElementById("cut_title_dur")?.value?.trim() || "";
      try {
        await send(`/api/live/${jid}/clip`, {seconds: sec, title: titleVal || undefined});
        d.close();
        toast("Clip queued and rendering! It will appear in your clips below.", "ok");
        if (typeof tick === "function") tick();
      } catch (err) {
        toast(err.message || "Failed to create clip.", "bad");
        btn.disabled = false;
        btn.innerText = "Cut Duration Clip";
      }
    } else {
      btn.innerText = "Queuing clip...";
      const s = Number(document.getElementById("cut_start")?.value || 0);
      const e = Number(document.getElementById("cut_end")?.value || 60);
      const titleVal = document.getElementById("cut_title_range")?.value?.trim() || "";
      if (e <= s) {
        btn.disabled = false;
        btn.innerText = "Cut Range Clip";
        return toast("End time must be greater than start time.", "bad");
      }
      try {
        await send(`/api/live/${jid}/clip`, {start: s, end: e, title: titleVal || undefined});
        d.close();
        toast("Clip queued and rendering! It will appear in your clips below.", "ok");
        if (typeof tick === "function") tick();
      } catch (err) {
        toast(err.message || "Failed to create clip.", "bad");
        btn.disabled = false;
        btn.innerText = "Cut Range Clip";
      }
    }
  };

  d.returnValue = "ok";
  d.showModal();
}

'''

content = content[:start_pos] + new_modal_fn + content[end_pos:]
html_path.write_text(content, encoding="utf-8")
print("Updated openStreamCutModal in web/index.html successfully!")
