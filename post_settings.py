"""
Post Settings: upload movie files to your TARGET channel and the bot posts ONE formatted
message with all the links (grouped by title) to your POST channels.

  /settings > 📢 Post Settings   (menu: channels, prefix, tags, font, audio label, sticker, shortener)

.env:  POST_ACCESS=admins | all     who may use it (default admins)
       POST_GROUP_WAIT=120          seconds to wait for more files of the same title before posting
       POST_APPEND_WINDOW=21600     movie files arriving later (seconds) are ADDED to the post
       POST_SERIES_WINDOW=2592000   same for series: every new episode of a season is added to that season's post (30 days)
       TMDB_API_KEY=...             enables movie posters (themoviedb.org)
"""
import asyncio
import html
import logging
import os
import re
import time

import db as _db

log = logging.getLogger(__name__)
SEP = "────────────"
_wait = {}          # uid -> what the bot is waiting for from that user
_buf = {}           # (owner id, title key) -> {"files": [...], "task": asyncio.Task}
_lock = None        # created on first use (needs a running loop)
_is_admin = lambda uid: False

AUDIO_LANGS = ["Tamil", "Telugu", "Hindi", "Malayalam", "Kannada", "English"]
DEFAULTS = {"enabled": False, "post_channels": [], "target": 0, "target_title": "", "prefix": "", "upper": "",
            "lower": "", "bold": False, "italic": False, "audio_pref": "", "sticker": "", "short_url": "",
            "short_key": "", "link_mode": "page", "poster": False, "wait": 0, "by_lang": True}


def allowed(uid):
    return os.getenv("POST_ACCESS", "admins").strip().lower() == "all" or bool(_is_admin(uid))


def _wait_secs():
    try: return float(os.getenv("POST_GROUP_WAIT", "120"))
    except ValueError: return 120.0


# ───────────────────────────── storage (MongoDB, own collection) ─────────────────────────────
def _col():
    return _db.db["post_settings"]

async def get_cfg(uid):
    return _norm_cfg(await _col().find_one({"_id": uid}) or {})


def _norm_cfg(d):
    cfg = {**DEFAULTS, **d}
    if "audio_pref" not in d:          # settings saved by the older version: "Tamil + Multi" -> Tamil
        m = re.match(r"^\s*(\w+)\s*\+\s*multi\s*$", d.get("audio") or "", re.I)
        if m and m.group(1).title() in AUDIO_LANGS: cfg["audio_pref"] = m.group(1).title()
    cfg["post_channels"] = list(cfg.get("post_channels") or [])
    return cfg

async def save_cfg(uid, cfg):
    cfg = dict(cfg); cfg["_id"] = uid
    await _col().replace_one({"_id": uid}, cfg, upsert=True)

async def del_cfg(uid):
    await _col().delete_one({"_id": uid})

async def owners_for_target(chat_id):
    return await _col().find({"target": chat_id, "enabled": True}).to_list(length=20)


# ───────────────────────────── file name parsing ─────────────────────────────
_SRC = {"hdrip": "HDRip", "webdl": "WEB-DL", "web-dl": "WEB-DL", "webrip": "WEBRip", "bluray": "BluRay",
        "blu-ray": "BluRay", "bdrip": "BDRip", "brrip": "BRRip", "dvdrip": "DVDRip", "hdtv": "HDTV",
        "predvd": "PreDVD", "hdcam": "HDCAM", "cam": "CAM", "dvdscr": "DVDScr"}
_LANG = {"tamil": "Tamil", "telugu": "Telugu", "hindi": "Hindi", "malayalam": "Malayalam", "kannada": "Kannada",
         "bengali": "Bengali", "marathi": "Marathi", "punjabi": "Punjabi", "english": "English", "korean": "Korean",
         "japanese": "Japanese", "chinese": "Chinese", "urdu": "Urdu", "tam": "Tamil", "tel": "Telugu",
         "hin": "Hindi", "mal": "Malayalam", "kan": "Kannada", "eng": "English", "ben": "Bengali", "mar": "Marathi"}
_MISC = {"epmark", "multi", "dual", "audio", "esub", "esubs", "subs", "sub", "hdr", "hdr10", "10bit", "aac", "ac3", "ddp",
         "dd", "dd+5", "atmos", "mkv", "mp4", "avi", "x264", "h264", "avc", "hevc", "x265", "h265", "hq", "true",
         "proper", "uncut", "org", "orginal", "original", "line", "clean", "nf", "amzn", "zee5", "hs", "sony",
         "remux", "complete", "full", "movie"}
_RES = re.compile(r"^(\d{3,4})p$", re.I)
_YEAR = re.compile(r"^(19|20)\d{2}$")


_NOT_NUM = r"(?![\dpPkK]|\s?[MGmg][Bb])"          # "- 720p" or "- 400MB" is not an episode number
_EPW = r"(?:Episodes?|Eps?|E)"
_SEP = r"\s*(?:-|&|\+|,|/|to|and)\s*"


def _range_after(rest, a):
    """Reads the rest of a range after the first episode: '-85', ' to EP85', ', 82, 83', 'E02'. Returns (last, length)."""
    last, pos = a, 0
    while True:
        r = re.match(_SEP + "(?:" + _EPW + r")?\s*0*(\d{1,3})" + _NOT_NUM, rest[pos:], re.I) \
            or re.match(r"\s*" + _EPW + r"\s*0*(\d{1,3})" + _NOT_NUM, rest[pos:], re.I)
        if not r or int(r.group(1)) <= last: break
        last, pos = int(r.group(1)), pos + r.end()
    return (last if last > a else None), pos


