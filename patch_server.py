#!/usr/bin/env python3
"""
One-time edits for server.py. Safe to run more than once: it only adds what is missing.
Usage:  python3 patch_server.py
"""
import re, shutil, sys

P = "server.py"
s = open(P, encoding="utf-8").read()
orig, done = s, []

# 1) streaming fix (Telethon returns memoryview chunks)
if "yield bytes(chunk)" not in s and re.search(r"^\s*yield chunk$", s, re.M):
    s = re.sub(r"^(\s*)yield chunk$", r"\1yield bytes(chunk)", s, flags=re.M); done.append("streaming fix")

# 2) embedded subtitles router + view counter import, placed right before `app = FastAPI(`
add = ""
if "subtitles_router" not in s:
    add += "from subtitles import router as subtitles_router\n"
if "viewcount import" not in s:
    add += "from fastapi import Request\nfrom viewcount import should_count\n"
if add:
    s, n = re.subn(r"^(app\s*=\s*FastAPI\()", add + r"\1", s, count=1, flags=re.M)
    if n: done.append("imports")
    else: sys.exit("Could not find the `app = FastAPI(` line. Nothing changed.")
if "include_router(subtitles_router)" not in s:
    s, n = re.subn(r"^(app\s*=\s*FastAPI\([^\n]*\)\n)", r"\1app.include_router(subtitles_router)\n", s, count=1, flags=re.M)
    if n: done.append("subtitles router")

# 3) count each visitor once per hour, skip link-preview bots
if "should_count(" not in s:
    s, n1 = re.subn(r"async def watch_page\(token: str", "async def watch_page(request: Request, token: str", s, count=1)
    s, n2 = re.subn(r'^(\s*)db\[full_token\]\["views"\] \+= 1\n\s*save_db\(db\)',
                    r'\1if should_count(request, full_token):\n\1    db[full_token]["views"] = db[full_token].get("views", 0) + 1\n\1    save_db(db)',
                    s, count=1, flags=re.M)
    if n1 and n2: done.append("view counter")
    else: sys.exit("Could not find the view-count lines in watch_page. Nothing changed.")

# 4) serve ./static (put your intro video there) and pass INTRO_VIDEO to the page
STATIC_BLOCK = (
    "import os as _os\n"
    "from fastapi.staticfiles import StaticFiles\n"
    "_static = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'static')\n"
    "if _os.path.isdir(_static):\n"
    "    app.mount('/static', StaticFiles(directory=_static), name='static')\n"
)
if "StaticFiles" not in s:
    s, n = re.subn(r"^(app\.include_router\(subtitles_router\)\n)", lambda m: m.group(1) + STATIC_BLOCK, s, count=1, flags=re.M)
    if n: done.append("static folder")
if "intro_video=" not in s:
    s, n = re.subn(r"bot_link=BOT_LINK,", 'bot_link=BOT_LINK, intro_video=os.getenv("INTRO_VIDEO", ""),', s, count=1)
    if n: done.append("INTRO_VIDEO option")
    else: print("note: could not find the page render call, INTRO_VIDEO option skipped")

# 5) intro on/off switch (set with /intro in the bot)
if "intro_enabled" not in s:
    s, n1 = re.subn(r"^(app\s*=\s*FastAPI\()", "from intro_setting import intro_enabled\n" + r"\1", s, count=1, flags=re.M)
    s, n2 = re.subn(r'(intro_video=os\.getenv\("INTRO_VIDEO", ""\),)', r"\1 intro_on=intro_enabled(),", s, count=1)
    if n1 and n2: done.append("intro switch")
    else: print("note: could not add the intro switch (page render call not found)")

import ast
ast.parse(s)
if s != orig:
    shutil.copy(P, P + ".bak")
    open(P, "w", encoding="utf-8").write(s)
print("changed:", ", ".join(done) if done else "nothing, everything was already in place")
