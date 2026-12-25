#!/usr/bin/env python3
"""Safe file database + clean names. Run after uploading the new files. Safe to run twice."""
import ast
import os
import re
import shutil
import sys

if os.path.exists("playlist.js"):               # put the script where the server looks for it
    os.makedirs("static", exist_ok=True)
    shutil.copy("playlist.js", "static/playlist.js")

files = {p: open(p, encoding="utf-8").read() for p in ("bot.py", "server.py", "watch_template.py")}
new = dict(files)

for path in ("bot.py", "server.py"):
    if "from filestore import" in new[path]:
        continue
    lines = new[path].split("\n")
    found = sorted((n for n in ast.parse(new[path]).body
                    if isinstance(n, ast.FunctionDef) and n.name in ("load_db", "save_db")),
                   key=lambda n: n.lineno)
    if len(found) != 2:
        sys.exit(f"{path}: could not find load_db and save_db. Nothing changed.")
    for i, n in reversed(list(enumerate(found))):
        lines[n.lineno - 1:n.end_lineno] = ["from filestore import load_db, save_db"] if i == 0 else []
    new[path] = "\n".join(lines)

if "pretty_name" not in new["watch_template.py"]:
    s, a = re.subn(r"^(import themes as _themes\n)", r"\1from playlist import pretty_name\n",
                   new["watch_template.py"], count=1, flags=re.M)
    s, b = re.subn(r'^(\s*)name = meta\["file_name"\]$', r'\1name = pretty_name(meta["file_name"])',
                   s, count=1, flags=re.M)
    if not (a and b):
        sys.exit("watch_template.py: could not find the insert points. Nothing changed.")
    new["watch_template.py"] = s

for src in new.values():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak2")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
