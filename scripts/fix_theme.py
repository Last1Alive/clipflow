import re

INDEX_FILE = "web/index.html"

with open(INDEX_FILE, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Update the HTML for #themeBtn so it contains the Sun icon directly in HTML
SUN_SVG = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>'
MOON_SVG = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'

# Replace empty button with populated button
content = re.sub(
    r'<button class="theme-toggle-btn" data-act="toggletheme" id="themeBtn"[^>]*>.*?</button>',
    f'<button class="theme-toggle-btn" data-act="toggletheme" id="themeBtn" aria-label="Switch to light mode" title="Switch to light mode (currently Dark)">{SUN_SVG}</button>',
    content,
    flags=re.DOTALL
)

# 2. Add the JS functions to the global scope of the main <script> tag
JS_CODE = f"""
// Theme Management Engine
function getCurrentTheme() {{
  return document.documentElement.getAttribute("data-theme") || localStorage.getItem("clipflow_theme") || "dark";
}}

function updateThemeIcon() {{
  const isDark = getCurrentTheme() === "dark";
  const sunSvg = `{SUN_SVG}`;
  const moonSvg = `{MOON_SVG}`;
  const btns = document.querySelectorAll("#themeBtn, [data-act='toggletheme']");
  btns.forEach(b => {{
    b.innerHTML = isDark ? sunSvg : moonSvg;
    b.setAttribute("title", isDark ? "Switch to light mode (currently Dark)" : "Switch to dark mode (currently Light)");
    b.setAttribute("aria-label", isDark ? "Switch to light mode" : "Switch to dark mode");
  }});
}}

function toggleTheme() {{
  const current = getCurrentTheme();
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.classList.add("theme-transitioning");
  document.documentElement.setAttribute("data-theme", next);
  if (next === "dark") {{
    document.documentElement.classList.add("dark");
  }} else {{
    document.documentElement.classList.remove("dark");
  }}
  try {{
    localStorage.setItem("clipflow_theme", next);
  }} catch(e) {{}}
  updateThemeIcon();
  if (typeof drawTimelineCanvas === "function") {{
    try {{ drawTimelineCanvas(); }} catch(e) {{}}
  }}
  setTimeout(() => {{
    document.documentElement.classList.remove("theme-transitioning");
  }}, 260);
  if (typeof toast === "function") {{
    toast(next === "dark" ? "Dark mode activated" : "Light mode activated", "ok");
  }}
}}
window.toggleTheme = toggleTheme;
window.updateThemeIcon = updateThemeIcon;
window.getCurrentTheme = getCurrentTheme;
"""

# Find where the main script tag begins: <script> at line ...
# Let's insert JS_CODE right inside the main <script> tag
if "window.toggleTheme = toggleTheme;" not in content:
    content = content.replace("<script>\n'use strict';", "<script>\n'use strict';\n" + JS_CODE)
    if "window.toggleTheme = toggleTheme;" not in content:
        # Fallback: place right after first <script>
        m = re.search(r'(<script[^>]*>)', content)
        if m:
            content = content[:m.end()] + "\n" + JS_CODE + "\n" + content[m.end():]

# Also ensure updateThemeIcon() is called on page startup
if "updateThemeIcon();" not in content:
    content = content.replace("tick();", "updateThemeIcon();\n  tick();", 1)

with open(INDEX_FILE, "w", encoding="utf-8") as f:
    f.write(content)

print("Successfully injected toggleTheme, updateThemeIcon and SVG into web/index.html!")
