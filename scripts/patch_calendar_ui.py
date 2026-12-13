# -*- coding: utf-8 -*-
import os

target_path = r'C:\Users\aryan\.gemini\antigravity\scratch\ClipFlow\web\index.html'
with open(target_path, 'r', encoding='utf-8') as f:
    text = f.read()

# Verify markers
marker_settings = '/* ============================================================ settings */'
if marker_settings not in text:
    raise ValueError('Marker settings not found')

calendar_module_js = r'''
/* ============================================================ schedule & calendar */
function platIcon(p, sz = 16) {
  const plat = String(p || "").toLowerCase();
  if (plat.includes("youtube")) {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><path fill="#EF4444" d="M23.5 6.19a3.02 3.02 0 0 0-2.12-2.14C19.5 3.55 12 3.55 12 3.55s-7.5 0-9.38.5A3.02 3.02 0 0 0 .5 6.19C0 8.07 0 12 0 12s0 3.93.5 5.81a3.02 3.02 0 0 0 2.12 2.14c1.88.5 9.38.5 9.38.5s7.5 0 9.38-.5a3.02 3.02 0 0 0 2.12-2.14C24 15.93 24 12 24 12s0-3.93-.5-5.81zM9.55 15.57V8.43L15.82 12l-6.27 3.57z"/></svg>`;
  }
  if (plat.includes("tiktok")) {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><path fill="#111" d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.24 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-3.63.07-7.27.08-10.9v-8.2z"/></svg>`;
  }
  if (plat.includes("instagram")) {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><path fill="#E1306C" d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/></svg>`;
  }
  return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path stroke="currentColor" stroke-width="2" d="M12 6v6l4 2"/></svg>`;
}

S.sched = {
  posts: [],
  metrics: { total_scheduled: 0, next_pub: null, published_today: 0, drafts: 0, failed: 0, platforms: {} },
  viewMode: "month",
  curDate: new Date(),
  filters: { platform: "", status: "", search: "" },
  loading: false
};

function parsePostDate(due_at) {
  if (!due_at) return null;
  if (typeof due_at === "number") return new Date(due_at * 1000);
  const d = new Date(due_at);
  return isNaN(d.getTime()) ? null : d;
}

function toDateKey(d) {
  if (!d) return "";
  const pad = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function toTimeStr(d) {
  if (!d) return "";
  const pad = n => String(n).padStart(2, "0");
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function toDatetimeLocal(d) {
  const dt = (d instanceof Date) ? d : new Date(d);
  if (isNaN(dt.getTime())) return "";
  const pad = n => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function computeScheduleMetrics() {
  const now = Math.floor(Date.now() / 1000);
  const todayStart = new Date(); todayStart.setHours(0,0,0,0);
  const todayStartTs = Math.floor(todayStart.getTime() / 1000);
  const todayEndTs = todayStartTs + 86400;

  let total = 0, drafts = 0, failed = 0, pubToday = 0;
  let nextPub = null;
  const plats = {};

  for (const p of S.sched.posts) {
    const plat = p.platform || "other";
    plats[plat] = (plats[plat] || 0) + 1;
    if (p.status === "scheduled") {
      total++;
      const dt = parsePostDate(p.due_at);
      if (dt) {
        const ts = Math.floor(dt.getTime() / 1000);
        if (ts > now && (!nextPub || ts < nextPub)) nextPub = ts;
      }
    } else if (p.status === "draft") {
      drafts++;
    } else if (p.status === "failed") {
      failed++;
    } else if (p.status === "posted") {
      const pubTs = p.published_at || p.updated_at || 0;
      if (pubTs >= todayStartTs && pubTs < todayEndTs) pubToday++;
    }
  }

  S.sched.metrics = {
    total_scheduled: total,
    next_pub: nextPub,
    published_today: pubToday,
    drafts: drafts,
    failed: failed,
    platforms: plats
  };
}

async function loadSchedule() {
  try {
    S.sched.loading = true;
    const res = await api("/api/posts?limit=150");
    S.sched.posts = (res && res.posts) ? res.posts : [];
    computeScheduleMetrics();
    if (S.view === "schedule") drawSchedule();
  } catch (e) {
    console.error("Failed to load schedule:", e);
  } finally {
    S.sched.loading = false;
  }
}

function getFilteredPosts() {
  const { platform, status, search } = S.sched.filters;
  const q = (search || "").toLowerCase().trim();
  return S.sched.posts.filter(p => {
    if (platform && p.platform !== platform) return false;
    if (status && p.status !== status) return false;
    if (q) {
      const txt = `${p.title || ""} ${p.description || ""} ${p.account_name || ""} ${p.platform || ""} ${p.status || ""}`.toLowerCase();
      if (!txt.includes(q)) return false;
    }
    return true;
  });
}

function calStatusBadge(st) {
  const s = String(st || "scheduled").toLowerCase();
  if (s === "scheduled") return `<span class="cal-status-pill cal-st-scheduled">${ic("calendar")}Scheduled</span>`;
  if (s === "draft") return `<span class="cal-status-pill cal-st-draft">${ic("file")}Draft</span>`;
  if (s === "posting") return `<span class="cal-status-pill cal-st-posting">${ic("bolt")}Publishing…</span>`;
  if (s === "posted") return `<span class="cal-status-pill cal-st-posted">${ic("check")}Published</span>`;
  if (s === "failed") return `<span class="cal-status-pill cal-st-failed">${ic("warn")}Failed</span>`;
  if (s === "cancelled") return `<span class="cal-status-pill cal-st-cancelled">${ic("x")}Cancelled</span>`;
  return `<span class="cal-status-pill cal-st-draft">${esc(s)}</span>`;
}

function formatCountdown(targetTs) {
  if (!targetTs) return "No upcoming";
  const diffSec = targetTs - Math.floor(Date.now() / 1000);
  if (diffSec <= 0) return "Due now";
  const m = Math.floor(diffSec / 60);
  if (m < 60) return `in ${m}m`;
  const h = Math.floor(m / 60);
  const remM = m % 60;
  if (h < 24) return `in ${h}h ${remM}m`;
  const d = Math.floor(h / 24);
  return `in ${d}d ${h % 24}h`;
}

function getPostThumb(p) {
  if (p.thumbnail_url) return p.thumbnail_url;
  const j = jobOf(p.job);
  const c = j?.clips?.find(x => x.id === p.clip);
  if (c && c.cover) return `/media/${p.job}/${c.cover}`;
  if (c && c.file) return `/media/${p.job}/${c.file}`;
  return "";
}

function drawSchedule() {
  const box = $("#schedView");
  if (!box) return;

  const m = S.sched.metrics;
  const curD = S.sched.curDate;
  const mode = S.sched.viewMode;
  const f = S.sched.filters;

  let periodTitle = "";
  if (mode === "month") {
    periodTitle = curD.toLocaleDateString([], { month: "long", year: "numeric" });
  } else if (mode === "week") {
    const sun = new Date(curD); sun.setDate(curD.getDate() - curD.getDay());
    const sat = new Date(sun); sat.setDate(sun.getDate() + 6);
    periodTitle = `${sun.toLocaleDateString([], { month: "short", day: "numeric" })} – ${sat.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}`;
  } else if (mode === "day") {
    periodTitle = curD.toLocaleDateString([], { weekday: "long", month: "short", day: "numeric", year: "numeric" });
  } else {
    periodTitle = "All Publications";
  }

  const platCounts = Object.entries(m.platforms).map(([k, cnt]) => `
    <span style="display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:600;padding:2px 6px;border-radius:12px;background:#FAF7F5;border:1px solid var(--line-2)">
      ${platIcon(k, 13)} ${esc(k)}: <b>${cnt}</b>
    </span>
  `).join("");

  box.innerHTML = `
    <!-- Top metrics bar -->
    <div class="cal-metrics">
      <div class="cal-metric-card">
        <span class="num">${m.total_scheduled}</span>
        <span class="lbl">${ic("calendar")} Scheduled</span>
      </div>
      <div class="cal-metric-card" style="border-color:#FED7AA;background:#FFFBF8">
        <span class="num" style="color:#C2410C">${formatCountdown(m.next_pub)}</span>
        <span class="lbl">${ic("clock")} Next Publication</span>
      </div>
      <div class="cal-metric-card">
        <span class="num" style="color:#15803D">${m.published_today}</span>
        <span class="lbl">${ic("check")} Published Today</span>
      </div>
      <div class="cal-metric-card">
        <span class="num" style="color:#475569">${m.drafts}</span>
        <span class="lbl">${ic("file")} Drafts</span>
      </div>
      <div class="cal-metric-card" style="${m.failed > 0 ? 'border-color:#FECACA;background:#FEF2F2' : ''}">
        <span class="num" style="${m.failed > 0 ? 'color:#DC2626' : ''}">${m.failed}</span>
        <span class="lbl">${ic("warn")} Attention Needed</span>
      </div>
      <div class="cal-metric-card" style="justify-content:center;gap:4px;">
        <span class="lbl" style="margin-bottom:2px">Platform Channels</span>
        <div style="display:flex;flex-wrap:wrap;gap:4px">${platCounts || '<span class="sub" style="font-size:11px">No posts yet</span>'}</div>
      </div>
    </div>

    <!-- Controls & Filters Toolbar -->
    <div class="cal-toolbar">
      <div class="cal-nav-group">
        <button class="btn icon ghost" data-act="cal-prev" title="Previous" aria-label="Previous period">${ic("arrowl")}</button>
        <button class="btn ghost" data-act="cal-today" style="font-weight:600;padding:5px 10px;">Today</button>
        <button class="btn icon ghost" data-act="cal-next" title="Next" aria-label="Next period">${ic("arrowr")}</button>
        <h2 class="cal-title">${esc(periodTitle)}</h2>
      </div>

      <div class="cal-view-group">
        <button class="cal-view-btn ${mode === 'month' ? 'on' : ''}" data-act="cal-view" data-mode="month">Month</button>
        <button class="cal-view-btn ${mode === 'week' ? 'on' : ''}" data-act="cal-view" data-mode="week">Week</button>
        <button class="cal-view-btn ${mode === 'day' ? 'on' : ''}" data-act="cal-view" data-mode="day">Day</button>
        <button class="cal-view-btn ${mode === 'list' ? 'on' : ''}" data-act="cal-view" data-mode="list">List</button>
      </div>

      <div class="cal-filter-group">
        <select class="cal-select" id="calPlatformFilter" onchange="S.sched.filters.platform=this.value;drawSchedule();">
          <option value="" ${f.platform === '' ? 'selected' : ''}>All Platforms</option>
          <option value="youtube" ${f.platform === 'youtube' ? 'selected' : ''}>YouTube</option>
          <option value="tiktok" ${f.platform === 'tiktok' ? 'selected' : ''}>TikTok</option>
          <option value="instagram" ${f.platform === 'instagram' ? 'selected' : ''}>Instagram</option>
        </select>
        <select class="cal-select" id="calStatusFilter" onchange="S.sched.filters.status=this.value;drawSchedule();">
          <option value="" ${f.status === '' ? 'selected' : ''}>All Statuses</option>
          <option value="scheduled" ${f.status === 'scheduled' ? 'selected' : ''}>Scheduled</option>
          <option value="draft" ${f.status === 'draft' ? 'selected' : ''}>Draft</option>
          <option value="posting" ${f.status === 'posting' ? 'selected' : ''}>Publishing</option>
          <option value="posted" ${f.status === 'posted' ? 'selected' : ''}>Published</option>
          <option value="failed" ${f.status === 'failed' ? 'selected' : ''}>Failed</option>
          <option value="cancelled" ${f.status === 'cancelled' ? 'selected' : ''}>Cancelled</option>
        </select>
        <div class="cal-search-wrap">
          <span class="cal-search-ic">${ic("search")}</span>
          <input type="text" class="cal-search-input" id="calSearchInput" placeholder="Search posts…" value="${esc(f.search)}" oninput="S.sched.filters.search=this.value;drawSchedule();">
        </div>
        <button class="btn icon ghost" data-act="cal-refresh" title="Refresh" aria-label="Refresh schedule">${ic("bolt")}</button>
      </div>
    </div>

    <!-- Active View Content -->
    <div id="calActiveContent" style="min-height:480px;"></div>
  `;

  const container = $("#calActiveContent");
  if (!container) return;

  if (mode === "month") drawCalMonth(container);
  else if (mode === "week") drawCalWeek(container);
  else if (mode === "day") drawCalDay(container);
  else drawCalList(container);
}

/* ------------------------------------------------------------ Month View */
function drawCalMonth(container) {
  const curD = S.sched.curDate;
  const yr = curD.getFullYear(), mo = curD.getMonth();
  const firstDayOfMonth = new Date(yr, mo, 1);
  const startDayIdx = firstDayOfMonth.getDay();
  const totalDaysInMonth = new Date(yr, mo + 1, 0).getDate();
  const totalDaysPrevMonth = new Date(yr, mo, 0).getDate();

  const todayKey = toDateKey(new Date());
  const posts = getFilteredPosts();

  const postsByDate = {};
  posts.forEach(p => {
    const dt = parsePostDate(p.due_at) || (p.status === "draft" ? parsePostDate(p.created_at) : null);
    if (dt) {
      const k = toDateKey(dt);
      (postsByDate[k] ??= []).push(p);
    }
  });

  const dayHeaders = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(d => `<div class="cal-month-head-cell">${d}</div>`).join("");

  const cells = [];
  for (let i = startDayIdx - 1; i >= 0; i--) {
    const dNum = totalDaysPrevMonth - i;
    const prevDate = new Date(yr, mo - 1, dNum);
    const dateKey = toDateKey(prevDate);
    cells.push(renderMonthCell(prevDate, dateKey, postsByDate[dateKey] || [], true, false));
  }
  for (let dNum = 1; dNum <= totalDaysInMonth; dNum++) {
    const d = new Date(yr, mo, dNum);
    const dateKey = toDateKey(d);
    cells.push(renderMonthCell(d, dateKey, postsByDate[dateKey] || [], false, dateKey === todayKey));
  }
  const remaining = (7 - (cells.length % 7)) % 7;
  for (let dNum = 1; dNum <= remaining; dNum++) {
    const nextDate = new Date(yr, mo + 1, dNum);
    const dateKey = toDateKey(nextDate);
    cells.push(renderMonthCell(nextDate, dateKey, postsByDate[dateKey] || [], true, false));
  }

  container.innerHTML = `
    <div class="cal-month-grid">
      ${dayHeaders}
      ${cells.join("")}
    </div>
  `;
}

function renderMonthCell(d, dateKey, dayPosts, isOut, isToday) {
  const dNum = d.getDate();
  const sorted = [...dayPosts].sort((a,b) => (parsePostDate(a.due_at)?.getTime() || 0) - (parsePostDate(b.due_at)?.getTime() || 0));

  const itemsHtml = sorted.map(p => {
    const dt = parsePostDate(p.due_at);
    const tStr = dt ? toTimeStr(dt) : "Draft";
    const thumb = getPostThumb(p);
    const isLocked = p.status === "posted" || p.status === "posting";

    return `
      <div class="cal-card ${isLocked ? 'locked' : ''}"
           draggable="${!isLocked}"
           ondragstart="calDragStart(event, '${p.id}')"
           data-act="openpost"
           data-pid="${p.id}"
           title="${esc(p.title || 'Untitled Clip')} (${esc(p.status)})">
        ${thumb ? `<img src="${thumb}" class="cal-card-thumb" alt="">` : `<div class="cal-card-thumb cal-thumb-ph">${ic("film")}</div>`}
        <div class="cal-card-body">
          <div class="cal-card-top">
            ${platIcon(p.platform, 13)}
            <span class="cal-card-time">${tStr}</span>
            ${p.youtube_schedule_mode === "youtube_native" ? `<span style="font-size:9px;background:#FED7AA;color:#C2410C;padding:1px 3px;border-radius:3px;font-weight:700">Prem</span>` : ""}
          </div>
          <div class="cal-card-title">${esc(p.title || "Untitled Post")}</div>
        </div>
      </div>
    `;
  }).join("");

  return `
    <div class="cal-month-cell ${isOut ? 'other-month' : ''} ${isToday ? 'today' : ''}"
         data-date="${dateKey}"
         ondragover="calDragOver(event)"
         ondragleave="calDragLeave(event)"
         ondrop="calDrop(event, '${dateKey}')">
      <div class="cal-month-daynum">
        <span class="num-badge">${dNum}</span>
        ${dayPosts.length ? `<span class="cnt-badge">${dayPosts.length}</span>` : ""}
      </div>
      <div class="cal-month-posts">${itemsHtml}</div>
    </div>
  `;
}

/* ------------------------------------------------------------ Week View */
function drawCalWeek(container) {
  const curD = S.sched.curDate;
  const sun = new Date(curD);
  sun.setDate(curD.getDate() - curD.getDay());
  const todayKey = toDateKey(new Date());
  const posts = getFilteredPosts();

  const days = [];
  for (let i = 0; i < 7; i++) {
    const d = new Date(sun);
    d.setDate(sun.getDate() + i);
    days.push(d);
  }

  const postsByDate = {};
  posts.forEach(p => {
    const dt = parsePostDate(p.due_at) || (p.status === "draft" ? parsePostDate(p.created_at) : null);
    if (dt) {
      const k = toDateKey(dt);
      (postsByDate[k] ??= []).push(p);
    }
  });

  const columnsHtml = days.map(d => {
    const dateKey = toDateKey(d);
    const dayName = d.toLocaleDateString([], { weekday: "short" });
    const dayNum = d.toLocaleDateString([], { month: "numeric", day: "numeric" });
    const isToday = dateKey === todayKey;
    const dayPosts = postsByDate[dateKey] || [];
    const sorted = [...dayPosts].sort((a,b) => (parsePostDate(a.due_at)?.getTime() || 0) - (parsePostDate(b.due_at)?.getTime() || 0));

    const cardsHtml = sorted.length ? sorted.map(p => {
      const dt = parsePostDate(p.due_at);
      const tStr = dt ? toTimeStr(dt) : "Draft";
      const thumb = getPostThumb(p);
      const isLocked = p.status === "posted" || p.status === "posting";

      return `
        <div class="cal-card ${isLocked ? 'locked' : ''}"
             draggable="${!isLocked}"
             ondragstart="calDragStart(event, '${p.id}')"
             data-act="openpost"
             data-pid="${p.id}"
             style="margin-bottom:8px;padding:8px;">
          <div style="display:flex;gap:8px;align-items:center">
            ${thumb ? `<img src="${thumb}" style="width:44px;height:44px;object-fit:cover;border-radius:4px;flex-shrink:0" alt="">` : `<div style="width:44px;height:44px;background:#EAE4DF;border-radius:4px;display:flex;align-items:center;justify-content:center;flex-shrink:0">${ic("film")}</div>`}
            <div style="flex:1;min-width:0">
              <div style="display:flex;align-items:center;gap:4px;font-size:11px">
                ${platIcon(p.platform, 13)}
                <b>${tStr}</b>
              </div>
              <div style="font-weight:600;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:2px 0">${esc(p.title || "Untitled Post")}</div>
              <div>${calStatusBadge(p.status)}</div>
            </div>
          </div>
        </div>
      `;
    }).join("") : `<div style="color:var(--dim);font-size:12px;text-align:center;padding:24px 0;">No posts</div>`;

    return `
      <div class="cal-week-col ${isToday ? 'today' : ''}"
           data-date="${dateKey}"
           ondragover="calDragOver(event)"
           ondragleave="calDragLeave(event)"
           ondrop="calDrop(event, '${dateKey}')">
        <div class="cal-week-head">
          <span class="day-name">${dayName}</span>
          <span class="day-num">${dayNum}</span>
          ${dayPosts.length ? `<span class="cnt-badge">${dayPosts.length}</span>` : ""}
        </div>
        <div class="cal-week-body">${cardsHtml}</div>
      </div>
    `;
  }).join("");

  container.innerHTML = `<div class="cal-week-grid">${columnsHtml}</div>`;
}

/* ------------------------------------------------------------ Day View */
function drawCalDay(container) {
  const curD = S.sched.curDate;
  const curDateKey = toDateKey(curD);
  const posts = getFilteredPosts();

  const dayPosts = posts.filter(p => {
    const dt = parsePostDate(p.due_at) || (p.status === "draft" ? parsePostDate(p.created_at) : null);
    return dt && toDateKey(dt) === curDateKey;
  });

  const byHour = {};
  dayPosts.forEach(p => {
    const dt = parsePostDate(p.due_at);
    const hr = dt ? dt.getHours() : 12;
    (byHour[hr] ??= []).push(p);
  });

  const hoursHtml = [];
  for (let hr = 0; hr < 24; hr++) {
    const hrLabel = `${String(hr).padStart(2, '0')}:00`;
    const hrPosts = byHour[hr] || [];

    const postsHtml = hrPosts.map(p => {
      const dt = parsePostDate(p.due_at);
      const tStr = dt ? toTimeStr(dt) : "Draft";
      const thumb = getPostThumb(p);
      const isLocked = p.status === "posted" || p.status === "posting";

      return `
        <div class="cal-day-card ${isLocked ? 'locked' : ''}"
             draggable="${!isLocked}"
             ondragstart="calDragStart(event, '${p.id}')"
             data-act="openpost"
             data-pid="${p.id}">
          ${thumb ? `<img src="${thumb}" style="width:54px;height:54px;object-fit:cover;border-radius:6px;flex-shrink:0" alt="">` : `<div style="width:54px;height:54px;background:#EAE4DF;border-radius:6px;display:flex;align-items:center;justify-content:center;flex-shrink:0">${ic("film")}</div>`}
          <div style="flex:1;min-width:0">
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:2px">
              ${platIcon(p.platform, 15)}
              <span style="font-size:12px;font-weight:700">${esc(p.account_name || p.platform)}</span>
              <span style="font-size:12px;color:var(--dim);margin-left:auto">${tStr}</span>
              ${calStatusBadge(p.status)}
            </div>
            <div style="font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.title || "Untitled Post")}</div>
            <div style="font-size:11px;color:var(--dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.description || "No description")}</div>
          </div>
        </div>
      `;
    }).join("");

    hoursHtml.push(`
      <div class="cal-day-row">
        <div class="cal-day-time">${hrLabel}</div>
        <div class="cal-day-slot"
             data-date="${curDateKey}"
             data-hour="${hr}"
             ondragover="calDragOver(event)"
             ondragleave="calDragLeave(event)"
             ondrop="calDrop(event, '${curDateKey}', ${hr})">
          ${postsHtml}
        </div>
      </div>
    `);
  }

  container.innerHTML = `
    <div class="cal-day-wrap">
      <div style="padding:12px 16px;background:#fff;border-bottom:1px solid var(--line);font-size:14px;font-weight:600;color:var(--brand-ink)">
        ${curD.toLocaleDateString([], { weekday: "long", month: "long", day: "numeric", year: "numeric" })} · ${dayPosts.length} post${dayPosts.length === 1 ? '' : 's'} scheduled
      </div>
      <div class="cal-day-schedule">${hoursHtml.join("")}</div>
    </div>
  `;
}

/* ------------------------------------------------------------ List View */
function drawCalList(container) {
  const posts = getFilteredPosts();
  if (!posts.length) {
    container.innerHTML = `
      <div class="cal-empty">
        <i>${ic("calendar")}</i>
        <h3>No publications scheduled</h3>
        <p>No posts match the current filter. Open any video clip to schedule publication or use bulk scheduling.</p>
      </div>
    `;
    return;
  }

  const sorted = [...posts].sort((a,b) => {
    const da = parsePostDate(a.due_at)?.getTime() || (a.status === 'draft' ? 1e12 : 0);
    const db = parsePostDate(b.due_at)?.getTime() || (b.status === 'draft' ? 1e12 : 0);
    return da - db;
  });

  const rows = sorted.map(p => {
    const dt = parsePostDate(p.due_at);
    const dateStr = dt ? dt.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" }) : "Draft";
    const timeStr = dt ? toTimeStr(dt) : "--:--";
    const thumb = getPostThumb(p);
    const isLocked = p.status === "posted" || p.status === "posting";

    return `
      <tr>
        <td style="width:60px">
          ${thumb ? `<img src="${thumb}" style="width:50px;height:50px;object-fit:cover;border-radius:4px;" alt="">` : `<div style="width:50px;height:50px;background:#EAE4DF;border-radius:4px;display:flex;align-items:center;justify-content:center;">${ic("film")}</div>`}
        </td>
        <td>
          <div style="font-weight:600;font-size:13px">${esc(p.title || "Untitled Post")}</div>
          <div style="font-size:11px;color:var(--dim);max-width:320px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.description || "")}</div>
        </td>
        <td>
          <div style="display:flex;align-items:center;gap:6px;font-size:12px">
            ${platIcon(p.platform, 15)}
            <span><b>${esc(p.platform)}</b> (${esc(p.account_name || p.account || "Default")})</span>
          </div>
        </td>
        <td>
          <div style="font-size:12px;font-weight:600">${dateStr}</div>
          <div style="font-size:11px;color:var(--dim)">${timeStr} (${esc(p.timezone || "UTC")})</div>
        </td>
        <td>
          ${p.platform === 'youtube' ? `<span style="font-size:11px;padding:2px 6px;border-radius:4px;background:#FAF7F5;border:1px solid var(--line-2)">${p.youtube_schedule_mode === 'youtube_native' ? 'YouTube Native Premiere' : 'ClipFlow Queue'}</span>` : '<span style="color:var(--dim)">—</span>'}
        </td>
        <td>${calStatusBadge(p.status)}</td>
        <td style="text-align:right">
          <div style="display:inline-flex;gap:4px">
            <button class="btn small ghost" data-act="openpost" data-pid="${p.id}">Edit</button>
            ${p.status === 'scheduled' || p.status === 'draft' ? `<button class="btn small" data-act="postmodal-pubnow" data-pid="${p.id}">Publish Now</button>` : ''}
            ${p.status === 'scheduled' ? `<button class="btn small ghost" data-act="postmodal-cancel" data-pid="${p.id}" title="Cancel schedule">Cancel</button>` : ''}
            <button class="btn small ghost icon" data-act="postmodal-del" data-pid="${p.id}" title="Delete" aria-label="Delete">${ic("trash")}</button>
          </div>
        </td>
      </tr>
    `;
  }).join("");

  container.innerHTML = `
    <div style="background:#fff;border:1px solid var(--line);border-radius:8px;overflow:hidden">
      <table class="cal-list-table">
        <thead>
          <tr>
            <th>Clip</th>
            <th>Title &amp; Details</th>
            <th>Target Account</th>
            <th>Scheduled For</th>
            <th>Architecture</th>
            <th>Status</th>
            <th style="text-align:right">Actions</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

/* ------------------------------------------------------------ Drag and Drop */
function calDragStart(ev, pid) {
  ev.dataTransfer.setData("text/plain", pid);
  ev.dataTransfer.effectAllowed = "move";
}
function calDragOver(ev) {
  ev.preventDefault();
  ev.dataTransfer.dropEffect = "move";
  ev.currentTarget.classList.add("drag-over");
}
function calDragLeave(ev) {
  ev.currentTarget.classList.remove("drag-over");
}
async function calDrop(ev, targetDateStr, targetHour = null) {
  ev.preventDefault();
  ev.currentTarget.classList.remove("drag-over");
  const pid = ev.dataTransfer.getData("text/plain");
  if (!pid) return;

  const p = S.sched.posts.find(x => x.id === pid);
  if (!p) return;

  if (p.status === "posting") {
    return toast("Cannot reschedule: this post is currently being published.", "bad");
  }
  if (p.status === "posted") {
    return toast("Cannot reschedule: this post has already been published.", "bad");
  }
  if (p.status === "cancelled") {
    return toast("This post was cancelled. Open details to re-schedule or save as draft.", "bad");
  }
  if (p.platform === "youtube" && p.youtube_schedule_mode === "youtube_native" && p.status === "scheduled" && p.history?.some(h => h.event === "uploaded_to_youtube" || h.action === "uploaded_to_youtube")) {
    return toast("This post is already staged directly inside YouTube Studio. Reschedule directly within YouTube Studio.", "bad");
  }

  let curH = 12, curM = 0;
  const dt = parsePostDate(p.due_at);
  if (dt) { curH = dt.getHours(); curM = dt.getMinutes(); }
  if (targetHour !== null) { curH = targetHour; curM = 0; }

  const [yr, mo, da] = targetDateStr.split("-").map(Number);
  const newD = new Date(yr, mo - 1, da, curH, curM, 0);
  const newIso = newD.toISOString();

  try {
    await send(`/api/posts/${pid}`, { due_at: newIso, status: "scheduled" }, "PUT");
    toast(`Rescheduled to ${newD.toLocaleDateString([], {month:"short", day:"numeric"})} at ${toTimeStr(newD)}`, "ok");
    await loadSchedule();
  } catch (err) {
    toast(err.message, "bad");
  }
}

/* ------------------------------------------------------------ Post Detail / Edit Modal */
async function openPostModal(pid) {
  const dlg = $("#postdlg");
  if (!dlg) return;

  dlg.innerHTML = `<div class="sched-modal"><div style="padding:40px;text-align:center">Loading post details…</div></div>`;
  dlg.showModal();

  try {
    const post = await api(`/api/posts/${pid}`);
    const thumb = getPostThumb(post);
    const dt = parsePostDate(post.due_at);
    const dtLocal = dt ? toDatetimeLocal(dt) : "";
    const isEditable = post.status === "draft" || post.status === "scheduled";

    const histRows = (post.history || []).map(h => `
      <tr>
        <td class="sub">${when(h.timestamp || h.t || 0)}</td>
        <td><b>${esc(h.event || h.action || "update")}</b></td>
        <td class="sub">${esc(h.details || h.note || JSON.stringify(h.data || ""))}</td>
      </tr>
    `).join("");

    dlg.innerHTML = `
      <div class="sched-modal">
        <div class="sched-modal-head">
          <div style="display:flex;align-items:center;gap:8px">
            ${platIcon(post.platform, 20)}
            <h2 style="margin:0;font-size:16px">Post Details: ${esc(post.title || "Untitled")}</h2>
            ${calStatusBadge(post.status)}
          </div>
          <button class="btn icon ghost" data-act="closepostmodal" aria-label="Close">${ic("x")}</button>
        </div>

        <div class="sched-modal-body">
          <div style="display:flex;gap:14px;background:#FAF7F5;border:1px solid var(--line-2);padding:12px;border-radius:8px">
            ${thumb ? `<img src="${thumb}" style="width:90px;height:90px;object-fit:cover;border-radius:6px;flex-shrink:0" alt="">` : `<div style="width:90px;height:90px;background:#EAE4DF;border-radius:6px;display:flex;align-items:center;justify-content:center;flex-shrink:0">${ic("film")}</div>`}
            <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:4px">
              <div style="font-size:11px;color:var(--dim)">Target Account: <b>${esc(post.account_name || post.account || "None")}</b> (${esc(post.platform)})</div>
              <div style="font-size:12px">Post ID: <code>${esc(post.id)}</code></div>
              ${post.url ? `<div style="font-size:12px;margin-top:2px"><a href="${esc(post.url)}" target="_blank" rel="noopener" class="lnk">View Live on ${esc(post.platform)} ↗</a></div>` : ""}
              ${post.last_error ? `<div class="err" style="font-size:11px;padding:6px 8px;border-radius:4px;margin-top:4px">${esc(post.last_error)}</div>` : ""}
            </div>
          </div>

          <form id="postModalForm" onsubmit="return false;">
            <label class="f">Title
              <input type="text" id="pm_title" value="${esc(post.title || '')}" ${isEditable ? '' : 'disabled'}>
            </label>
            <label class="f">Description
              <textarea id="pm_desc" rows="3" ${isEditable ? '' : 'disabled'}>${esc(post.description || '')}</textarea>
            </label>
            <label class="f">Tags / Hashtags
              <input type="text" id="pm_tags" value="${esc((post.hashtags || post.tags || []).map(t => '#' + t).join(' '))}" ${isEditable ? '' : 'disabled'}>
            </label>

            <div class="two">
              <label class="f">Publication Date &amp; Time
                <input type="datetime-local" id="pm_due" value="${dtLocal}" ${isEditable ? '' : 'disabled'}>
              </label>
              <label class="f">Timezone
                <select id="pm_tz" ${isEditable ? '' : 'disabled'}>
                  <option value="${esc(post.timezone || 'UTC')}" selected>${esc(post.timezone || 'UTC')}</option>
                  <option value="America/New_York">America/New_York (EST/EDT)</option>
                  <option value="America/Chicago">America/Chicago (CST/CDT)</option>
                  <option value="America/Denver">America/Denver (MST/MDT)</option>
                  <option value="America/Los_Angeles">America/Los_Angeles (PST/PDT)</option>
                  <option value="Europe/London">Europe/London (GMT/BST)</option>
                  <option value="Europe/Paris">Europe/Paris (CET/CEST)</option>
                  <option value="Asia/Tokyo">Asia/Tokyo (JST)</option>
                  <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                </select>
              </label>
            </div>

            <div class="two">
              <label class="f">Visibility / Privacy
                <select id="pm_privacy" ${isEditable ? '' : 'disabled'}>
                  <option value="public" ${post.privacy === 'public' ? 'selected' : ''}>Public (Everyone)</option>
                  <option value="unlisted" ${post.privacy === 'unlisted' ? 'selected' : ''}>Unlisted (With link)</option>
                  <option value="private" ${post.privacy === 'private' ? 'selected' : ''}>Private (Only you)</option>
                </select>
              </label>
              <label class="f">Status
                <select id="pm_status" ${isEditable ? '' : 'disabled'}>
                  <option value="scheduled" ${post.status === 'scheduled' ? 'selected' : ''}>Scheduled</option>
                  <option value="draft" ${post.status === 'draft' ? 'selected' : ''}>Draft</option>
                </select>
              </label>
            </div>

            ${post.platform === 'youtube' ? `
              <div style="background:#FFFBF8;border:1px solid #FED7AA;border-radius:6px;padding:8px 10px;margin-top:6px">
                <div style="font-size:11px;font-weight:700;color:#C2410C;margin-bottom:6px">YouTube Architecture Mode:</div>
                <div class="two" style="gap:8px">
                  <label class="ck" style="font-size:12px"><input type="radio" name="pm_yt_mode" value="clipflow" ${post.youtube_schedule_mode !== 'youtube_native' ? 'checked' : ''} ${isEditable ? '' : 'disabled'}> ClipFlow Queue</label>
                  <label class="ck" style="font-size:12px"><input type="radio" name="pm_yt_mode" value="youtube_native" ${post.youtube_schedule_mode === 'youtube_native' ? 'checked' : ''} ${isEditable ? '' : 'disabled'}> YouTube Native Premiere</label>
                </div>
              </div>
            ` : ''}

            <h3 style="margin:14px 0 6px 0;font-size:13px">History &amp; Audit Log</h3>
            <div style="background:#fff;border:1px solid var(--line);border-radius:6px;max-height:140px;overflow-y:auto">
              <table class="history-log-table">
                <thead><tr><th>When</th><th>Event</th><th>Details</th></tr></thead>
                <tbody>${histRows || '<tr><td colspan="3" class="sub">No history recorded</td></tr>'}</tbody>
              </table>
            </div>
          </form>
        </div>

        <div class="sched-modal-foot">
          ${isEditable ? `
            <button class="btn primary" data-act="postmodal-save" data-pid="${post.id}">${ic("check")}Save Changes</button>
            <button class="btn" data-act="postmodal-pubnow" data-pid="${post.id}">${ic("send")}Publish Now</button>
            ${post.status === 'scheduled' ? `<button class="btn ghost" data-act="postmodal-cancel" data-pid="${post.id}">Cancel Schedule</button>` : ''}
          ` : ''}
          <button class="btn ghost" style="color:#DC2626" data-act="postmodal-del" data-pid="${post.id}">${ic("trash")}Delete</button>
          <button class="btn ghost" data-act="closepostmodal" style="margin-left:auto">Close</button>
        </div>
      </div>
    `;
  } catch (err) {
    dlg.innerHTML = `<div class="sched-modal"><div class="err" style="padding:20px">Failed to load post: ${esc(err.message)}</div><div class="sched-modal-foot"><button class="btn" data-act="closepostmodal">Close</button></div></div>`;
  }
}

async function postModalSave(pid) {
  const title = $("#pm_title")?.value;
  const desc = $("#pm_desc")?.value;
  const tags = ($("#pm_tags")?.value || "").split(/\s+/).map(t => t.replace(/^#/, "")).filter(Boolean);
  const due = $("#pm_due")?.value;
  const tz = $("#pm_tz")?.value;
  const privacy = $("#pm_privacy")?.value;
  const status = $("#pm_status")?.value || "scheduled";
  const ytMode = $('input[name="pm_yt_mode"]:checked')?.value || "clipflow";

  const body = {
    title: title,
    description: desc,
    tags: tags,
    hashtags: tags,
    privacy: privacy,
    timezone: tz,
    status: status,
    youtube_schedule_mode: ytMode
  };
  if (due) body.due_at = new Date(due).toISOString();

  try {
    await send(`/api/posts/${pid}`, body, "PUT");
    toast("Post updated successfully!", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function postModalPubNow(pid) {
  if (!await ask("Publish this clip now?", "The clip will be queued and published to the social network immediately.", "Publish now")) return;
  try {
    await send(`/api/posts/${pid}/publish-now`, {});
    toast("Publishing started!", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function postModalCancel(pid) {
  if (!await ask("Cancel scheduled publication?", "This will cancel automated posting. You can reschedule it later.", "Cancel post")) return;
  try {
    await send(`/api/posts/${pid}/cancel`, {});
    toast("Post cancelled.", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function postModalDelete(pid) {
  if (!await ask("Delete this scheduled post?", "This permanently removes this scheduled post from ClipFlow.", "Delete post", true)) return;
  try {
    const res = await api(`/api/posts/${pid}`, { method: "DELETE" });
    toast("Post deleted.", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

/* ------------------------------------------------------------ Bulk Scheduling Modal */
let BULK_STATE = { clips: [] };

function openBulkSchedModal() {
  const dlg = $("#bulkdlg");
  if (!dlg) return;

  const { jobsSel, clipsSel } = selParts();
  const clips = [];

  jobsSel.forEach(jid => {
    const j = jobOf(jid);
    if (j && j.clips) {
      j.clips.forEach(c => {
        if (c.status === "done") clips.push({ job: j.id, clip: c.id, title: c.title, cover: c.cover, file: c.file });
      });
    }
  });
  clipsSel.forEach(([jid, cid]) => {
    const j = jobOf(jid);
    const c = j?.clips?.find(x => x.id === cid);
    if (c && c.status === "done" && !clips.some(x => x.job === jid && x.clip === cid)) {
      clips.push({ job: j.id, clip: c.id, title: c.title, cover: c.cover, file: c.file });
    }
  });

  if (!clips.length) {
    return toast("Select at least one finished clip to schedule.", "bad");
  }

  BULK_STATE.clips = clips;
  const userTz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const defaultStartTime = new Date(Date.now() + 3600 * 1000);

  dlg.innerHTML = `
    <div class="bulk-modal">
      <div class="sched-modal-head">
        <div style="display:flex;align-items:center;gap:8px">
          ${ic("calendar")}
          <h2 style="margin:0;font-size:16px">Bulk Schedule (${clips.length} Clips Selected)</h2>
        </div>
        <button class="btn icon ghost" data-act="closebulkmodal" aria-label="Close">${ic("x")}</button>
      </div>

      <div class="sched-modal-body">
        <div style="font-size:12px;font-weight:600;margin-bottom:6px">Selected Clips (${clips.length}):</div>
        <div style="display:flex;gap:8px;overflow-x:auto;padding-bottom:8px;margin-bottom:12px">
          ${clips.map((c, idx) => `
            <div style="width:100px;flex-shrink:0;background:#fff;border:1px solid var(--line);border-radius:6px;overflow:hidden;font-size:11px">
              <div style="height:60px;background:#EAE4DF;position:relative">
                ${c.cover ? `<img src="/media/${c.job}/${c.cover}" style="width:100%;height:100%;object-fit:cover" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
                <span style="position:absolute;bottom:2px;left:2px;background:rgba(0,0,0,.7);color:#fff;padding:1px 4px;border-radius:3px;font-size:9px;font-weight:700">#${idx + 1}</span>
              </div>
              <div style="padding:4px 6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600">${esc(c.title || 'Clip ' + (idx + 1))}</div>
            </div>
          `).join("")}
        </div>

        <div style="font-size:12px;font-weight:600;margin-bottom:6px">Target Accounts:</div>
        <div class="row" style="flex-wrap:wrap;gap:8px;margin-bottom:12px">
          ${(S.accounts || []).map(a => `
            <label class="ck" style="font-size:12px;background:#fff;border:1px solid var(--line);padding:4px 8px;border-radius:6px;cursor:pointer">
              <input type="checkbox" data-bulk-acc value="${esc(a.id)}" data-plat="${esc(a.platform || a.label || '')}">
              ${platIcon(a.platform || a.label, 14)} <b>${esc(a.label)}</b> (${esc(a.name)})
            </label>
          `).join("") || '<span class="help">No connected accounts. Connect YouTube, TikTok or Instagram in Settings.</span>'}
        </div>

        <div class="two">
          <label class="f">First Publication Date &amp; Time
            <input type="datetime-local" id="bulk_start_time" value="${toDatetimeLocal(defaultStartTime)}" oninput="updateBulkPreview()">
          </label>
          <label class="f">Timezone
            <select id="bulk_tz" onchange="updateBulkPreview()">
              <option value="${esc(userTz)}" selected>${esc(userTz)} (Local)</option>
              <option value="America/New_York">America/New_York (EST/EDT)</option>
              <option value="America/Chicago">America/Chicago (CST/CDT)</option>
              <option value="America/Denver">America/Denver (MST/MDT)</option>
              <option value="America/Los_Angeles">America/Los_Angeles (PST/PDT)</option>
              <option value="Europe/London">Europe/London (GMT/BST)</option>
              <option value="Europe/Paris">Europe/Paris (CET/CEST)</option>
              <option value="Asia/Tokyo">Asia/Tokyo (JST)</option>
              <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
            </select>
          </label>
        </div>

        <div class="two">
          <label class="f">Stagger Interval Between Clips
            <select id="bulk_interval" onchange="updateBulkPreview()">
              <option value="30">Every 30 Minutes</option>
              <option value="60">Every 1 Hour</option>
              <option value="120" selected>Every 2 Hours (Recommended)</option>
              <option value="360">Every 6 Hours</option>
              <option value="720">Every 12 Hours</option>
              <option value="1440">Every 24 Hours (1 Post per Day)</option>
            </select>
          </label>
          <label class="f">YouTube Architecture Mode
            <select id="bulk_yt_mode">
              <option value="clipflow" selected>ClipFlow Queue (Editable until post)</option>
              <option value="youtube_native">YouTube Native Premiere (Immediate upload)</option>
            </select>
          </label>
        </div>

        <div style="font-size:12px;font-weight:600;margin:12px 0 6px 0">Sequential Schedule Preview:</div>
        <div style="background:#fff;border:1px solid var(--line);border-radius:6px;max-height:160px;overflow-y:auto">
          <table class="bulk-preview-table">
            <thead><tr><th>#</th><th>Clip</th><th>Calculated Publication Time</th><th>Interval Gap</th></tr></thead>
            <tbody id="bulkPreviewBody"></tbody>
          </table>
        </div>
      </div>

      <div class="sched-modal-foot">
        <button class="btn primary" data-act="bulksched-submit" style="background:#C2410C;border-color:#C2410C;color:#fff">${ic("calendar")}Schedule ${clips.length} Clips</button>
        <button class="btn ghost" data-act="closebulkmodal" style="margin-left:auto">Cancel</button>
      </div>
    </div>
  `;

  dlg.showModal();
  updateBulkPreview();
}

function updateBulkPreview() {
  const tbody = $("#bulkPreviewBody");
  if (!tbody) return;

  const startVal = $("#bulk_start_time")?.value;
  const intervalMin = Number($("#bulk_interval")?.value || 120);
  const startTs = startVal ? new Date(startVal).getTime() : Date.now();

  const rows = BULK_STATE.clips.map((c, idx) => {
    const postTs = startTs + idx * (intervalMin * 60 * 1000);
    const postD = new Date(postTs);
    const dateFormatted = postD.toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" });
    const timeFormatted = toTimeStr(postD);

    return `
      <tr>
        <td><b>#${idx + 1}</b></td>
        <td style="font-weight:600">${esc(c.title || 'Clip ' + (idx + 1))}</td>
        <td style="color:#C2410C;font-weight:600">${dateFormatted} at ${timeFormatted}</td>
        <td class="sub">${idx === 0 ? 'Starting point' : '+' + (idx * intervalMin) + 'm (+' + ((idx * intervalMin)/60).toFixed(1) + 'h)'}</td>
      </tr>
    `;
  }).join("");

  tbody.innerHTML = rows;
}

async function submitBulkSchedule() {
  const accs = $$("#bulkdlg [data-bulk-acc]:checked").map(i => i.value);
  if (!accs.length) return toast("Please select at least one target account.", "bad");

  const startVal = $("#bulk_start_time")?.value;
  if (!startVal) return toast("Please choose a starting date and time.", "bad");

  const startDueAt = new Date(startVal).toISOString();
  const intervalMin = Number($("#bulk_interval")?.value || 120);
  const tz = $("#bulk_tz")?.value || Intl.DateTimeFormat().resolvedOptions().timeZone;
  const ytMode = $("#bulk_yt_mode")?.value || "clipflow";

  const payload = {
    start_due_at: startDueAt,
    interval_minutes: intervalMin,
    accounts: accs,
    timezone: tz,
    youtube_schedule_mode: ytMode,
    items: BULK_STATE.clips.map(c => ({ job: c.job, clip: c.clip, title: c.title }))
  };

  try {
    const res = await send("/api/posts/bulk", payload);
    $("#bulkdlg")?.close();
    sel().clear();
    toast(`Scheduled ${res.queued || res.successful_clips || BULK_STATE.clips.length} posts successfully!`, "ok");
    go("schedule");
    await loadSchedule();
  } catch (err) {
    toast(err.message, "bad");
  }
}
'''

