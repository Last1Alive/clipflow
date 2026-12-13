import re

with open("web/index.html", "r", encoding="utf-8") as f:
    text = f.read()

m = re.search(r'<div class="side-head">[\s\S]*?</div>\s*<nav class="nav"', text)
if m:
    print("Found side-head:")
    print(m.group(0))
else:
    print("side-head not matched")

m2 = re.search(r'<aside class="side">[\s\S]*?</aside>', text)
if m2:
    print("Found aside structure:")
    print(m2.group(0)[:600])
