#!/usr/bin/env python3
"""Adds playlist mode to bot.py, server.py and watch_template.py. Safe to run twice."""
import ast
import re
import shutil
import sys

files = {p: open(p, encoding="utf-8").read() for p in ("bot.py", "server.py", "watch_template.py")}
new = dict(files)


def insert(path, marker, pattern, repl):
    if marker in new[path]:
        return
    new[path], n = re.subn(pattern, repl, new[path], count=1, flags=re.M)
    if not n:
        sys.exit(f"Could not find the insert point in {path}. Nothing changed.")


insert("bot.py", "import playlist\n", r"^(import settings\n)", r"\1import playlist\n")
insert("bot.py", "playlist.register(", r"^([ \t]*)(app\s*=\s*Application\.builder\(\)[^\n]*\n)",
       r"\1\2\1playlist.register(app, add_file, is_admin)\n")
insert("server.py", "playlist_router", r"^(app\s*=\s*FastAPI\([^\n]*\)\n)",
       r"\1from playlist import router as playlist_router\napp.include_router(playlist_router)\n")
insert("watch_template.py", "/playlist.js", r"^(</body>)", r'<script src="/playlist.js" defer></script>\n\1')

for path, src in new.items():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
