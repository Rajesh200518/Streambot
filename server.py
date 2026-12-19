import unicodedata
import re
from urllib.parse import quote
"""
FastAPI Streaming Server — 4GB+ Support via Telethon MTProto
=============================================================
Streams files directly from Telegram using Telethon's iter_download(),
which supports Range requests (seeking) and files up to 4 GB.

Run:
    uvicorn server:app --host 0.0.0.0 --port 8000
"""

import os
import themes as _themes, json, asyncio, mimetypes
from watch_template import render_watch_page
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from telethon import TelegramClient
from telethon.tl.types import InputDocumentFileLocation

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
API_ID    = int(os.getenv("API_ID", "0"))
API_HASH  = os.getenv("API_HASH", "")
BASE_URL  = os.getenv("BASE_URL", "").rstrip("/")
DB_FILE   = "files_db.json"

# ── Telethon client (file-based session — no StringSession needed) ─────────────
tg = TelegramClient("bot_session", API_ID, API_HASH)

CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/")
BOT_LINK = os.getenv("BOT_LINK", "")   # e.g. https://t.me/YourBot
DISCLAIMER_TEXT = os.getenv("DISCLAIMER_TEXT", "")

BRAND_PRIMARY = os.getenv("BRAND_PRIMARY", "Ask")
BRAND_ACCENT = os.getenv("BRAND_ACCENT", "Botz")
BRAND_TAGLINE = os.getenv("BRAND_TAGLINE", "Premium Streaming")

app = FastAPI(title="StreamBot 4GB+")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# ── Startup / shutdown ────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    await tg.start(bot_token=BOT_TOKEN)
    print("✅  Telethon connected")

@app.on_event("shutdown")
async def shutdown():
    await tg.disconnect()

# ── DB ────────────────────────────────────────────────────────────────────────
def load_db() -> dict:
    if os.path.exists(DB_FILE):
        with open(DB_FILE) as f:
            return json.load(f)
    return {}

def save_db(db):
    with open(DB_FILE, "w") as f:
        json.dump(db, f, indent=2)

def fmt_size(b: int) -> str:
    for u in ("B","KB","MB","GB"):
        if b < 1024: return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"

# ── Telethon streaming helper ─────────────────────────────────────────────────
CHUNK = 1024 * 1024  # 1 MB chunks

async def tg_stream(chat_id: int, message_id: int,
                    offset: int = 0, limit: int = None):
    """
    Stream a Telegram file using Telethon iter_download.
    Supports byte-range requests for seeking.
    """
    msg = await tg.get_messages(chat_id, ids=message_id)
    if not msg or not msg.media:
        raise HTTPException(404, "Message/media not found")

    doc        = msg.media.document
    total_size = doc.size
    end        = (offset + limit - 1) if limit else (total_size - 1)
    to_send    = end - offset + 1

    sent = 0
    async for chunk in tg.iter_download(
        msg.media,
        offset        = offset,
        request_size  = CHUNK,
        limit         = to_send,
    ):
        if sent + len(chunk) > to_send:
            chunk = chunk[:to_send - sent]
        yield chunk
        sent += len(chunk)
        if sent >= to_send:
            break

# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/")
async def index():
    return HTMLResponse("<h2>StreamBot 4GB+ is running ✅</h2>")



def safe_filename(name):
    # Convert Unicode box/enclosed letters to ASCII equivalents
    box_map = {
        "🄰":"A","🄱":"B","🄲":"C","🄳":"D","🄴":"E","🄵":"F","🄶":"G",
        "🄷":"H","🄸":"I","🄹":"J","🄺":"K","🄻":"L","🄼":"M","🄽":"N",
        "🄾":"O","🄿":"P","🅀":"Q","🅁":"R","🅂":"S","🅃":"T","🅄":"U",
        "🅅":"V","🅆":"W","🅇":"X","🅈":"Y","🅉":"Z",
        "🅐":"A","🅑":"B","🅒":"C","🅓":"D","🅔":"E","🅕":"F","🅖":"G",
        "🅗":"H","🅘":"I","🅙":"J","🅚":"K","🅛":"L","🅜":"M","🅝":"N",
        "🅞":"O","🅟":"P","🅠":"Q","🅡":"R","🅢":"S","🅣":"T","🅤":"U",
        "🅥":"V","🅦":"W","🅧":"X","🅨":"Y","🅩":"Z",
    }
    for k, v in box_map.items():
        name = name.replace(k, v)
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    name = re.sub(r"[^\w\s\-\.]", "", name).strip()
    return name or "video"
@app.get("/stream/{token}")
async def stream(token: str, request: Request, hash: str = ""):
    db = load_db()
    full_token = f"{token}_{hash}" if hash else token
    if full_token not in db:
        if token not in db:
            raise HTTPException(404, "File not found")
        full_token = token

    meta       = db[full_token]
    total_size = meta["file_size"]
    mime       = meta["mime_type"]
    chat_id    = meta["chat_id"]
    message_id = meta["message_id"]

    range_header = request.headers.get("range")
    if range_header:
        range_val = range_header.strip().replace("bytes=", "")
        start_str, end_str = range_val.split("-")
        start = int(start_str)
        end   = int(end_str) if end_str else total_size - 1
        length = end - start + 1

        headers = {
            "Content-Range":  f"bytes {start}-{end}/{total_size}",
            "Accept-Ranges":  "bytes",
            "Content-Length": str(length),
            "Content-Disposition": f'inline; filename="{safe_filename(meta["file_name"])}"',
        }
        return StreamingResponse(
            tg_stream(chat_id, message_id, offset=start, limit=length),
            status_code=206,
            media_type=mime,
            headers=headers,
        )

    headers = {
        "Accept-Ranges":  "bytes",
        "Content-Length": str(total_size),
        "Content-Disposition": f'inline; filename="{safe_filename(meta["file_name"])}"',
    }
    return StreamingResponse(
        tg_stream(chat_id, message_id),
        status_code=200,
        media_type=mime,
        headers=headers,
    )


@app.get("/download/{token}")
async def download(token: str, hash: str = ""):
    db = load_db()
    full_token = f"{token}_{hash}" if hash else token
    if full_token not in db:
        if token not in db:
            raise HTTPException(404, "File not found")
        full_token = token

    meta       = db[full_token]
    total_size = meta["file_size"]
    chat_id    = meta["chat_id"]
    message_id = meta["message_id"]

    return StreamingResponse(
        tg_stream(chat_id, message_id),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename=\"{safe_filename(meta['file_name'])}\"; filename*=UTF-8''" + quote(meta['file_name'], safe=''),
            "Content-Length":      str(total_size),
        },
    )


@app.get("/watch/{token}", response_class=HTMLResponse)
async def watch_page(token: str, hash: str = ""):
    db = load_db()
    full_token = f"{token}_{hash}" if hash else token
    if full_token not in db:
        if token not in db:
            raise HTTPException(404, "File not found")
        full_token = token

    meta = db[full_token]
    db[full_token]["views"] += 1
    save_db(db)

    return HTMLResponse(render_watch_page(
        meta=meta, token=token, hash=hash, base_url=BASE_URL,
        size_text=fmt_size(meta["file_size"]), channel_link=CHANNEL_LINK,
        disclaimer=DISCLAIMER_TEXT,
        brand=(BRAND_PRIMARY, BRAND_ACCENT, BRAND_TAGLINE),
        theme_name=os.getenv("THEME", "bronze"), bot_link=BOT_LINK,
    ))

# patch applied below — ignore this line