def _find_episode(norm):
    """Returns (season, ep_from, ep_to, complete, start, end) or None."""
    m = re.search(r"\bS(?:eason)?\s*0*(\d{1,2})[\s._-]*" + _EPW + r"\s*0*(\d{1,4})(?!\d)", norm, re.I)
    if m:
        a = int(m.group(2)); b, used = _range_after(norm[m.end():], a)
        return int(m.group(1)), a, b, False, m.start(), m.end() + used
    m = re.search(r"\b0*(\d{1,2})x0*(\d{2,3})\b", norm, re.I)
    if m: return int(m.group(1)), int(m.group(2)), None, False, m.start(), m.end()
    m = re.search(r"\b" + _EPW + r"\s*0*(\d{1,4})(?!\d)", norm, re.I)
    if m:                                            # episode without "S01" right before it
        a = int(m.group(1)); b, used = _range_after(norm[m.end():], a)
        sm = re.search(r"\bS(?:eason)?\s*0*(\d{1,2})\b", norm[:m.start()] + " " + norm[m.end() + used:], re.I)
        return (int(sm.group(1)) if sm else None), a, b, False, m.start(), m.end() + used
    m = re.search(r"\bS(?:eason)?\s*0*(\d{1,2})\b", norm, re.I)
    if m:
        full = bool(re.search(r"\b(complete|full season|all episodes)\b", norm, re.I))
        return int(m.group(1)), None, None, full, m.start(), m.end()
    return None


def parse_name(name):
    base = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", name or "")
    base = re.sub(r"[\u2010-\u2015\u2212~]", "-", base)          # en dash, em dash, tilde... -> "-"
    base = re.sub(r"(?i)((?<![a-z])(?:Ep?|Episodes?)[\s._]*\(?\s*\d{1,3})\s*_\s*(\d{1,3})(?![\dpk]|\s?[mg]b)", r"\1-\2", base)   # EP(81_85), S01_EP53_56
    base = re.sub(r"^\s*@\S+?[_.\- ]+", "", base) if base.lstrip().startswith("@") else base   # drop @channel tag
    norm = re.sub(r"[()\[\]]", " ", base)
    ep = _find_episode(re.sub(r"[._]+", " ", norm))
    if ep:                                            # replace "S01E44" with a marker that ends the title
        flat = re.sub(r"[._]+", " ", norm)
        norm = flat[:ep[4]] + " EPMARK " + flat[ep[5]:]
    toks = [t for t in re.split(r"[\s._+,]+", norm) if t]
    title, year, res, src, hevc, langs, multi = [], "", "", "", False, [], False
    stopped = False
    for i, t in enumerate(toks):
        low = t.lower()
        prev = toks[i - 1].lower() if i else ""
        is_stop = True
        if _YEAR.match(t) and not year: year = t
        elif _RES.match(t): res = res if res and int(res[:-1]) > int(low[:-1]) else low
        elif low == "4k": res = res or "2160p"
        elif low in _SRC: src = ("HQ " if prev == "hq" else "TRUE " if prev == "true" else "") + _SRC[low]
        elif low in ("hevc", "x265", "h265"): hevc = True
        elif low in _LANG:
            if _LANG[low] not in langs: langs.append(_LANG[low])
        elif low in ("multi", "dual"): multi = True
        elif low in _MISC or re.match(r"^\d+kbps$", low) or re.match(r"^s\d{1,2}(e\d{1,3})?$", low): pass
        else: is_stop = False
        if is_stop: stopped = True
        elif not stopped: title.append(t)
    tt = re.sub(r"[\s\-–:|]+$", "", " ".join(title))
    tt = tt.title() if (tt.isupper() or tt.islower()) else tt
    audio = " + ".join(langs + (["Multi"] if multi else []))
    key = re.sub(r"[^a-z0-9]", "", (tt + year).lower()) or re.sub(r"[^a-z0-9]", "", base.lower())
    season, ep_from, ep_to, complete = (ep[0], ep[1], ep[2], ep[3]) if ep else (None, None, None, False)
    if season is not None: key += f"s{season}"        # one post per season
    return {"series": bool(ep), "season": season, "ep_from": ep_from, "ep_to": ep_to, "complete": complete, "title": tt.strip() or "Unknown", "year": year, "res": res, "src": src, "hevc": hevc, "audio": audio, "langs": langs, "multi": multi, "key": key}


def audio_text(cfg, files):
    """3+ audios incl. the chosen language -> '<Language> + Multi'; otherwise the normal list."""
    best = max(files, key=lambda f: len(f.get("langs") or []))          # the file that lists the most audios
    langs = list(best.get("langs") or [])
    pref = cfg.get("audio_pref") or ""
    if pref and len(langs) >= 3 and pref in langs:
        return f"{pref} + Multi"
    return " + ".join(langs + (["Multi"] if best.get("multi") else []))


