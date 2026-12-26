#!/usr/bin/env python3
"""Button layout editor + new settings menus. Safe to run twice."""
import ast
import re
import shutil
import sys

files = {p: open(p, encoding="utf-8").read() for p in ("bot.py", "settings.py")}
new = dict(files)


def sub(path, pattern, repl, count=1, flags=re.M):
    new[path], n = re.subn(pattern, repl, new[path], count=count, flags=flags)
    if not n:
        sys.exit(f"{path}: could not find an insert point ({pattern[:40]}). Nothing changed.")


PM = '''async def _show_pm_settings(q):
    u = await db.get_user(q.from_user.id)
    buttons = u.get("buttons_enabled", True)
    mode = u.get("upload_mode", "buttons")
    text = ("👤 <b>Bot PM</b>\\n\\n"
            f"📝 Caption: {'✅ Custom' if u.get('caption_template') else '➖ Default'}\\n"
            f"🎛 Layout: {'✅ Custom' if u.get('button_layout') else '➖ Default'}\\n"
            f"🔘 Buttons on files: {'✅ On' if buttons else '🔴 Off'}\\n"
            f"📤 Upload mode: {'📁 Files' if mode == 'files' else '🔘 Buttons'}")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Caption", callback_data="set:pm:captionmenu"),
         InlineKeyboardButton("🎛 Layout", callback_data="ui:b:pm")],
        [InlineKeyboardButton("🔴 Buttons off" if buttons else "✅ Buttons on", callback_data="set:pm:togglebtns"),
         InlineKeyboardButton("📁 Files mode" if mode == "buttons" else "🔘 Buttons mode",
                              callback_data="set:pm:togglemode")],
        [InlineKeyboardButton("🛠 Reset", callback_data="set:pm:reset"),
         InlineKeyboardButton("◀️ Back", callback_data="set:back")],
    ])
    await _safe_edit(q, text, parse_mode="HTML", reply_markup=kb)'''

CH = '''async def _show_channel_details(q, chat_id: int):
    c = await db.get_channel(chat_id)
    if not c:
        await _safe_edit(q, "❌ Channel not found.")
        return
    buttons = c.get("buttons_enabled", True)
    text = (f"📣 <b>{html.escape(c['title'])}</b>\\n<code>{c['_id']}</code>\\n\\n"
            f"📝 Caption: {'✅ Custom' if c.get('caption_template') else '➖ Default'}\\n"
            f"🎛 Layout: {'✅ Custom' if c.get('button_layout') else '➖ Default'}\\n"
            f"🔘 Buttons: {'✅ On' if buttons else '🔴 Off'}")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Caption", callback_data=f"set:ch:captionmenu:{chat_id}"),
         InlineKeyboardButton("🎛 Layout", callback_data=f"ui:b:{chat_id}")],
        [InlineKeyboardButton("🔴 Buttons off" if buttons else "✅ Buttons on",
                              callback_data=f"set:ch:togglebtns:{chat_id}"),
         InlineKeyboardButton("🛠 Reset", callback_data=f"set:ch:reset:{chat_id}")],
        [InlineKeyboardButton("❌ Remove channel", callback_data=f"set:ch:delete:{chat_id}"),
         InlineKeyboardButton("◀️ Back", callback_data="set:channels")],
    ])
    await _safe_edit(q, text, parse_mode="HTML", reply_markup=kb)'''

s = new["settings.py"]
if '"ui:short"' not in s:
    nodes = {n.name: n for n in ast.parse(s).body if isinstance(n, ast.AsyncFunctionDef)}
    lines = s.split("\n")
    swaps = {"_show_pm_settings": PM, "_show_channel_details": CH}
    if not all(k in nodes for k in swaps):
        sys.exit("settings.py: menu functions not found. Nothing changed.")
    for name in sorted(swaps, key=lambda k: nodes[k].lineno, reverse=True):
        lines[nodes[name].lineno - 1:nodes[name].end_lineno] = swaps[name].split("\n")
    new["settings.py"] = "\n".join(lines)

    sub("settings.py", r"^(import db\b[^\n]*\n)", r"import html\n\1")
    sub("settings.py",
        r'^[ \t]*\[InlineKeyboardButton\("👤 Bot PM Settings",[^\n]*\n[ \t]*\[InlineKeyboardButton\("📡 Channels Settings",[^\n]*\n',
        '        [InlineKeyboardButton("👤 Bot PM", callback_data="set:pm"),\n'
        '         InlineKeyboardButton("📡 Channels", callback_data="set:channels")],\n'
        '        [InlineKeyboardButton("🔗 Shortener", callback_data="ui:short"),\n'
        '         InlineKeyboardButton("🎛 Buttons", callback_data="ui:btns")],\n')
    # shortener pages now go back to the Shortener section
    sub("settings.py", r'(InlineKeyboardButton\("◀️ Back", callback_data=)"set:pm"(\)\]\)\n[ \t]*await _safe_edit\(q, text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup\(rows\)\))',
        r'\1"ui:short"\2')
    sub("settings.py", r'(rows\.append\(\[InlineKeyboardButton\("◀️ Back", callback_data=)f"set:ch:view:\{chat_id\}"(\)\]\))',
        r'\1"ui:short"\2')
    sub("settings.py", r"^([ \t]*)(await db\.reset_channel\(chat_id\)\n)",
        r'\1\2\1await db.set_channel_field(chat_id, "button_layout", None)\n')

# the /start → Settings button uses its own menu
b = new["bot.py"]
if "import menus\n" not in b:
    sub("bot.py", r"^(import extras\n)", r"\1import menus\n")
    sub("bot.py", r"^([ \t]*)(extras\.register\([^\n]*\n)", r"\1\2\1menus.register(app)\n")
    sub("bot.py", r'\[InlineKeyboardButton\("📡 Channels Settings", callback_data="set:channels"\)\],',
        '[InlineKeyboardButton("📡 Channels Settings", callback_data="set:channels")],\n'
        '            [InlineKeyboardButton("🔗 Shortener", callback_data="ui:short"),\n'
        '             InlineKeyboardButton("🎛 Buttons", callback_data="ui:btns")],')
    cfg = 'locals().get("ch_cfg") or locals().get("user_cfg")'
    sub("bot.py", r"^([ \t]*)tl_buttons = \[\n.*?\n\1\]\n",
        rf"\1tl_buttons = menus.tl(ch_cfg, display_watch_url, dl_url)\n", flags=re.M | re.S)
    sub("bot.py", r"^([ \t]*)tl_btns = \[\n.*?\n\1\]\n",
        rf"\1tl_btns = menus.tl(user_cfg, display_watch_url, dl_url)\n", flags=re.M | re.S)

    def keyboard(m):
        block = m.group(0)
        if "url=display_watch_url" not in block:
            return block
        delete = ", delete=token" if "del:{token}" in block else ""
        return f"{m.group(1)}kb = menus.ptb({cfg}, display_watch_url, dl_url{delete})\n"

    new["bot.py"] = re.sub(r"^([ \t]*)kb = InlineKeyboardMarkup\(\[\n.*?\n\1\]\)\n",
                           keyboard, new["bot.py"], flags=re.M | re.S)

for src in new.values():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak4")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
