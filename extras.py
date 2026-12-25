"""
Auto-add channel episodes, remove episodes, caption variables + preview, daily backup.

  /auto <id>          turn auto-add on or off for a playlist
  /episodes <id>      numbered list of a playlist
  /remove <id> 3 5    remove episodes 3 and 5 from it
  /backup             send a backup now
"""
import asyncio
import html
import io
import json
import logging
import os
import re
import time

from telegram.ext import CommandHandler, MessageHandler, filters

import db
import playlist
from post_settings import parse_best, parse_name

log = logging.getLogger(__name__)
ADMINS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip() not in ("", "0")]
_load_db = None
_task = None


# ── Caption variables ─────────────────────────────────────────────────────────
_CODECS = [(r"ddp|dd\+|eac3|e-ac-?3", "Dolby Digital Plus"), (r"truehd", "Dolby TrueHD"),
           (r"ac-?3|dd(?=[ ._]?[257][ .]\d)", "Dolby Digital"), (r"dts[ ._-]?hd", "DTS-HD"),
           (r"dts", "DTS"), (r"aac", "AAC"), (r"opus", "Opus"), (r"mp3", "MP3")]


def language(name, caption=""):
    return parse_best(name, caption)["audio"] or "Unknown"


def quality(name, caption=""):
    return parse_best(name, caption)["res"] or "Unknown"


def codec(name, caption=""):
    """Read from the name or caption only; the file itself is not inspected."""
    text = f"{name} {caption}".lower()
    for pattern, label in _CODECS:
        m = re.search(rf"(?<![a-z])(?:{pattern})(?![a-z])[ ._-]?([257]\.[01])?", text)
        if m:
            return f"{label} {m.group(1)}" if m.group(1) else label
    return "Unknown"


async def preview(update, template):
    name = "Demo_Show_S01E01_720p_Tamil_DDP5.1.mkv"
    text = template
    for key, value in {
        "{caption}": name, "{file_name}": name,
        "{stream_link}": "https://example.com/watch", "{watch_url}": "https://example.com/watch",
        "{download_link}": "https://example.com/dl", "{dl_url}": "https://example.com/dl",
        "{size}": "350.0 MB", "{token}": "000001_demo",
        "{language}": language(name), "{quality}": quality(name), "{audio_codec}": codec(name),
    }.items():
        text = text.replace(key, value)
    await update.message.reply_text("👁 Preview with a sample file:")
    try:
        await update.message.reply_text(text, parse_mode="HTML", disable_web_page_preview=True)
    except Exception as e:
        await update.message.reply_text(f"⚠️ This caption has an HTML error, please fix it:\n{e}")


# ── Playlist editing ──────────────────────────────────────────────────────────
async def _mine(update, ctx):
    pl = None
    if ctx.args:
        pl = await playlist.col.find_one({"_id": ctx.args[0], "owner": update.effective_user.id})
    if not pl:
        await update.message.reply_text("Playlist not found. See /playlists for the IDs.")
    return pl


async def episodes(update, ctx):
    pl = await _mine(update, ctx)
    if not pl:
        return
    lines = [f"{n}. {playlist.pretty_name(i['name'])}" for n, i in enumerate(pl["items"], 1)]
    head = f"{pl['title']} (auto-add {'on' if pl.get('auto') else 'off'})"
    for start in range(0, len(lines), 40):
        await update.message.reply_text("\n".join([head] + lines[start:start + 40]))


async def remove(update, ctx):
    pl = await _mine(update, ctx)
    if not pl:
        return
    try:
        drop = {int(x) for x in ctx.args[1:]}
    except ValueError:
        drop = set()
    if not drop or not all(1 <= n <= len(pl["items"]) for n in drop):
        return await update.message.reply_text("Use: /remove <id> <number> (numbers from /episodes)")
    keep = [i for n, i in enumerate(pl["items"], 1) if n not in drop]
    if not keep:
        return await update.message.reply_text("That would empty it. Use /delplaylist <id> instead.")
    await playlist.col.update_one({"_id": pl["_id"]}, {"$set": {"items": keep}})
    await update.message.reply_text(f"✅ Removed {len(drop)}. {len(keep)} episodes left.")