def parse_best(name, caption=""):
    """Reads the file name AND the first line of the caption; uses whichever tells more, filling gaps from the other."""
    a = parse_name(name)
    line = next((l.strip() for l in (caption or "").splitlines() if l.strip() and not l.strip().startswith("#")), "")
    if not line: return a
    b = parse_name(line)
    score = lambda i: sum(bool(i[k]) for k in ("year", "res", "src", "langs")) + (2 if i["series"] else 0) + (1 if i["ep_to"] else 0) + (1 if i["title"] != "Unknown" else 0)
    base, other = (b, a) if score(b) > score(a) else (a, b)
    out = dict(base)
    for k in ("year", "res", "src", "audio"):
        if not out[k] and other[k]: out[k] = other[k]
    if not out["langs"] and other["langs"]: out["langs"], out["multi"] = other["langs"], other["multi"]
    out["hevc"] = a["hevc"] or b["hevc"]
    if not out["series"] and other["series"]:
        for k in ("series", "season", "ep_from", "ep_to", "complete"): out[k] = other[k]
    if out["title"] == "Unknown" and other["title"] != "Unknown": out["title"] = other["title"]
    out["key"] = re.sub(r"[^a-z0-9]", "", (out["title"] + out["year"]).lower()) or base["key"]
    if out["season"] is not None: out["key"] += f"s{out['season']}"
    return out


def group_lang(info, pref=""):
    """Which post a file belongs to, besides the movie/season:
       - your Multi Audio language, if the file has it                (Tam+Tel+Hin -> Tamil)
       - any other multi-audio file: one shared 'Multi' post          (Hin+Mal+Kan and Mal+Kan -> Multi)
       - a single-language file: its own language                     (Telugu -> Telugu)
       - a file that names no language: your Multi Audio language."""
    langs = info.get("langs") or []
    if not langs: return pref
    if pref and pref in langs: return pref
    if len(langs) >= 2 or info.get("multi"): return "Multi"
    return langs[0]


def _fid(msg):
    """Telegram's unique id of the attached file (the same file forwarded twice has the same id)."""
    for attr in ("document", "video", "audio", "animation", "voice"):
        m = getattr(msg, attr, None)
        fid = getattr(m, "file_unique_id", None) if m else None
        if fid: return fid
    return ""


def size_text(n):
    g = n / 1024 ** 3
    return f"{g:.1f}GB" if g >= 1 else f"{max(1, round(n / 1024 ** 2))}MB"


# ───────────────────────────── building the post ─────────────────────────────
def _ep_tag(f):
    a, b = f.get("ep_from"), f.get("ep_to")
    if a is None: return "Complete" if f.get("complete") else ""
    return f"EP({a:02d}-{b:02d})" if b and b > a else f"EP{a:02d}"


def build_post(cfg, files):
    """files: [{title, year, res, src, hevc, audio, size, url}] of one title."""
    series = any(f.get("series") for f in files)
    files = sorted(files, key=(lambda f: (f.get("ep_from") or 0, f.get("ep_to") or 0, f["size"])) if series else (lambda f: f["size"]))
    first = files[0]
    esc = html.escape
    bold, ital = bool(cfg.get("bold")), bool(cfg.get("italic"))

    def line(text, force_bold=False):
        t = esc(text)
        if bold or force_bold: t = f"<b>{t}</b>"
        if ital: t = f"<i>{t}</i>"
        return t

    resnum = lambda f: int(f["res"][:-1]) if f["res"] else 0
    best_res = max((f["res"] for f in files if f["res"]), key=lambda r: int(r[:-1]), default="")
    src = next((f["src"] for f in files if f["src"]), "")
    audio = audio_text(cfg, files)
    head = [line(f"🎬 Title : {first['title']}" + (f" ({first['year']})" if first["year"] else ""), True)]
    if first.get("season") is not None: head.append(line(f"📺 Season : {first['season']:02d}"))
    if first["year"]: head.append(line(f"📅 Year : {first['year']}"))
    if audio: head.append(line(f"🔊 Audio : {audio}"))
    q = ", ".join(x for x in (src, best_res) if x)
    if q: head.append(line(f"💿 Quality : {q}"))
    if cfg.get("prefix"): head.append(line(cfg["prefix"]))
    blocks = ["\n".join(head)]
    if cfg.get("upper"): blocks.append(line(cfg["upper"]))
    links = []
    for f in files:
        label = size_text(f["size"]) + (f" ({f['res']})" if f["res"] else "") + (" #HEVC" if f["hevc"] else "")
        tag = _ep_tag(f)
        links.append(line(f"{tag + ' - ' if tag else ''}{label} - {f['url']}"))
    blocks.append("\n\n".join(links))
    if cfg.get("lower"):
        if not re.match(r"^\s*[─━▬═—_=*•~\-]{5,}", cfg["lower"]):     # you already start with a bar: don't add ours
            blocks.append(esc(SEP))
        blocks.append(line(cfg["lower"]))
    return "\n\n".join(blocks)


CAPTION_LIMIT = 1000      # Telegram allows 1024; keep a margin (emoji count double)


def _cap_len(html_text):
    """Length Telegram counts for a caption: the visible text, in UTF-16 units."""
    vis = html.unescape(re.sub(r"<[^>]+>", "", html_text))
    return len(vis.encode("utf-16-le")) // 2


def split_message(text, limit=4000):
    if len(text) <= limit: return [text]
    out, cur = [], ""
    for part in text.split("\n\n"):
        if cur and len(cur) + len(part) + 2 > limit: out.append(cur); cur = part
        else: cur = f"{cur}\n\n{part}" if cur else part
    return out + [cur]


