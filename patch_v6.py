#!/usr/bin/env python3
"""Shortener rules: Bot PM is admin-controlled; channels fall back to the admin's. Safe to run twice."""
import ast
import re
import shutil
import sys

files = {p: open(p, encoding="utf-8").read() for p in ("bot.py", "settings.py", "post_settings.py")}
new = dict(files)


def sub(path, pattern, repl, count=1):
    new[path], n = re.subn(pattern, repl, new[path], count=count, flags=re.M)
    if not n:
        sys.exit(f"{path}: could not find an insert point. Nothing changed.")
    return n


if "import shortrules\n" not in new["bot.py"]:
    sub("bot.py", r"^(import menus\n)", r"\1import shortrules\n")
    pm = sub("bot.py", r'^([ \t]*)(short_en\s*=\s*user_cfg\.get\(|if user_cfg\.get\("shortener_enabled")',
             r"\1user_cfg = await shortrules.pm(user_cfg)\n\1\2", count=0)
    if pm != 3:
        sys.exit(f"bot.py: expected 3 Bot PM link places, found {pm}. Nothing changed.")
    sub("bot.py", r'^([ \t]*)(if ch_cfg and ch_cfg\.get\("shortener_url"\))',
        r"\1ch_cfg = await shortrules.channel(ch_cfg)\n\1\2")

if "import shortrules\n" not in new["settings.py"]:
    sub("settings.py", r"^(import db\b[^\n]*\n)", r"\1import shortrules\n")
    sub("settings.py", r"^([ \t]*)(data, uid = q\.data, q\.from_user\.id\n)", r'''\1\2
\1# the Bot PM shortener belongs to the bot owner
\1if data in ("set:pm:shortmenu", "set:pm:shortener", "set:pm:rmshort", "set:pm:toggleshort") \\
\1        and uid not in shortrules.ADMINS:
\1    return
''')

if "shortrules" not in new["post_settings.py"]:
    sub("post_settings.py", r"^(async def _shorten\(cfg, url\):\n)",
        r"\1    import shortrules\n    cfg = await shortrules.post(cfg)\n")

for src in new.values():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak6")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