async def auto(update, ctx):
    pl = await _mine(update, ctx)
    if not pl:
        return
    on = not pl.get("auto")
    await playlist.col.update_one({"_id": pl["_id"]}, {"$set": {"auto": on}})
    await update.message.reply_text(
        f"Auto-add is {'ON' if on else 'OFF'} for {pl['title']}.\n"
        + ("New posts in your connected channels with the same title, season and quality will be added."
           if on else ""))


def _series(info):
    return (re.sub(r"[^a-z0-9]", "", info["title"].lower()), info["season"] or 1, info["res"])


async def on_channel_post(update, ctx):
    """Runs after the normal upload handler, so the file already has a token."""
    msg = update.channel_post
    f = msg.video or msg.document or msg.audio
    found = next(((t, m) for t, m in _load_db().items()
                  if m["chat_id"] == msg.chat_id and m["message_id"] == msg.message_id), None)
    channel = await db.get_channel(msg.chat_id)
    if not found or not channel:
        return
    token, meta = found
    info = parse_best(meta["file_name"], msg.caption or "")
    if info["ep_from"] is None:
        return
    rows = await playlist.col.find({"owner": channel["added_by"], "auto": True}).to_list(200)
    for pl in rows:
        items = pl["items"]
        if _series(parse_name(items[0]["name"])) != _series(info):
            continue
        if len(items) >= playlist.MAX_ITEMS:
            continue
        if any(i["uid"] == f.file_unique_id or parse_name(i["name"])["ep_from"] == info["ep_from"]
               for i in items):
            continue
        name = meta["file_name"]
        if parse_name(name)["ep_from"] is None:      # episode number was only in the post caption
            name = f"{info['title']} S{info['season'] or 1:02d}E{info['ep_from']:02d} {info['res']}.mkv"
        items = sorted(items + [{"token": token, "name": name, "uid": f.file_unique_id}],
                       key=playlist._order)
        await playlist.col.update_one({"_id": pl["_id"]}, {"$set": {"items": items}})
        try:
            await ctx.bot.send_message(
                pl["owner"], f"➕ Added to {pl['title']}: {playlist.pretty_name(name)}")
        except Exception as e:
            log.warning("auto-add notice failed: %s", e)


# ── Backup ────────────────────────────────────────────────────────────────────
async def send_backup(bot):
    target = int(os.getenv("BACKUP_CHAT") or (ADMINS[0] if ADMINS else 0))
    if not target:
        return False
    stamp = time.strftime("%Y-%m-%d")
    with open("files_db.json", "rb") as f:
        await bot.send_document(target, f, filename=f"files_db-{stamp}.json")
    rows = await playlist.col.find({}).to_list(None)
    data = io.BytesIO(json.dumps(rows, indent=2, default=str).encode())
    await bot.send_document(target, data, filename=f"playlists-{stamp}.json")
    await db.db["meta"].update_one({"_id": "backup"}, {"$set": {"at": time.time()}}, upsert=True)
    return True


async def _daily(bot):
    while True:
        await asyncio.sleep(60)
        try:
            last = await db.db["meta"].find_one({"_id": "backup"})
            if not last or time.time() - last["at"] >= 86400:
                await send_backup(bot)
        except Exception as e:
            log.warning("backup failed: %s", e)
        await asyncio.sleep(3540)


async def backup_cmd(update, ctx):
    if update.effective_user.id not in ADMINS:
        return await update.message.reply_text("❌ Set your ID in ADMIN_IDS to use this.")
    try:
        ok = await send_backup(ctx.bot)
        await update.message.reply_text("✅ Backup sent." if ok else "No backup chat set.")
    except Exception as e:
        await update.message.reply_text(f"❌ Backup failed: {e}")


def register(app, is_admin, load_db):
    global _load_db, _task
    _load_db = load_db
    for cmd, fn in (("episodes", episodes), ("remove", remove), ("auto", auto), ("backup", backup_cmd)):
        app.add_handler(CommandHandler(cmd, fn))
    app.add_handler(MessageHandler(
        filters.UpdateType.CHANNEL_POST & (filters.VIDEO | filters.Document.ALL | filters.AUDIO),
        on_channel_post), group=1)
    _task = asyncio.get_running_loop().create_task(_daily(app.bot))