_SAMPLE_LANGS = ["Hindi", "Tamil", "Telugu", "Kannada"]
SAMPLE_FILES = [
    {"title": "Sample Movie", "year": "2026", "res": "480p", "src": "HQ HDRip", "hevc": False, "audio": "", "langs": _SAMPLE_LANGS, "multi": False, "size": 450 * 1024 ** 2, "url": "https://example.com/download/sample1"},
    {"title": "Sample Movie", "year": "2026", "res": "1080p", "src": "HQ HDRip", "hevc": False, "audio": "", "langs": _SAMPLE_LANGS, "multi": False, "size": int(1.4 * 1024 ** 3), "url": "https://example.com/download/sample2"},
    {"title": "Sample Movie", "year": "2026", "res": "1080p", "src": "HQ HDRip", "hevc": True, "audio": "", "langs": _SAMPLE_LANGS, "multi": False, "size": int(2.8 * 1024 ** 3), "url": "https://example.com/download/sample3"},
]


# ───────────────────────────── TMDB posters ─────────────────────────────
_poster_cache = {}      # (title, year) -> (time, image bytes or None)


def _tmdb_key():
    return os.getenv("TMDB_API_KEY", "").strip()


LANG_CODE = {"Tamil": "ta", "Telugu": "te", "Hindi": "hi", "Malayalam": "ml", "Kannada": "kn", "English": "en",
             "Bengali": "bn", "Marathi": "mr"}


async def find_poster(title, year="", series=False, lang=""):
    """Poster image bytes from TMDB, or None. Uses a poster in `lang` (Tamil, Telugu...) when TMDB has one.
    Accepts a v3 API key or a v4 read-access token."""
    key = _tmdb_key()
    if not key: return None
    code = LANG_CODE.get(lang, "")
    ck = (title.lower(), year, bool(series), code)
    hit = _poster_cache.get(ck)
    if hit and time.time() - hit[0] < 21600: return hit[1]
    import httpx
    headers = {"Authorization": f"Bearer {key}"} if key.startswith("eyJ") else {}
    norm = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    kind = "tv" if series else "movie"
    data = None
    try:
        async with httpx.AsyncClient(timeout=12) as c:
            path = rid = None
            for y in ([year, ""] if year else [""]):
                params = {"query": title, "include_adult": "false", "language": "en-US"}
                if not headers: params["api_key"] = key
                if y: params["first_air_date_year" if series else "year"] = y
                r = await c.get("https://api.themoviedb.org/3/search/" + kind, params=params, headers=headers)
                res = [x for x in r.json().get("results", []) if x.get("poster_path")]
                if res:
                    best = next((x for x in res[:5] if norm(x.get("name") or x.get("title")) == norm(title) or norm(x.get("original_name") or x.get("original_title")) == norm(title)), res[0])
                    path, rid = best["poster_path"], best.get("id"); break
            if path and code and rid:                       # a poster with the title in that language, if there is one
                try:
                    ip = {"include_image_language": f"{code},en,null"}
                    if not headers: ip["api_key"] = key
                    ri = await c.get(f"https://api.themoviedb.org/3/{kind}/{rid}/images", params=ip, headers=headers)
                    mine = [x for x in ri.json().get("posters", []) if x.get("iso_639_1") == code and x.get("file_path")]
                    if mine: path = max(mine, key=lambda x: x.get("vote_average") or 0)["file_path"]
                except Exception as e:
                    log.warning("TMDB language poster lookup failed: %s", e)
            if path:
                img = await c.get("https://image.tmdb.org/t/p/w500" + path)
                if img.status_code == 200: data = img.content
    except Exception as e:
        log.warning("TMDB lookup failed: %s", e)
        return None                       # not cached, so it is retried next time
    if len(_poster_cache) > 200: _poster_cache.clear()
    _poster_cache[ck] = (time.time(), data)
    return data


# ───────────────────────────── receiving files in the target channel ─────────────────────────────
_sent = {}      # (owner, title key) -> {"files": [...], "msgs": [(channel id, message id)], "t": time}


def _append_window(series=False):
    name, default = ("POST_SERIES_WINDOW", 2592000.0) if series else ("POST_APPEND_WINDOW", 21600.0)
    try: return float(os.getenv(name, default))
    except ValueError: return default


def _sent_id(key):
    return f"{key[0]}:{key[1]}"


async def _load_sent(key):
    v = _sent.get(key)
    if v: return v
    try:
        d = await _db.db["post_sent"].find_one({"_id": _sent_id(key)})
    except Exception as e:
        log.warning("could not read post memory: %s", e); return None
    if not d: return None
    v = {"files": d["files"], "msgs": [tuple(m) for m in d["msgs"]], "t": d["t"]}
    _sent[key] = v
    return v


async def _save_sent(key, v):
    _sent[key] = v
    try:
        await _db.db["post_sent"].replace_one({"_id": _sent_id(key)}, {"_id": _sent_id(key), "files": v["files"],
                                              "msgs": [list(m) for m in v["msgs"]], "t": v["t"]}, upsert=True)
    except Exception as e:
        log.warning("could not save post memory: %s", e)


def _get_lock():
    global _lock
    if _lock is None: _lock = asyncio.Lock()
    return _lock


