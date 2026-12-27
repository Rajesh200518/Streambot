#!/usr/bin/env python3
"""Shortener and Layout live inside each channel (and inside Bot PM for the owner). Safe to run twice."""
import ast
import re
import shutil
import sys

files = {p: open(p, encoding="utf-8").read() for p in ("bot.py", "settings.py")}
new = dict(files)

PM = '''async def _show_pm_settings(q):
    uid = q.from_user.id
    u = await db.get_user(uid)
    owner = uid in shortrules.ADMINS
    buttons = u.get("buttons_enabled", True)
    mode = u.get("upload_mode", "buttons")
    text = ("👤 <b>Bot PM</b>\\n\\n"
            f"📝 Caption: {'✅ Custom' if u.get('caption_template') else '➖ Default'}\\n"
            f"🔘 Buttons on files: {'✅ On' if buttons else '🔴 Off'}\\n"
            f"📤 Upload mode: {'📁 Files' if mode == 'files' else '🔘 Buttons'}")
    rows = [[InlineKeyboardButton("📝 Caption", callback_data="set:pm:captionmenu")]]
    if owner:
        rows.append([InlineKeyboardButton("🔗 Shortener", callback_data="set:pm:shortmenu"),
                     InlineKeyboardButton("🎛 Layout", callback_data="ui:b:pm")])
    rows.append([InlineKeyboardButton("🔴 Buttons off" if buttons else "✅ Buttons on",
                                      callback_data="set:pm:togglebtns"),
                 InlineKeyboardButton("📁 Files mode" if mode == "buttons" else "🔘 Buttons mode",
                                      callback_data="set:pm:togglemode")])
    rows.append([InlineKeyboardButton("🛠 Reset", callback_data="set:pm:reset"),
                 InlineKeyboardButton("◀️ Back", callback_data="set:back")])
    await _safe_edit(q, text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))'''

CH = '''async def _show_channel_details(q, chat_id: int):
    c = await db.get_channel(chat_id)
    if not c:
        await _safe_edit(q, "❌ Channel not found.")
        return
    buttons = c.get("buttons_enabled", True)
    if not c.get("shortener_url"):
        short = "➖ Not set"
    else:
        short = "🟢 On" if c.get("shortener_enabled", True) else "🔴 Off"
    text = (f"📣 <b>{html.escape(c['title'])}</b>\\n<code>{c['_id']}</code>\\n\\n"
            f"📝 Caption: {'✅ Custom' if c.get('caption_template') else '➖ Default'}\\n"
            f"🔗 Shortener: {short}\\n"
            f"🎛 Layout: {'✅ Custom' if c.get('button_layout') else '➖ Default'}\\n"
            f"🔘 Buttons: {'✅ On' if buttons else '🔴 Off'}")
    if q.from_user.id not in shortrules.ADMINS:
        text += "\\n\\nWithout your own shortener, the bot owner's shortener is used."
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔗 Shortener", callback_data=f"set:ch:shortmenu:{chat_id}"),
         InlineKeyboardButton("🎛 Layout", callback_data=f"ui:b:{chat_id}")],
        [InlineKeyboardButton("📝 Caption", callback_data=f"set:ch:captionmenu:{chat_id}"),
         InlineKeyboardButton("🔴 Buttons off" if buttons else "✅ Buttons on",
                              callback_data=f"set:ch:togglebtns:{chat_id}")],
        [InlineKeyboardButton("🛠 Reset", callback_data=f"set:ch:reset:{chat_id}"),
         InlineKeyboardButton("❌ Remove", callback_data=f"set:ch:delete:{chat_id}")],
        [InlineKeyboardButton("◀️ Back", callback_data="set:channels")],
    ])
    await _safe_edit(q, text, parse_mode="HTML", reply_markup=kb)'''

MAIN = (r'\n[ \t]*\[InlineKeyboardButton\("🔗 Shortener", callback_data="ui:short"\),'
        r'\s*InlineKeyboardButton\("🎛 Buttons", callback_data="ui:btns"\)\],')

s = new["settings.py"]
if "owner = uid in shortrules.ADMINS" not in s:
    if "import shortrules\n" not in s:
        sys.exit("Run patch_v6.py first. Nothing changed.")
    nodes = {n.name: n for n in ast.parse(s).body if isinstance(n, ast.AsyncFunctionDef)}
    swaps = {"_show_pm_settings": PM, "_show_channel_details": CH}
    lines = s.split("\n")
    for name in sorted(swaps, key=lambda k: nodes[k].lineno, reverse=True):
        lines[nodes[name].lineno - 1:nodes[name].end_lineno] = swaps[name].split("\n")
    s = re.sub(MAIN, "", "\n".join(lines))
    # shortener pages go back to where they were opened from
    s = s.replace('callback_data="ui:short")])\n    await _safe_edit', 'callback_data="set:pm")])\n    await _safe_edit', 1)
    s = s.replace('callback_data="ui:short"', 'callback_data=f"set:ch:view:{chat_id}"')
    new["settings.py"] = s
    new["bot.py"] = re.sub(MAIN, "", new["bot.py"])

for src in new.values():
    ast.parse(src)
for path, src in new.items():
    if src != files[path]:
        shutil.copy(path, path + ".bak7")
        open(path, "w", encoding="utf-8").write(src)
        print("changed:", path)
print("done")
