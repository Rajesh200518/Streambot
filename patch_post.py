#!/usr/bin/env python3
"""
Connects Post Settings to the bot. Edits bot.py and settings.py. Safe to run more than once.
Usage:  python3 patch_post.py
Run it in the bot folder, after uploading post_settings.py.
"""
import ast, re, shutil, sys


def edit(path, fn):
    s = open(path, encoding="utf-8").read()
    new, done = fn(s)
    try:
        ast.parse(new)
    except SyntaxError as e:
        sys.exit(f"{path}: the result would not compile ({e}). Nothing changed.")
    if new != s:
        shutil.copy(path, path + ".bak")
        open(path, "w", encoding="utf-8").write(new)
    print(f"{path}: " + (", ".join(done) if done else "already in place"))


def bot_edit(s):
    done = []
    if "post_settings" in s:
        return s, done
    s, a = re.subn(r"^(import settings\n(?:import intro_setting\n)?)", r"\1import post_settings\n", s, count=1, flags=re.M)
    s, b = re.subn(r"^([ \t]*)(app\s*=\s*Application\.builder\(\)[^\n]*\n)",
                   lambda m: m.group(1) + m.group(2) + m.group(1) + "post_settings.register(app, is_admin)\n", s, count=1, flags=re.M)

    def hook(m):
        i = m.group(2)
        return (m.group(1) + f"{i}if is_channel:\n{i}    try:\n"
                f"{i}        await post_settings.on_channel_file(ctx.application, msg, token, file_name, size_bytes, watch_url, dl_url)\n"
                f"{i}    except Exception as e:\n{i}        logger.warning(f\"post_settings hook failed: {{e}}\")\n")
    s, c = re.subn(r"(\n([ \t]*)is_channel = bool\(update\.channel_post\)\n[ \t]*display_watch_url = watch_url\n)", hook, s, count=1)
    if not (a and b and c):
        sys.exit("bot.py: could not find all three places (import settings / Application.builder() / is_channel line). Nothing changed.")
    return s, ["import", "register", "upload hook"]


def settings_edit(s):
    if "post:menu" in s:
        return s, []
    s, n = re.subn(r'(callback_data="set:channels"\)\],\n)([ \t]*\]\))',
                   lambda m: m.group(1) + '        [InlineKeyboardButton("📢 Post Settings", callback_data="post:menu")],\n' + m.group(2), s, count=1)
    if not n:
        sys.exit("settings.py: could not find the main menu. Nothing changed.")
    return s, ["Post Settings button"]


edit("bot.py", bot_edit)
edit("settings.py", settings_edit)