async def on_channel_file(app, msg, token, file_name, size_bytes, watch_url, dl_url):
    """Called from bot.py for every file uploaded in a channel the bot is in."""
    owners = await owners_for_target(msg.chat_id)
    if not owners: return
    caption = getattr(msg, "caption", "") or ""
    info = parse_best(file_name, caption)
    fid = _fid(msg)
    if os.getenv("POST_DEBUG"):
        log.warning("POST_DEBUG name=%r caption=%r -> title=%r season=%s ep=%s-%s res=%s src=%r langs=%s",
                    file_name, caption[:120], info["title"], info["season"], info["ep_from"], info["ep_to"], info["res"], info["src"], info["langs"])
    for o in owners:
        c = _norm_cfg(o)
        gl = group_lang(info, c["audio_pref"]) if c["by_lang"] else ""
        key = (o["_id"], info["key"] + (("|" + gl.lower()) if gl else ""))      # one post per movie/season AND language
        b = _buf.setdefault(key, {"files": [], "task": None})
        if any(f["token"] == token or (fid and f.get("fid") == fid) for f in b["files"]): continue
        b["files"].append({**info, "gl": gl, "token": token, "fid": fid, "size": size_bytes, "watch": watch_url, "dl": dl_url})
        if b["task"]: b["task"].cancel()
        b["task"] = asyncio.create_task(_flush_later(app, key, o.get("wait") or _wait_secs()))


async def _flush_later(app, key, wait):
    try:
        await asyncio.sleep(wait)
    except asyncio.CancelledError:
        return
    await _flush(app, key)


async def _shorten(cfg, url):
    if not (cfg.get("short_url") and cfg.get("short_key")): return url
    import settings
    return await settings.shorten_url(cfg["short_url"], cfg["short_key"], url)


async def _flush(app, key):
    b = _buf.pop(key, None)
    if not b or not b["files"]: return
    cfg = await get_cfg(key[0])
    if not cfg["enabled"] or not cfg["post_channels"]: return
    new = [{**f, "url": await _shorten(cfg, f["watch"] if cfg["link_mode"] == "page" else f["dl"])} for f in b["files"]]
    async with _get_lock():
        prior = await _load_sent(key)
        if prior and prior["msgs"] and time.time() - prior["t"] < _append_window(any(f.get("series") for f in new)):
            if await _append(app, cfg, prior, new):                 # late file: add it to the existing post
                await _save_sent(key, prior); return
        await _post_new(app, cfg, key, new)


async def _append(app, cfg, prior, new):
    have = {f["token"] for f in prior["files"]}
    have_fid = {f.get("fid") for f in prior["files"] if f.get("fid")}
    fresh = [f for f in new if f["token"] not in have and not (f.get("fid") and f["fid"] in have_fid)]
    if not fresh: return True                                         # nothing new (the same file again): leave the post alone
    files = prior["files"] + fresh
    text = build_post(cfg, files)
    if len(text) > 4000: return False                                 # too long to edit: start a new post
    send = lambda cid: app.bot.send_message(cid, text, parse_mode="HTML", disable_web_page_preview=True)
    for i, (cid, mid, kind) in enumerate(prior["msgs"]):
        try:
            if kind == "photo" and _cap_len(text) <= CAPTION_LIMIT:
                await app.bot.edit_message_caption(chat_id=cid, message_id=mid, caption=text, parse_mode="HTML")
            elif kind == "photo":
                # no longer fits in a caption: keep the poster, move the post into its own message under it
                await app.bot.edit_message_caption(chat_id=cid, message_id=mid, caption="")
                m = await send(cid)
                prior["msgs"][i] = (cid, m.message_id, "text")
            else:
                await app.bot.edit_message_text(text, chat_id=cid, message_id=mid, parse_mode="HTML", disable_web_page_preview=True)
        except Exception as e:
            if "not modified" in str(e).lower(): continue
            log.warning("edit in %s failed (%s), posting again", cid, e)
            try:
                m = await send(cid)
                prior["msgs"][i] = (cid, m.message_id, "text")
            except Exception as e2:
                log.warning("repost in %s failed: %s", cid, e2)
    prior["files"], prior["t"] = files, time.time()
    return True


async def _post_new(app, cfg, key, files):
    uid = key[0]
    parts = split_message(build_post(cfg, files))
    first = files[0]
    kw = {}
    if first.get("series"): kw["series"] = True
    if first.get("gl"): kw["lang"] = first["gl"]
    poster = await find_poster(first["title"], first["year"], **kw) if cfg.get("poster") else None
    one_message = bool(poster) and len(parts) == 1 and _cap_len(parts[0]) <= CAPTION_LIMIT
    failed, msgs = [], []
    for n, ch in enumerate(cfg["post_channels"]):
        if n: await asyncio.sleep(1.0)                                # gentle pace between channels
        try:
            done = False
            if poster:
                try:
                    if one_message:     # poster on top, post as its caption: a single message
                        pm = await app.bot.send_photo(ch["id"], photo=poster, caption=parts[0], parse_mode="HTML")
                        msgs.append((ch["id"], pm.message_id, "photo")); done = True
                    else:               # too long for a caption: poster first, post under it
                        pm = await app.bot.send_photo(ch["id"], photo=poster)
                    if isinstance(poster, (bytes, bytearray)): poster = pm.photo[-1].file_id   # reuse for the other channels
                except Exception as e:
                    log.warning("poster to %s failed: %s", ch["id"], e)
            if not done:
                last = None
                for p in parts:
                    last = await app.bot.send_message(ch["id"], p, parse_mode="HTML", disable_web_page_preview=True)
                if len(parts) == 1 and last is not None:
                    msgs.append((ch["id"], last.message_id, "text"))
            if cfg["sticker"]:
                await app.bot.send_sticker(ch["id"], cfg["sticker"])
        except Exception as e:
            failed.append(f"{ch.get('title', ch['id'])}: {str(e)[:80]}")
            log.warning("post to %s failed: %s", ch["id"], e)
    now = time.time()
    for k in [k for k, v in _sent.items() if now - v["t"] > _append_window(True)]: _sent.pop(k, None)
    if msgs: await _save_sent(key, {"files": files, "msgs": msgs, "t": now})
    if failed:
        try: await app.bot.send_message(uid, "⚠️ Could not post to:\n" + "\n".join(failed) + "\n\nMake sure I'm an admin there with permission to post.")
        except Exception: pass


