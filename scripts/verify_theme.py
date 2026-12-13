with open("web/index.html", "r", encoding="utf-8") as f:
    text = f.read()

print("toggleTheme definition present:", "function toggleTheme()" in text)
print("window.toggleTheme present:", "window.toggleTheme =" in text)
print("toggletheme handler present:", 'a === "toggletheme"' in text)
for line in text.splitlines():
    if "themeBtn" in line:
        print("themeBtn line:", line.strip())
