#!/usr/bin/env python3
"""Loads the newest player script, and lets only channel admins add or manage a channel. Safe to run twice."""
import ast
import re
import shutil
import sys

files = {p: open(p, encoding="utf-8").read() for p in ("watch_template.py", "settings.py")}
new = dict(files)


def sub(path, pattern, repl):
    new[path], n = re.subn(pattern, repl, new[path], count=1, flags=re.M)
    if not n:
        sys.exit(f"{path}: could not find an insert point. Nothing changed.")


# a new address, so browsers and Cloudflare cannot serve the old cached script
if "/playlist.js?v=5" not in new["watch_template.py"]:
    sub("watch_template.py", r'/playlist\.js(\?v=\d+)?(?=")', "/playlist.js?v=5")

if "# admin check" not in new["settings.py"]:
    sub("settings.py", r"^([ \t]*)(await db\.add_channel\()", r'''\1# admin check: forwarding a post must not be enough to take over a channel
\1try:
\1    member = await ctx.bot.get_chat_member(origin_chat.id, uid)
\1    is_channel_admin = member.status in ("administrator", "creator")
\1except Exception:
\1    is_channel_admin = False
\1if not is_channel_admin:
\1    await msg.reply_text("❌ Only an admin of that channel can add it. Make sure I'm an admin there too.")
\1    return
\1\2''')
    sub("settings.py", r"^([ \t]*)(data, uid = q\.data, q\.from_user\.id\n)", r'''\1\2
\1# only the person who added a channel can manage it
\1if data.startswith("set:ch:") and data.count(":") >= 3:
\1    channel = await db.get_channel(int(data.split(":")[3]))
\1    if not channel or channel.get("added_by") != uid:
\1        return
''')

for src in new.values():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak5")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