# ───────────────────────────── menu ─────────────────────────────
def _btn(text, data):
    from telegram import InlineKeyboardButton
    return InlineKeyboardButton(text, callback_data=data)

def _kbd(rows):
    from telegram import InlineKeyboardMarkup
    return InlineKeyboardMarkup(rows)

def _menu(cfg):
    e = html.escape
    chans = "\n".join(f"  ✅ {e(c.get('title') or '?')} {c['id']}" for c in cfg["post_channels"]) or "  (none)"
    font = "Default (title bold only)" if not (cfg["bold"] or cfg["italic"]) else " + ".join(
        n for n, on in (("Bold", cfg["bold"]), ("Italic", cfg["italic"])) if on)
    val = lambda s: e(s) if s else "Not set"
    text = ("⚙️ <b>Post Settings</b>\n\n"
            f"<b>Status:</b> {'Enabled ✅' if cfg['enabled'] else 'Disabled ❌'}\n<b>Channels:</b>\n{chans}\n"
            f"<b>Target:</b> {e(cfg['target_title']) + ' ' + str(cfg['target']) if cfg['target'] else 'Not set'}\n"
            f"<b>Prefix:</b> {val(cfg['prefix'])}\n<b>Upper Tags:</b> {val(cfg['upper'])}\n<b>Lower Tags:</b> {val(cfg['lower'])}\n"
            f"<b>Font:</b> {font}\n<b>Multi Audio:</b> {(cfg['audio_pref'] + ' + Multi') if cfg['audio_pref'] else 'Off'}\n<b>Sticker:</b> {'Set' if cfg['sticker'] else 'Not set'}\n"
            f"<b>Shortener:</b> {e(cfg['short_url']) if cfg['short_url'] else 'Not set'}\n"
            f"<b>Link:</b> {'Watch page' if cfg['link_mode'] == 'page' else 'Direct download'}\n"
            f"<b>Post per language:</b> {'ON ✅' if cfg['by_lang'] else 'OFF ❌'}\n"
            f"<b>Poster (TMDB):</b> {'ON ✅' if cfg['poster'] else 'OFF ❌'}\n"
            f"<b>Wait for more files:</b> {cfg['wait'] or int(_wait_secs())}s\n\n"
            "Post Channel = where the post is sent.\nTarget Channel = the channel where you upload files "
            "(bot must be admin in both).\nPosting stays disabled until you enable it.")
    tick = lambda on: "✅" if on else "❌"
    rows = [
        [_btn(f"Post: {'✅ ENABLED' if cfg['enabled'] else '❌ DISABLED'}", "post:toggle")],
        [_btn(f"📢 Post Channels ({len(cfg['post_channels'])})", "post:chans")],
        [_btn(f"🎯 Target Channel: {'✅ Set' if cfg['target'] else '❌ Not set'}", "post:target")],
        [_btn("📝 Prefix", "post:ask:prefix"), _btn("⚡ Upper Tags", "post:ask:upper")],
        [_btn("📌 Lower Tags", "post:ask:lower")],
        [_btn(f"🅱 Bold: {tick(cfg['bold'])}", "post:bold"), _btn(f"𝙄 Italic: {tick(cfg['italic'])}", "post:italic")],
        [_btn(f"🌐 Multi Audio: {(cfg['audio_pref'] + ' + Multi') if cfg['audio_pref'] else '❌ Off'}", "post:audmenu")],
        [_btn(f"🎭 Sticker: {'✅ Set' if cfg['sticker'] else '❌ Not set'}", "post:ask:sticker")],
        [_btn(f"🔗 Shortener: {'✅ ' + cfg['short_url'] if cfg['short_url'] else '❌ Not set'}", "post:ask:short_url")],
        [_btn(f"📎 Link: {'Watch page' if cfg['link_mode'] == 'page' else 'Direct download'}", "post:link")],
        [_btn(f"🗂 Post per language: {'✅ ON' if cfg['by_lang'] else '❌ OFF'}", "post:bylang")],
        [_btn(f"🖼 Poster: {'✅ ON' if cfg['poster'] else '❌ OFF'}", "post:poster"), _btn(f"⏱ Wait: {cfg['wait'] or int(_wait_secs())}s", "post:wait")],
        [_btn("👁 Sample Post", "post:sample"), _btn("🗑 Delete Settings", "post:del")],
        [_btn("🔄 Refresh", "post:refresh"), _btn("⬅️ Back", "set:back")],
    ]
    return text, _kbd(rows)

def _audio_menu(cfg):
    cur = cfg["audio_pref"]
    text = ("🌐 <b>Multi Audio</b>\n\n"
            "When a file has <b>3 or more audios</b> and one of them is the language you pick, the post shows "
            "<b>&lt;Language&gt; + Multi</b> instead of the full list.\n"
            "Example: Hindi, Tamil, Telugu, Kannada → <b>Tamil + Multi</b> / <b>Hindi + Multi</b>\n"
            "Files with only 1-2 audios always show the normal list.\n\n"
            f"<b>Current:</b> {cur + ' + Multi' if cur else 'Off (show all audios)'}")
    rows, pair = [], []
    for lang in AUDIO_LANGS:
        pair.append(_btn(("✅ " if lang == cur else "") + f"{lang} + Multi", f"post:aud:{lang}"))
        if len(pair) == 2: rows.append(pair); pair = []
    rows.append([_btn(("✅" if not cur else "🚫") + " Off (show all audios)", "post:aud:off")])
    rows.append([_btn("⬅️ Back", "post:menu")])
    return text, _kbd(rows)