# Also add the click dispatcher cases
click_handlers_js = r'''
    if (a === "cal-prev") {
      if (S.sched.viewMode === "month") S.sched.curDate.setMonth(S.sched.curDate.getMonth() - 1);
      else if (S.sched.viewMode === "week") S.sched.curDate.setDate(S.sched.curDate.getDate() - 7);
      else if (S.sched.viewMode === "day") S.sched.curDate.setDate(S.sched.curDate.getDate() - 1);
      return drawSchedule();
    }
    if (a === "cal-next") {
      if (S.sched.viewMode === "month") S.sched.curDate.setMonth(S.sched.curDate.getMonth() + 1);
      else if (S.sched.viewMode === "week") S.sched.curDate.setDate(S.sched.curDate.getDate() + 7);
      else if (S.sched.viewMode === "day") S.sched.curDate.setDate(S.sched.curDate.getDate() + 1);
      return drawSchedule();
    }
    if (a === "cal-today") {
      S.sched.curDate = new Date();
      return drawSchedule();
    }
    if (a === "cal-view") {
      S.sched.viewMode = d.mode;
      return drawSchedule();
    }
    if (a === "cal-refresh") {
      return loadSchedule();
    }
    if (a === "openpost") {
      return openPostModal(d.pid);
    }
    if (a === "postmodal-save") {
      return postModalSave(d.pid);
    }
    if (a === "postmodal-pubnow") {
      return postModalPubNow(d.pid);
    }
    if (a === "postmodal-cancel") {
      return postModalCancel(d.pid);
    }
    if (a === "postmodal-del") {
      return postModalDelete(d.pid);
    }
    if (a === "closepostmodal") {
      return $("#postdlg")?.close();
    }
    if (a === "selsched") {
      return openBulkSchedModal();
    }
    if (a === "closebulkmodal") {
      return $("#bulkdlg")?.close();
    }
    if (a === "bulksched-submit") {
      return submitBulkSchedule();
    }
    if (a === "postsched") {
      const accs = $$("#clipdlg [data-pacc]:checked").map(i => i.value);
      if (!accs.length) return toast("Select at least one account first.", "bad");
      const schedTime = $("#clipSchedTime")?.value;
      if (!schedTime) return toast("Please select a publication date and time.", "bad");
      const isoTime = new Date(schedTime).toISOString();
      const tz = $("#clipSchedTz")?.value || Intl.DateTimeFormat().resolvedOptions().timeZone;
      const privacy = $("#clipSchedPrivacy")?.value || "public";
      const tags = ($("#clipSchedTags")?.value || "").split(/\s+/).map(t => t.replace(/^#/, "")).filter(Boolean);
      const ytMode = $('input[name="clip_yt_mode"]:checked')?.value || "clipflow";
      const title = $('[data-f="title"]')?.value || "";
      const desc = $('[data-f="description"]')?.value || "";

      b.disabled = true;
      try {
        await send("/api/posts", {
          job: D.jid,
          clip: D.cid,
          accounts: accs,
          due_at: isoTime,
          timezone: tz,
          title: title,
          description: desc,
          tags: tags,
          hashtags: tags,
          privacy: privacy,
          youtube_schedule_mode: ytMode,
          status: "scheduled"
        });
        toast("Clip scheduled successfully!", "ok");
        $("#clipdlg").close();
        if (S.view === "schedule") await loadSchedule();
        else tick();
      } finally {
        b.disabled = false;
      }
      return;
    }
    if (a === "postdraft") {
      const accs = $$("#clipdlg [data-pacc]:checked").map(i => i.value);
      const tz = $("#clipSchedTz")?.value || Intl.DateTimeFormat().resolvedOptions().timeZone;
      const privacy = $("#clipSchedPrivacy")?.value || "public";
      const tags = ($("#clipSchedTags")?.value || "").split(/\s+/).map(t => t.replace(/^#/, "")).filter(Boolean);
      const ytMode = $('input[name="clip_yt_mode"]:checked')?.value || "clipflow";
      const title = $('[data-f="title"]')?.value || "";
      const desc = $('[data-f="description"]')?.value || "";

      b.disabled = true;
      try {
        await send("/api/posts", {
          job: D.jid,
          clip: D.cid,
          accounts: accs.length ? accs : undefined,
          account: accs.length ? accs[0] : undefined,
          draft: true,
          timezone: tz,
          title: title,
          description: desc,
          tags: tags,
          hashtags: tags,
          privacy: privacy,
          youtube_schedule_mode: ytMode,
          status: "draft"
        });
        toast("Saved as draft", "ok");
        $("#clipdlg").close();
        if (S.view === "schedule") await loadSchedule();
        else tick();
      } finally {
        b.disabled = false;
      }
      return;
    }
'''

