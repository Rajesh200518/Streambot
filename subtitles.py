"""
Embedded-subtitle support for StreamBot. Needs ffmpeg + ffprobe on the server.

  GET /tracks/{token}?hash=..        -> JSON list of text subtitle tracks inside the file
  GET /sub/{token}/{index}?hash=..   -> WebVTT (202 "working" while it is being prepared)

Extraction reads the file through your own /stream endpoint, runs one job at a time
at low priority, and caches the small .vtt result in ./subs_cache.
"""
import asyncio, hashlib, json, os, shutil, time
from urllib.parse import quote

FFMPEG  = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
NICE    = shutil.which("nice")
DB_FILE = os.getenv("DB_FILE", "files_db.json")
LOCAL   = f"http://127.0.0.1:{os.getenv('PORT', '8000')}"
CACHE   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subs_cache")
TEXT    = {"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text"}
LANGS = {"eng": "English", "hin": "Hindi", "tam": "Tamil", "tel": "Telugu", "mal": "Malayalam",
         "kan": "Kannada", "ben": "Bengali", "mar": "Marathi", "pan": "Punjabi", "urd": "Urdu",
         "spa": "Spanish", "fre": "French", "fra": "French", "ger": "German", "deu": "German",
         "ita": "Italian", "por": "Portuguese", "rus": "Russian", "jpn": "Japanese", "kor": "Korean",
         "chi": "Chinese", "zho": "Chinese", "ara": "Arabic", "tur": "Turkish", "ind": "Indonesian",
         "tha": "Thai", "vie": "Vietnamese"}

os.makedirs(CACHE, exist_ok=True)
for _f in os.listdir(CACHE):                       # drop cached files older than 30 days
    _p = os.path.join(CACHE, _f)
    try:
        if time.time() - os.path.getmtime(_p) > 30 * 86400: os.remove(_p)
    except OSError:
        pass

_lock  = asyncio.Semaphore(1)     # one extraction at a time keeps RAM/CPU low
_jobs  = {}                       # cache key -> "working" | "error"
_tasks = set()
_probe_cache = {}                 # full_token -> probe result


def _resolve(token, hash_):
    """Same lookup rules as server.py: token_hash first, then plain token."""
    try:
        db = json.load(open(DB_FILE, encoding="utf-8"))
    except Exception:
        return None
    full = f"{token}_{hash_}" if hash_ else token
    if full not in db:
        if token not in db: return None
        full = token
    return full, db[full]


def _label(tags, n):
    lang = (tags.get("language") or "").lower()
    name = LANGS.get(lang, lang.upper() if lang and lang != "und" else "")
    title = (tags.get("title") or "").strip()
    if title and title.lower() != name.lower():
        name = f"{name} – {title}" if name else title
    return (name or f"Subtitle {n}")[:48]


async def _run(cmd, timeout):
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill(); await proc.wait()
        return None, b"timeout", -1
    return out, err, proc.returncode


async def probe(url):
    """List subtitle tracks (text ones usable, image ones counted)."""
    if not FFPROBE: return {"ffmpeg": False, "subs": [], "skipped": 0}
    out, _, rc = await _run([FFPROBE, "-v", "error", "-print_format", "json", "-show_entries",
                             "stream=index,codec_name,codec_type:stream_tags=language,title",
                             "-i", url], 60)
    if rc != 0 or not out: return {"ffmpeg": True, "subs": [], "skipped": 0}
    subs, skipped, n = [], 0, 0
    for s in json.loads(out).get("streams", []):
        if s.get("codec_type") != "subtitle": continue
        n += 1
        if s.get("codec_name") in TEXT:
            subs.append({"index": s["index"], "label": _label(s.get("tags", {}), n),
                         "codec": s["codec_name"]})
        else:
            skipped += 1
    return {"ffmpeg": True, "subs": subs, "skipped": skipped}


async def extract(url, index, out_path):
    """Convert one subtitle stream to WebVTT. Returns True on success."""
    async with _lock:
        tmp = out_path + ".part"
        cmd = [FFMPEG, "-nostdin", "-v", "error", "-y", "-i", url, "-map", f"0:{index}",
               "-c:s", "webvtt", "-f", "webvtt", tmp]
        if NICE: cmd = [NICE, "-n", "19"] + cmd
        _, _, rc = await _run(cmd, 1800)
        ok = rc == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 10
        if ok: os.replace(tmp, out_path)
        elif os.path.exists(tmp): os.remove(tmp)
        return ok


def _cache_path(full, index):
    return os.path.join(CACHE, hashlib.sha1(full.encode()).hexdigest()[:20] + f"_{int(index)}.vtt")


def _stream_url(token, hash_):
    return f"{LOCAL}/stream/{quote(token, safe='')}?hash={quote(hash_, safe='')}"


try:
    from fastapi import APIRouter
    from fastapi.responses import JSONResponse, FileResponse

    router = APIRouter()

    @router.get("/tracks/{token}")
    async def tracks(token: str, hash: str = ""):
        r = _resolve(token, hash)
        if not r: return JSONResponse({"ffmpeg": bool(FFPROBE), "subs": [], "skipped": 0}, status_code=404)
        full, _ = r
        if full not in _probe_cache:
            _probe_cache[full] = await probe(_stream_url(token, hash))
        return _probe_cache[full]

    @router.get("/sub/{token}/{index}")
    async def sub(token: str, index: int, hash: str = ""):
        r = _resolve(token, hash)
        if not r or not FFMPEG: return JSONResponse({"status": "unavailable"}, status_code=404)
        full, _ = r
        info = _probe_cache.get(full) or await probe(_stream_url(token, hash))
        _probe_cache[full] = info
        if index not in [s["index"] for s in info["subs"]]:
            return JSONResponse({"status": "unknown track"}, status_code=404)
        path, key = _cache_path(full, index), f"{full}:{index}"
        if os.path.exists(path):
            return FileResponse(path, media_type="text/vtt; charset=utf-8",
                                headers={"Cache-Control": "public, max-age=86400"})
        if _jobs.get(key) == "error":
            _jobs.pop(key, None)
            return JSONResponse({"status": "error"}, status_code=500)
        if key not in _jobs:
            _jobs[key] = "working"
            async def job():
                ok = await extract(_stream_url(token, hash), index, path)
                if ok: _jobs.pop(key, None)
                else:  _jobs[key] = "error"
            t = asyncio.create_task(job()); _tasks.add(t); t.add_done_callback(_tasks.discard)
        return JSONResponse({"status": "working"}, status_code=202)
except ImportError:      # lets the file be imported/tested without FastAPI installed
    router = None
    