async def _edit(q, text, kb):
    try:
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        try: await q.edit_message_caption(caption=text, parse_mode="HTML", reply_markup=kb)
        except Exception: pass

async def _show(q, uid):
    text, kb = _menu(await get_cfg(uid))
    await _edit(q, text, kb)

_PROMPTS = {
    "prefix": "📝 Send the <b>prefix</b> line (for example your channel @username).",
    "upper": "⚡ Send the <b>upper tags</b> (for example <code>#FastDownload ⚡</code>).",
    "lower": "📌 Send the <b>lower tags</b> (for example <code>#Note: Use Chrome or 1DM</code>).",
    "sticker": "🎭 Send me the <b>sticker</b> to post after every post.",
    "short_url": "🔗 Send your shortener <b>domain</b> (for example <code>example.com</code>). Then I'll ask for the API key.",
}

async def on_callback(update, ctx):
    q = update.callback_query; uid = q.from_user.id
    parts = q.data.split(":"); act = parts[1] if len(parts) > 1 else "menu"; arg = parts[2] if len(parts) > 2 else ""
    if not allowed(uid):
        await q.answer("Post Settings is for admins only.", show_alert=True); return
    cfg = await get_cfg(uid)
    if act in ("menu", "refresh", "cancel"):
        _wait.pop(uid, None); await q.answer(); return await _show(q, uid)
    if act == "toggle":
        if not cfg["enabled"] and not (cfg["post_channels"] and cfg["target"]):
            await q.answer("Add a post channel and a target channel first.", show_alert=True); return
        cfg["enabled"] = not cfg["enabled"]
    elif act in ("bold", "italic"): cfg[act] = not cfg[act]
    elif act == "audmenu":
        await q.answer(); return await _edit(q, *_audio_menu(cfg))
    elif act == "aud":
        if arg != "off" and arg not in AUDIO_LANGS: await q.answer(); return
        cfg["audio_pref"] = "" if arg == "off" else arg
        await save_cfg(uid, cfg); await q.answer("Saved"); return await _edit(q, *_audio_menu(cfg))
    elif act == "link": cfg["link_mode"] = "direct" if cfg["link_mode"] == "page" else "page"
    elif act == "bylang": cfg["by_lang"] = not cfg["by_lang"]
    elif act == "poster":
        if not cfg["poster"] and not _tmdb_key():
            await q.answer("TMDB_API_KEY is not set on the server (.env).", show_alert=True); return
        cfg["poster"] = not cfg["poster"]
    elif act == "wait":
        cur = int(cfg["wait"] or _wait_secs()); opts = [30, 60, 120, 180, 300]
        cfg["wait"] = next((o for o in opts if o > cur), opts[0])
    elif act == "chans":
        await q.answer()
        rows = [[_btn(f"🗑 Remove {c.get('title') or c['id']}", f"post:rmch:{c['id']}")] for c in cfg["post_channels"]]
        rows += [[_btn("➕ Add channel", "post:addch")], [_btn("⬅️ Back", "post:menu")]]
        return await _edit(q, "📢 <b>Post Channels</b>\nPosts are sent to these channels.", _kbd(rows))
    elif act == "rmch":
        cfg["post_channels"] = [c for c in cfg["post_channels"] if str(c["id"]) != arg]
        if not cfg["post_channels"]: cfg["enabled"] = False
        await save_cfg(uid, cfg); await q.answer("Removed"); return await _show(q, uid)
    elif act in ("addch", "target"):
        if act == "target" and cfg["target"] and arg != "change":
            await q.answer()
            return await _edit(q, f"🎯 Target: <b>{html.escape(cfg['target_title'])}</b>", _kbd([
                [_btn("🔄 Change", "post:target:change"), _btn("🗑 Remove", "post:cleartarget")], [_btn("⬅️ Back", "post:menu")]]))
        _wait[uid] = act; await q.answer()
        what = "the <b>post channel</b>" if act == "addch" else "your <b>upload (target) channel</b>"
        return await _edit(q, f"↪️ Forward any message from {what} to me.\nI must be an admin there, and so must you.",
                           _kbd([[_btn("❌ Cancel", "post:cancel")]]))
    elif act == "cleartarget":
        cfg["target"], cfg["target_title"], cfg["enabled"] = 0, "", False
    elif act == "ask":
        if arg == "short_url" and cfg["short_url"]:
            await q.answer()
            return await _edit(q, f"🔗 Shortener: <b>{html.escape(cfg['short_url'])}</b>", _kbd([
                [_btn("🔄 Change", "post:ask:short_new"), _btn("🗑 Remove", f"post:clear:short")], [_btn("⬅️ Back", "post:menu")]]))
        field = "short_url" if arg == "short_new" else arg
        _wait[uid] = field; await q.answer()
        rows = [[_btn("❌ Cancel", "post:cancel")]]
        if field in ("prefix", "upper", "lower", "sticker") and cfg.get(field):
            rows.insert(0, [_btn("🗑 Remove current", f"post:clear:{field}")])
        return await _edit(q, _PROMPTS[field], _kbd(rows))
    elif act == "clear":
        if arg == "short": cfg["short_url"] = cfg["short_key"] = ""
        elif arg in DEFAULTS: cfg[arg] = DEFAULTS[arg]
        _wait.pop(uid, None)
    elif act == "sample":
        await q.answer()
        await q.message.reply_text(build_post(cfg, SAMPLE_FILES), parse_mode="HTML", disable_web_page_preview=True)
        await q.message.reply_text("☝️ <i>This is a sample of how your post will look with your current settings.</i>", parse_mode="HTML")
        return
    elif act == "del":
        await q.answer()
        return await _edit(q, "⚠️ Delete <b>all</b> your Post Settings?", _kbd([[_btn("✅ Yes, delete", "post:delyes"), _btn("❌ No", "post:menu")]]))
    elif act == "delyes":
        await del_cfg(uid); _wait.pop(uid, None); await q.answer("Deleted"); return await _show(q, uid)
    else:
        await q.answer(); return
    await save_cfg(uid, cfg); await q.answer(); await _show(q, uid)