# 1. Insert calendar_module_js right before marker_settings
text = text.replace(marker_settings, calendar_module_js + '\n' + marker_settings)

# 2. Insert click handlers right before 'if (a === "postnow" || a === "postqueue") {'
postnow_marker = 'if (a === "postnow" || a === "postqueue") {'
if postnow_marker not in text:
    raise ValueError('postnow_marker not found')
text = text.replace(postnow_marker, click_handlers_js + '\n    ' + postnow_marker)

# 3. In openClip / drawClipDlg, ensure default values for scheduling inputs when modal opens
# When openClip is called, after $("#clipdlg").showModal(), populate default date/time & local tz if empty:
openclip_showmodal = '$("#clipdlg").showModal();'
openclip_init_sched = '''$("#clipdlg").showModal();
  try {
    const timeInp = $("#clipSchedTime");
    if (timeInp && !timeInp.value) {
      timeInp.value = toDatetimeLocal(new Date(Date.now() + 3600 * 1000));
    }
    const tzSel = $("#clipSchedTz");
    if (tzSel) {
      const myTz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      let found = false;
      for (const opt of tzSel.options) {
        if (opt.value === myTz) { opt.selected = true; found = true; break; }
      }
      if (!found && myTz) {
        const o = document.createElement("option");
        o.value = myTz; o.textContent = myTz + " (Local)"; o.selected = true;
        tzSel.prepend(o);
      }
    }
  } catch {}'''

if openclip_showmodal in text:
    text = text.replace(openclip_showmodal, openclip_init_sched)

with open(target_path, 'w', encoding='utf-8') as f:
    f.write(text)

print('Successfully patched web/index.html. New file size:', len(text))
