"""
Playlist mode: group several episodes under one link.

  /playlist My Show S01   start, then send or forward the episodes
  /addto <id>             add episodes to an existing playlist
  /done                   get the link
  /cancel                 discard
  /playlists              list yours
  /delplaylist <id>       delete one
"""
import html
import json
import os
import re
import secrets
import time
import unicodedata

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from telegram.ext import ApplicationHandlerStop, CommandHandler, MessageHandler, filters

import db as _db
import settings
from post_settings import parse_name

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
DB_FILE = "files_db.json"
MAX_ITEMS = 100
col = _db.db["playlists"]

_open = {}          # uid -> {"title": str, "items": [...]}  (lost if the bot restarts)
_add_file = None
_is_admin = lambda uid: False


def _order(item):
    p = parse_name(item["name"])
    return (p["season"] or 0, p["ep_from"] or 0, item["name"].lower())


def pretty_name(name):
    """'ASK(boxed)Naruto_Shippuden_S01_E01_480p_Tamil.mkv' -> 'Naruto Shippuden S01E01 · 480p · Tamil'"""
    clean = re.sub(r"[\U0001F100-\U0001F1FF]+", " ", name or "")     # boxed-letter channel tags
    clean = unicodedata.normalize("NFKC", clean).strip(" _-.")
    p = parse_name(clean)
    if p["title"] == "Unknown":
        return name
    head = p["title"]
    if p["series"] and p["ep_from"] is not None:
        head += f" S{p['season'] or 1:02d}E{p['ep_from']:02d}"
        if p["ep_to"]:
            head += f"-{p['ep_to']:02d}"
    elif p["season"] is not None:
        head += f" Season {p['season']}"
    elif p["year"]:
        head += f" ({p['year']})"
    return " · ".join(x for x in (head, p["res"], p["audio"]) if x)


class _Collecting(filters.MessageFilter):
    def filter(self, message):
        return bool(message.from_user and message.from_user.id in _open)


async def start_playlist(update, ctx):
    uid = update.effective_user.id
    if not _is_admin(uid):
        return await update.message.reply_text("❌ Only admins can create playlists.")
    title = " ".join(ctx.args).strip()[:100]
    _open[uid] = {"title": title, "items": []}
    await update.message.reply_text(
        "📼 Playlist started.\nSend or forward the episodes now, then send /done.\n/cancel to stop.")


async def add_to(update, ctx):
    uid = update.effective_user.id
    if not _is_admin(uid):
        return await update.message.reply_text("❌ Only admins can edit playlists.")
    pl = await col.find_one({"_id": ctx.args[0], "owner": uid}) if ctx.args else None
    if not pl:
        return await update.message.reply_text("Use: /addto <id>  (see /playlists)")
    _open[uid] = {"title": pl["title"], "items": list(pl["items"]), "pid": pl["_id"]}
    await update.message.reply_text(
        f"📼 Adding to {pl['title']} ({len(pl['items'])} episodes).\nSend the new files, then /done.")


async def collect(update, ctx):
    msg = update.message
    uid = msg.from_user.id
    f = msg.video or msg.document or msg.audio
    pl = _open[uid]
    if len(pl["items"]) >= MAX_ITEMS:
        await msg.reply_text(f"Limit is {MAX_ITEMS} files. Send /done.")
    elif any(i["uid"] == f.file_unique_id for i in pl["items"]):
        await msg.reply_text("Already added.")
    else:
        name = f.file_name or f"video_{f.file_unique_id}.mp4"
        token = await _add_file(
            file_id=f.file_id, file_unique_id=f.file_unique_id, file_name=name,
            file_size=f.file_size or 0, mime_type=f.mime_type or "video/mp4",
            uploader_id=uid, chat_id=msg.chat_id, message_id=msg.message_id)
        pl["items"].append({"token": token, "name": name, "uid": f.file_unique_id})
        await msg.reply_text(f"➕ {len(pl['items'])}. {name}")
    raise ApplicationHandlerStop      # keep the normal upload handler out


async def done(update, ctx):
    uid = update.effective_user.id
    pl = _open.get(uid)
    if not pl or not pl["items"]:
        return await update.message.reply_text("Nothing to save. Use /playlist, then send files.")
    items = sorted(pl["items"], key=_order)
    title = pl["title"] or parse_name(items[0]["name"])["title"]
    pid = pl.get("pid") or secrets.token_urlsafe(8)
    await col.update_one(
        {"_id": pid},
        {"$set": {"owner": uid, "title": title, "items": items},
         "$setOnInsert": {"created": int(time.time())}},
        upsert=True)
    del _open[uid]
    num, key = items[0]["token"].split("_", 1)
    url = f"{BASE_URL}/watch/{num}?hash={key}&list={pid}"
    cfg = await _db.get_user(uid)
    if cfg.get("shortener_enabled", True) and cfg.get("shortener_url") and cfg.get("shortener_api_key"):
        url = await settings.shorten_url(cfg["shortener_url"], cfg["shortener_api_key"], url)
    await update.message.reply_text(
        f"✅ <b>{html.escape(title)}</b> ({len(items)} episodes)\n\n"
        f"<code>{html.escape(url)}</code>\n\nID: <code>{pid}</code>",
        parse_mode="HTML")


async def cancel(update, ctx):
    had = _open.pop(update.effective_user.id, None)
    await update.message.reply_text("Playlist discarded." if had else "No playlist in progress.")


async def my_playlists(update, ctx):
    rows = await col.find({"owner": update.effective_user.id}).sort("created", -1).to_list(20)
    text = "\n".join(f"<code>{r['_id']}</code> {html.escape(r['title'])} ({len(r['items'])})" for r in rows)
    await update.message.reply_text(text or "No playlists yet.", parse_mode="HTML")


async def del_playlist(update, ctx):
    if not ctx.args:
        return await update.message.reply_text("Use: /delplaylist <id>")
    res = await col.delete_one({"_id": ctx.args[0], "owner": update.effective_user.id})
    await update.message.reply_text("✅ Deleted." if res.deleted_count else "Not found.")


def register(app, add_file, is_admin):
    global _add_file, _is_admin
    _add_file, _is_admin = add_file, is_admin
    for cmd, fn in (("playlist", start_playlist), ("addto", add_to), ("done", done), ("cancel", cancel),
                    ("playlists", my_playlists), ("delplaylist", del_playlist)):
        app.add_handler(CommandHandler(cmd, fn), group=-1)
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & (filters.VIDEO | filters.Document.ALL | filters.AUDIO)
        & _Collecting(), collect), group=-1)


# ── Web ───────────────────────────────────────────────────────────────────────
router = APIRouter()


@router.get("/playlist.js")
async def script():
    return FileResponse("static/playlist.js", media_type="application/javascript")


@router.get("/playlist/{pid}")
async def data(pid: str):
    pl = await col.find_one({"_id": pid})
    if not pl:
        raise HTTPException(404, "Playlist not found")
    with open(DB_FILE) as f:
        files = json.load(f)
    items = []
    for i in pl["items"]:
        if i["token"] not in files:          # deleted file
            continue
        num, key = i["token"].split("_", 1)
        p = parse_name(i["name"])
        code = ""
        if p["ep_from"] is not None:
            code = f"S{p['season'] or 1:02d}E{p['ep_from']:02d}"
        items.append({"num": num, "hash": key, "name": pretty_name(i["name"]), "code": code})
    return JSONResponse({"title": pl["title"], "items": items})
