#!/usr/bin/env python3
"""Hooks extras.py into the bot. Safe to run twice."""
import ast
import re
import shutil
import sys

files = {p: open(p, encoding="utf-8").read() for p in ("bot.py", "settings.py")}
new = dict(files)


def sub(path, pattern, repl, count=1):
    new[path], n = re.subn(pattern, repl, new[path], count=count, flags=re.M)
    if not n:
        sys.exit(f"{path}: could not find an insert point. Nothing changed.")


if "import extras\n" not in new["bot.py"]:
    sub("bot.py", r"^(import playlist\n)", r"\1import extras\n")
    sub("bot.py", r"^([ \t]*)(playlist\.register\([^\n]*\n)", r"\1\2\1extras.register(app, is_admin, load_db)\n")
    args = 'file_name, locals().get("orig_caption", "")'
    sub("bot.py", r'\.replace\("\{token\}",\s*token\)',
        '.replace("{token}", token)'
        f'.replace("{{language}}", extras.language({args}))'
        f'.replace("{{quality}}", extras.quality({args}))'
        f'.replace("{{audio_codec}}", extras.codec({args}))', count=0)

if "import extras\n" not in new["settings.py"]:
    sub("settings.py", r"^(import db\b[^\n]*\n)", r"\1import extras\n")
    sub("settings.py", r'^([ \t]*)(await update\.message\.reply_text\("✅ (?:Channel c|C)aption saved\."\)\n)',
        r"\1\2\1await extras.preview(update, text)\n", count=0)
    sub("settings.py", r'^([ \t]*)("<code>\{token\}</code> — token)\\n\\n"\n',
        r'\1\2\\n"\n\1"<code>{language}</code> — audio language\\n"\n'
        r'\1"<code>{quality}</code> — resolution\\n"\n'
        r'\1"<code>{audio_codec}</code> — audio codec\\n\\n"\n')

for src in new.values():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak3")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