# ───────────────────────────── typed / forwarded / sticker input ─────────────────────────────
async def _done(update, text):
    await update.message.reply_text(text, reply_markup=_kbd([[_btn("⚙️ Back to Post Settings", "post:menu")]]))

async def _check_channel(ctx, uid, chat):
    try:
        me = await ctx.bot.get_chat_member(chat.id, ctx.bot.id)
        if me.status not in ("administrator", "creator"): return "I'm not an admin in that channel."
        if not _is_admin(uid):
            u = await ctx.bot.get_chat_member(chat.id, uid)
            if u.status not in ("administrator", "creator"): return "You must be an admin of that channel."
    except Exception as e:
        return f"I can't see that channel ({str(e)[:60]})."
    return ""

async def on_text(update, ctx):
    from telegram.ext import ApplicationHandlerStop
    uid = update.effective_user.id; st = _wait.get(uid); text = update.message.text.strip()
    if st == "short_url":
        _wait[uid] = "short_key:" + re.sub(r"^https?://|/.*$", "", text)
        await update.message.reply_text("Now send the API key for that shortener.")
        raise ApplicationHandlerStop
    cfg = await get_cfg(uid)
    if st and st.startswith("short_key:"):
        cfg["short_url"], cfg["short_key"] = st.split(":", 1)[1], text[:200]
    elif st in ("prefix", "upper", "lower"):
        cfg[st] = text[:300]
    else:
        return
    await save_cfg(uid, cfg); _wait.pop(uid, None)
    await _done(update, "✅ Saved.")
    raise ApplicationHandlerStop

async def on_forward(update, ctx):
    from telegram.ext import ApplicationHandlerStop
    uid = update.effective_user.id; msg = update.message; st = _wait.get(uid)
    chat = None
    if getattr(msg, "forward_origin", None) and hasattr(msg.forward_origin, "chat"): chat = msg.forward_origin.chat
    elif getattr(msg, "forward_from_chat", None): chat = msg.forward_from_chat
    if not chat or getattr(chat, "type", "channel") != "channel":
        await msg.reply_text("❌ That isn't a message forwarded from a channel."); raise ApplicationHandlerStop
    problem = await _check_channel(ctx, uid, chat)
    if problem:
        await msg.reply_text("❌ " + problem); raise ApplicationHandlerStop
    cfg = await get_cfg(uid)
    if st == "addch":
        if not any(c["id"] == chat.id for c in cfg["post_channels"]):
            if len(cfg["post_channels"]) >= 10:
                await msg.reply_text("❌ You can add up to 10 post channels."); raise ApplicationHandlerStop
            cfg["post_channels"].append({"id": chat.id, "title": chat.title or str(chat.id)})
    else:
        cfg["target"], cfg["target_title"] = chat.id, chat.title or str(chat.id)
    await save_cfg(uid, cfg); _wait.pop(uid, None)
    await _done(update, f"✅ {html.escape(chat.title or '')} saved.")
    raise ApplicationHandlerStop

async def on_sticker(update, ctx):
    from telegram.ext import ApplicationHandlerStop
    uid = update.effective_user.id
    cfg = await get_cfg(uid); cfg["sticker"] = update.message.sticker.file_id
    await save_cfg(uid, cfg); _wait.pop(uid, None)
    await _done(update, "✅ Sticker saved.")
    raise ApplicationHandlerStop


def register(app, is_admin):
    global _is_admin
    _is_admin = is_admin
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters

    class _W(filters.MessageFilter):
        def __init__(self, test): super().__init__(); self.test = test
        def filter(self, message):
            uid = message.from_user.id if message.from_user else None
            return uid in _wait and self.test(_wait[uid])

    priv = filters.ChatType.PRIVATE
    app.add_handler(CallbackQueryHandler(on_callback, pattern=r"^post:"))
    # group -1 runs before the normal handlers, so a forwarded post or sticker meant for the menu
    # is not also treated as an upload
    app.add_handler(MessageHandler(priv & filters.TEXT & ~filters.COMMAND &
                                   _W(lambda s: s in ("prefix", "upper", "lower", "short_url") or s.startswith("short_key:")), on_text), group=-1)
    app.add_handler(MessageHandler(priv & filters.FORWARDED & _W(lambda s: s in ("addch", "target")), on_forward), group=-1)
    app.add_handler(MessageHandler(priv & filters.Sticker.ALL & _W(lambda s: s == "sticker"), on_sticker), group=-1)
