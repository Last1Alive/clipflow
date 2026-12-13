import re

INDEX_FILE = "web/index.html"

with open(INDEX_FILE, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Inline head script for immediate dark mode activation (prevent FOUC)
HEAD_SCRIPT = """<script>
(function() {
  try {
    var theme = localStorage.getItem("clipflow_theme");
    if (!theme) {
      theme = "dark"; // Default to best optimized dark mode
      localStorage.setItem("clipflow_theme", "dark");
    }
    document.documentElement.setAttribute("data-theme", theme);
    if (theme === "dark") document.documentElement.classList.add("dark");
  } catch(e) {}
})();
</script>"""

if 'id="themeInitScript"' not in content and 'localStorage.getItem("clipflow_theme")' not in content:
    content = content.replace("<head>", "<head>\n" + HEAD_SCRIPT)

# 2. Dark mode CSS styles
DARK_CSS = """
/* ==========================================================================
   CLIPFLOW ULTRA-OPTIMIZED MODERN DARK MODE THEME ENGINE
   ========================================================================== */
:root[data-theme="dark"], html.dark {
  --brand: #FF8B33;
  --brand-press: #F27A1F;
  --brand-ink: #FFFFFF;
  --brand-soft: rgba(255, 139, 51, 0.16);
  --brand-line: rgba(255, 139, 51, 0.35);
  --brand-deep: #FFA25B;
  
  --frame: #110D0B;
  --frame-2: #1A1411;
  --frame-line: rgba(255, 255, 255, 0.08);
  --frame-text: #F5EFEB;
  --frame-dim: #9C8E86;
  
  --bg: #14100E;
  --muted: #1B1613;
  --line: #29211C;
  --line-2: #362B24;
  
  --text: #F3ECE7;
  --dim: #A3958C;
  --faint: #6B5F57;
  
  --good: #22C55E;
  --good-soft: rgba(34, 197, 94, 0.16);
  --bad: #EF4444;
  --bad-soft: rgba(239, 68, 68, 0.16);
  --live: #F87171;
  
  color-scheme: dark;
}

html.theme-transitioning,
html.theme-transitioning *,
html.theme-transitioning *:before,
html.theme-transitioning *:after {
  transition: background-color 0.22s ease, border-color 0.22s ease, color 0.22s ease, box-shadow 0.22s ease !important;
  transition-delay: 0s !important;
}

/* Scrollbars */
[data-theme="dark"] ::-webkit-scrollbar-thumb,
html.dark ::-webkit-scrollbar-thumb {
  background: #362B25;
  border-radius: 999px;
  border: 3px solid #14100E;
}
[data-theme="dark"] ::-webkit-scrollbar-thumb:hover,
html.dark ::-webkit-scrollbar-thumb:hover {
  background: #4A3C34;
}

/* App Surfaces & Topbar */
[data-theme="dark"] main, html.dark main {
  background: var(--bg);
}
[data-theme="dark"] .topbar, html.dark .topbar {
  background: var(--bg);
}
[data-theme="dark"] .topbar.stuck, html.dark .topbar.stuck {
  border-color: var(--line);
}
[data-theme="dark"] .topbar.tabbed, html.dark .topbar.tabbed {
  border-color: var(--line);
}
[data-theme="dark"] .topbar h1, html.dark .topbar h1 {
  color: var(--text);
}
[data-theme="dark"] .topbar p, html.dark .topbar p {
  color: var(--dim);
}
[data-theme="dark"] .utabs, html.dark .utabs {
  background: var(--muted);
}
[data-theme="dark"] .utabs .tabbtn, html.dark .utabs .tabbtn {
  color: var(--dim);
}
[data-theme="dark"] .utabs .tabbtn:hover, html.dark .utabs .tabbtn:hover {
  background: var(--line);
  color: var(--text);
}
[data-theme="dark"] .utabs .tabbtn.on, html.dark .utabs .tabbtn.on {
  color: #fff;
}
[data-theme="dark"] .utabs .tabbtn .n, html.dark .utabs .tabbtn .n {
  background: rgba(255, 255, 255, 0.08);
  color: var(--dim);
}
[data-theme="dark"] .utabs .tabbtn.on .n, html.dark .utabs .tabbtn.on .n {
  background: rgba(0, 0, 0, 0.25);
  color: #fff;
}
[data-theme="dark"] .ttabs, html.dark .ttabs {
  background: var(--muted);
}
[data-theme="dark"] .ttabs .tabbtn, html.dark .ttabs .tabbtn {
  color: var(--dim);
}
[data-theme="dark"] .ttabs .tabbtn:hover, html.dark .ttabs .tabbtn:hover {
  background: var(--line);
  color: var(--text);
}
[data-theme="dark"] .ttabs .tabbtn.on, html.dark .ttabs .tabbtn.on {
  background: var(--brand-soft);
  color: var(--brand);
}
[data-theme="dark"] .ttabs .tabbtn.on .n, html.dark .ttabs .tabbtn.on .n {
  background: rgba(255, 255, 255, 0.12);
  color: var(--text);
}

/* Buttons */
[data-theme="dark"] .btn, html.dark .btn {
  background: #201915;
  border: 1px solid var(--line-2);
  color: var(--text);
}
[data-theme="dark"] .btn:hover, html.dark .btn:hover {
  background: #2B211C;
  border-color: #4A3C34;
  color: #fff;
}
[data-theme="dark"] .btn.primary, html.dark .btn.primary {
  background: var(--brand);
  border-color: var(--brand);
  color: #fff;
}
[data-theme="dark"] .btn.primary:hover, html.dark .btn.primary:hover {
  background: var(--brand-press);
  border-color: var(--brand-press);
}
[data-theme="dark"] .btn.ghost, html.dark .btn.ghost {
  background: transparent;
  border-color: transparent;
  color: var(--dim);
}
[data-theme="dark"] .btn.ghost:hover, html.dark .btn.ghost:hover {
  background: var(--muted);
  color: var(--text);
}
[data-theme="dark"] .btn.dark, html.dark .btn.dark {
  background: #2D231E;
  border-color: var(--line-2);
  color: #fff;
}
[data-theme="dark"] .btn.dark:hover, html.dark .btn.dark:hover {
  background: #3B2E28;
}
[data-theme="dark"] .icon-btn, html.dark .icon-btn {
  color: var(--dim);
}
[data-theme="dark"] .icon-btn:hover, html.dark .icon-btn:hover {
  color: var(--text);
  background: var(--muted);
}

/* Inputs, Selects & Forms */
[data-theme="dark"] :where(input:not([type=checkbox],[type=radio],[type=file],[type=range]),select,textarea),
html.dark :where(input:not([type=checkbox],[type=radio],[type=file],[type=range]),select,textarea) {
  background: #16110E;
  border: 1px solid var(--line-2);
  color: var(--text);
}
[data-theme="dark"] :where(input:not([type=checkbox],[type=radio],[type=file],[type=range]),select,textarea):focus,
html.dark :where(input:not([type=checkbox],[type=radio],[type=file],[type=range]),select,textarea):focus {
  background: #1B1512;
  border-color: var(--brand);
  box-shadow: 0 0 0 3px rgba(255, 139, 51, 0.2);
}
[data-theme="dark"] label.ck, html.dark label.ck {
  background: #1B1613;
  border: 1px solid var(--line);
  color: var(--text);
}
[data-theme="dark"] label.ck:hover, html.dark label.ck:hover {
  background: #231C18;
  border-color: var(--line-2);
}
[data-theme="dark"] label.sw, html.dark label.sw {
  background: var(--line-2);
}

/* Cards & Surfaces */
[data-theme="dark"] .card,
[data-theme="dark"] .tile,
[data-theme="dark"] .clip,
[data-theme="dark"] .livecard,
[data-theme="dark"] .plan,
[data-theme="dark"] .composer,
html.dark .card,
html.dark .tile,
html.dark .clip,
html.dark .livecard,
html.dark .plan,
html.dark .composer {
  background: #181310;
  border: 1px solid var(--line);
  color: var(--text);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}
[data-theme="dark"] .composer.compact .chip,
[data-theme="dark"] .composer.compact .lp,
[data-theme="dark"] .composer.compact .ob,
[data-theme="dark"] .nstep,
[data-theme="dark"] .seg,
[data-theme="dark"] .range label,
html.dark .composer.compact .chip,
html.dark .composer.compact .lp,
html.dark .composer.compact .ob,
html.dark .nstep,
html.dark .seg,
html.dark .range label {
  background: #1D1713;
  border: 1px solid var(--line);
  color: var(--text);
}
[data-theme="dark"] .tile-o, html.dark .tile-o {
  background: #1D1713;
  color: var(--text);
}
[data-theme="dark"] .step .n, html.dark .step .n {
  background: #231C18;
  border-color: var(--line-2);
  color: var(--text);
}
[data-theme="dark"] dialog, html.dark dialog {
  background: #181310;
  border: 1px solid var(--line-2);
  color: var(--text);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.85);
}
[data-theme="dark"] dialog::backdrop, html.dark dialog::backdrop {
  background: rgba(0, 0, 0, 0.75);
  backdrop-filter: blur(6px);
}
[data-theme="dark"] .tr-card,
[data-theme="dark"] .pop,
html.dark .tr-card,
html.dark .pop {
  background: #1A1411;
  border: 1px solid var(--line-2);
  color: var(--text);
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.7);
}
[data-theme="dark"] .chan, html.dark .chan {
  background: #1A1411;
  border: 1px solid var(--line);
}
[data-theme="dark"] .chan .pic, html.dark .chan .pic {
  background: #241D18;
}
[data-theme="dark"] .chan .who b, html.dark .chan .who b {
  color: var(--text);
}
[data-theme="dark"] .chprev, html.dark .chprev {
  background: #1A1411;
  border: 1px solid var(--line);
}
[data-theme="dark"] .chprev b, html.dark .chprev b {
  color: var(--text);
}
[data-theme="dark"] .ntoast, html.dark .ntoast {
  background: #1E1815;
  border-color: var(--line-2);
  color: var(--text);
}
[data-theme="dark"] .ntoast:hover, html.dark .ntoast:hover {
  background: #261F1A;
}
[data-theme="dark"] .appsetup .copyrow code,
[data-theme="dark"] .upd .cmd code,
html.dark .appsetup .copyrow code,
html.dark .upd .cmd code {
  background: #14100E;
  border: 1px solid var(--line);
  color: #FFA25B;
}
[data-theme="dark"] .vb, html.dark .vb {
  background: rgba(255, 139, 51, 0.12);
  border: 1px solid rgba(255, 139, 51, 0.3);
  color: #FFD2B3;
}
[data-theme="dark"] .vb b, html.dark .vb b {
  color: #FFE4D1;
}

/* Schedule Dashboard Ultra Dark Theme */
[data-theme="dark"] .sched-page-wrap, html.dark .sched-page-wrap {
  color: var(--text);
}
[data-theme="dark"] .sched-title, html.dark .sched-title {
  color: var(--text);
}
[data-theme="dark"] .sched-subtitle, html.dark .sched-subtitle {
  color: var(--dim);
}
[data-theme="dark"] .sched-icon-box, html.dark .sched-icon-box {
  background: rgba(255, 139, 51, 0.12);
  border: 1.5px solid rgba(255, 139, 51, 0.35);
  color: var(--brand);
}
[data-theme="dark"] .sched-btn-secondary, html.dark .sched-btn-secondary {
  background: #1E1815;
  border-color: var(--line-2);
  color: var(--text);
}
[data-theme="dark"] .sched-btn-secondary:hover, html.dark .sched-btn-secondary:hover {
  background: #28201B;
  border-color: #4A3C34;
  color: #fff;
}
[data-theme="dark"] .sched-update-banner, html.dark .sched-update-banner {
  background: rgba(255, 139, 51, 0.08);
  border: 1px solid rgba(255, 139, 51, 0.25);
  color: #FFD2B3;
}
[data-theme="dark"] .sched-metric-card, html.dark .sched-metric-card {
  background: #181310;
  border: 1px solid var(--line);
  color: var(--text);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
}
[data-theme="dark"] .sched-metric-card:hover, html.dark .sched-metric-card:hover {
  border-color: var(--line-2);
  background: #1C1613;
}
[data-theme="dark"] .sched-metric-card.active-card, html.dark .sched-metric-card.active-card {
  border: 1.5px solid var(--brand);
  background: #1F1712;
  box-shadow: 0 0 20px rgba(255, 122, 26, 0.18);
}
[data-theme="dark"] .sched-metric-lbl, html.dark .sched-metric-lbl {
  color: var(--dim);
}
[data-theme="dark"] .sched-metric-val, html.dark .sched-metric-val {
  color: var(--text);
}
[data-theme="dark"] .sched-metric-trend.trend-neutral, html.dark .sched-metric-trend.trend-neutral {
  color: var(--faint);
}
[data-theme="dark"] .sched-calendar-card, html.dark .sched-calendar-card {
  background: #181310;
  border: 1px solid var(--line);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}
[data-theme="dark"] .sched-nav-btn,
[data-theme="dark"] .sched-nav-today,
html.dark .sched-nav-btn,
html.dark .sched-nav-today {
  background: #211A16;
  border: 1px solid var(--line-2);
  color: var(--text);
}
[data-theme="dark"] .sched-nav-btn:hover,
[data-theme="dark"] .sched-nav-today:hover,
html.dark .sched-nav-btn:hover,
html.dark .sched-nav-today:hover {
  background: #2C221D;
  border-color: #4A3C34;
  color: #fff;
}
[data-theme="dark"] .sched-month-text, html.dark .sched-month-text {
  color: var(--text);
}
[data-theme="dark"] .sched-view-pill, html.dark .sched-view-pill {
  background: #1C1613;
  border: 1px solid var(--line);
}
[data-theme="dark"] .sched-view-btn, html.dark .sched-view-btn {
  color: var(--dim);
}
[data-theme="dark"] .sched-view-btn:hover, html.dark .sched-view-btn:hover {
  color: var(--text);
}
[data-theme="dark"] .sched-view-btn.active, html.dark .sched-view-btn.active {
  background: var(--brand);
  color: #fff;
}
[data-theme="dark"] .sched-filter-select,
[data-theme="dark"] .sched-search-input,
html.dark .sched-filter-select,
html.dark .sched-search-input {
  background: #1B1512;
  border: 1px solid var(--line-2);
  color: var(--text);
}
[data-theme="dark"] .sched-filter-select:focus,
[data-theme="dark"] .sched-search-input:focus,
html.dark .sched-filter-select:focus,
html.dark .sched-search-input:focus {
  background: #211A16;
  border-color: var(--brand);
}
[data-theme="dark"] .sched-cal-table, html.dark .sched-cal-table {
  border-color: var(--line);
}
[data-theme="dark"] .sched-cal-head th, html.dark .sched-cal-head th {
  background: #1C1613;
  color: var(--dim);
  border-bottom-color: var(--line);
  border-right-color: var(--line);
}
[data-theme="dark"] .sched-day-cell, html.dark .sched-day-cell {
  background: #181310;
  border-right-color: var(--line);
  border-bottom-color: var(--line);
  color: var(--dim);
}
[data-theme="dark"] .sched-day-cell:hover, html.dark .sched-day-cell:hover {
  background: #1E1814;
}
[data-theme="dark"] .sched-day-cell.other-month, html.dark .sched-day-cell.other-month {
  background: #130E0C;
  color: #554A43;
}
[data-theme="dark"] .sched-day-cell.today, html.dark .sched-day-cell.today {
  background: #231B15;
  outline-color: var(--brand);
}
[data-theme="dark"] .sched-day-num, html.dark .sched-day-num {
  color: var(--dim);
}
[data-theme="dark"] .sched-day-cell.today .sched-day-num, html.dark .sched-day-cell.today .sched-day-num {
  background: var(--brand);
  color: #fff;
}
[data-theme="dark"] .sched-clip-card, html.dark .sched-clip-card {
  background: #241D18;
  border-color: #3D2F27;
  color: var(--text);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.4);
}
[data-theme="dark"] .sched-clip-card:hover, html.dark .sched-clip-card:hover {
  background: #2E251F;
  border-color: var(--brand);
  transform: translateY(-1px);
}
[data-theme="dark"] .sched-clip-title, html.dark .sched-clip-title {
  color: var(--text);
}
[data-theme="dark"] .sched-clip-time, html.dark .sched-clip-time {
  color: var(--dim);
}
[data-theme="dark"] .sched-week-header, html.dark .sched-week-header {
  background: #1C1613;
  border-color: var(--line);
  color: var(--dim);
}
[data-theme="dark"] .sched-week-col, html.dark .sched-week-col {
  background: #181310;
  border-right-color: var(--line);
}
[data-theme="dark"] .sched-week-col.today, html.dark .sched-week-col.today {
  background: #231B15;
}
[data-theme="dark"] .sched-day-timeline, html.dark .sched-day-timeline {
  background: #181310;
  border-color: var(--line);
}
[data-theme="dark"] .sched-hour-slot, html.dark .sched-hour-slot {
  border-bottom-color: var(--line);
}
[data-theme="dark"] .sched-hour-label, html.dark .sched-hour-label {
  color: var(--dim);
}
[data-theme="dark"] .sched-list-table, html.dark .sched-list-table {
  background: #181310;
  border-color: var(--line);
}
[data-theme="dark"] .sched-list-table th, html.dark .sched-list-table th {
  background: #1C1613;
  color: var(--dim);
  border-bottom-color: var(--line);
}
[data-theme="dark"] .sched-list-table td, html.dark .sched-list-table td {
  border-bottom-color: var(--line);
  color: var(--text);
}
[data-theme="dark"] .sched-list-table tr:hover td, html.dark .sched-list-table tr:hover td {
  background: #211A15;
}
[data-theme="dark"] .sched-widget-card, html.dark .sched-widget-card {
  background: #181310;
  border: 1px solid var(--line);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}
[data-theme="dark"] .sched-widget-title, html.dark .sched-widget-title {
  color: var(--text);
}
[data-theme="dark"] .sched-upcoming-item, html.dark .sched-upcoming-item {
  border-bottom-color: var(--line);
}
[data-theme="dark"] .sched-upcoming-item:hover, html.dark .sched-upcoming-item:hover {
  background: #211A15;
}
[data-theme="dark"] .sched-upcoming-title, html.dark .sched-upcoming-title {
  color: var(--text);
}
[data-theme="dark"] .sched-upcoming-time, html.dark .sched-upcoming-time {
  color: var(--dim);
}
[data-theme="dark"] .sched-progress-bg, html.dark .sched-progress-bg {
  background: #261F1B;
}
[data-theme="dark"] .sched-modal,
[data-theme="dark"] .bulk-modal,
html.dark .sched-modal,
html.dark .bulk-modal {
  background: #181310;
  border: 1px solid var(--line-2);
  color: var(--text);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.9);
}
[data-theme="dark"] .bulk-clip-strip, html.dark .bulk-clip-strip {
  background: #1F1915;
  border-color: var(--line);
}
[data-theme="dark"] .bulk-table th, html.dark .bulk-table th {
  background: #1F1915;
  color: var(--dim);
  border-bottom-color: var(--line);
}
[data-theme="dark"] .bulk-table td, html.dark .bulk-table td {
  border-bottom-color: var(--line);
  color: var(--text);
}
[data-theme="dark"] .bulk-table tr:hover td, html.dark .bulk-table tr:hover td {
  background: #261F1B;
}
[data-theme="dark"] .sched-btn-ghost, html.dark .sched-btn-ghost {
  background: #211A16;
  border-color: var(--line-2);
  color: var(--text);
}
[data-theme="dark"] .sched-btn-ghost:hover, html.dark .sched-btn-ghost:hover {
  background: #2B221D;
  color: #fff;
}
[data-theme="dark"] .sched-status-badge.status-scheduled, html.dark .sched-status-badge.status-scheduled {
  background: rgba(34, 197, 94, 0.16);
  color: #4ADE80;
  border: 1px solid rgba(34, 197, 94, 0.3);
}
[data-theme="dark"] .sched-status-badge.status-draft, html.dark .sched-status-badge.status-draft {
  background: rgba(168, 155, 146, 0.16);
  color: #D1C7C0;
  border: 1px solid rgba(168, 155, 146, 0.3);
}
[data-theme="dark"] .sched-status-badge.status-posted, html.dark .sched-status-badge.status-posted {
  background: rgba(59, 130, 246, 0.16);
  color: #60A5FA;
  border: 1px solid rgba(59, 130, 246, 0.3);
}
[data-theme="dark"] .sched-status-badge.status-failed, html.dark .sched-status-badge.status-failed {
  background: rgba(239, 68, 68, 0.16);
  color: #F87171;
  border: 1px solid rgba(239, 68, 68, 0.3);
}

/* Theme Toggle Button */
.theme-toggle-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid var(--frame-line);
  background: var(--frame-2);
  color: var(--frame-dim);
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  overflow: hidden;
  flex: none;
}
.theme-toggle-btn:hover {
  background: rgba(255, 255, 255, 0.12);
  color: var(--brand);
  border-color: rgba(255, 139, 51, 0.4);
  transform: translateY(-1px);
}
.theme-toggle-btn svg {
  width: 16px;
  height: 16px;
  transition: transform 0.35s cubic-bezier(0.34, 1.56, 0.64, 1);
}
[data-theme="dark"] .theme-toggle-btn {
  color: #FFB27A;
  border-color: rgba(255, 139, 51, 0.35);
  background: rgba(255, 139, 51, 0.12);
}
[data-theme="dark"] .theme-toggle-btn:hover {
  background: rgba(255, 139, 51, 0.22);
  color: #FFD2B3;
  box-shadow: 0 0 12px rgba(255, 139, 51, 0.25);
}
"""

# Append DARK_CSS right before </style>
if "/* CLIPFLOW ULTRA-OPTIMIZED MODERN DARK MODE THEME ENGINE */" in content:
    # Replace existing
    content = re.sub(
        r'/\* ==========================================================================\s+CLIPFLOW ULTRA-OPTIMIZED MODERN DARK MODE THEME ENGINE[\s\S]*?/\* ========================================================================== \*/',
        DARK_CSS.strip() + "\n/* ========================================================================== */",
        content
    )
else:
    content = content.replace("</style>", DARK_CSS.strip() + "\n/* ========================================================================== */\n</style>")

# 3. Add Theme Toggle button into the side-head next to collapse button
OLD_SIDE_HEAD = '<button class="icon-btn collapse" data-act="collapse" id="collapseBtn" aria-label="Collapse sidebar"></button>'
NEW_SIDE_HEAD = '<button class="theme-toggle-btn" data-act="toggletheme" id="themeBtn" aria-label="Toggle theme" title="Toggle Dark / Light Mode"></button>\n      <button class="icon-btn collapse" data-act="collapse" id="collapseBtn" aria-label="Collapse sidebar"></button>'

if 'id="themeBtn"' not in content:
    content = content.replace(OLD_SIDE_HEAD, NEW_SIDE_HEAD)

# 4. Add JavaScript functions for theme toggling and updateThemeIcon()
JS_THEME_CODE = """
function getCurrentTheme() {
  return document.documentElement.getAttribute("data-theme") || localStorage.getItem("clipflow_theme") || "dark";
}

function updateThemeIcon() {
  const isDark = getCurrentTheme() === "dark";
  const btns = document.querySelectorAll("#themeBtn, [data-act='toggletheme']");
  const sunSvg = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>`;
  const moonSvg = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
  
  btns.forEach(b => {
    b.innerHTML = isDark ? sunSvg : moonSvg;
    b.setAttribute("title", isDark ? "Switch to light mode (currently Dark)" : "Switch to dark mode (currently Light)");
    b.setAttribute("aria-label", isDark ? "Switch to light mode" : "Switch to dark mode");
  });
}

function toggleTheme() {
  const current = getCurrentTheme();
  const next = current === "dark" ? "light" : "dark";
  
  document.documentElement.classList.add("theme-transitioning");
  document.documentElement.setAttribute("data-theme", next);
  if (next === "dark") {
    document.documentElement.classList.add("dark");
  } else {
    document.documentElement.classList.remove("dark");
  }
  
  try {
    localStorage.setItem("clipflow_theme", next);
  } catch(e) {}
  
  updateThemeIcon();
  if (typeof drawTimelineCanvas === "function") {
    try { drawTimelineCanvas(); } catch(e) {}
  }
  
  setTimeout(() => {
    document.documentElement.classList.remove("theme-transitioning");
  }, 260);
  
  if (typeof toast === "function") {
    toast(next === "dark" ? "Dark mode activated" : "Light mode activated", "ok");
  }
}
"""

if "function toggleTheme()" not in content:
    # Insert right before DOMContentLoaded or after general helpers
    content = content.replace("addEventListener('DOMContentLoaded', () => {", JS_THEME_CODE + "\naddEventListener('DOMContentLoaded', () => {\n  updateThemeIcon();")
    # Also in click handlers
    if 'if (a === "toggletheme")' not in content:
        content = content.replace('if (a === "collapse")', 'if (a === "toggletheme") return toggleTheme();\n    if (a === "collapse")')

with open(INDEX_FILE, "w", encoding="utf-8") as f:
    f.write(content)

print("Successfully applied Best Optimized Dark Mode to web/index.html!")
