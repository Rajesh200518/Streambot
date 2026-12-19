"""
Counts each visitor once per hour per file, and ignores link-preview bots
(Telegram, WhatsApp, Facebook, Slack, Discord, crawlers, curl...).
The memory resets on restart, which only means a visitor can be counted again.
"""
import time

TTL = 3600
_seen = {}
_SKIP = ("bot", "spider", "crawl", "preview", "facebookexternalhit", "whatsapp", "curl",
         "wget", "python-requests", "aiohttp", "httpx", "go-http-client", "java/", "slurp")


def should_count(request, key):
    ua = (request.headers.get("user-agent") or "").lower()
    if not ua or any(w in ua for w in _SKIP):
        return False
    ip = (request.headers.get("cf-connecting-ip")
          or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
          or (request.client.host if request.client else ""))
    k = (key, ip, ua[:80])
    now = time.time()
    if now - _seen.get(k, 0) < TTL:
        return False
    _seen[k] = now
    if len(_seen) > 20000:                         # keep memory small
        for old in [x for x, t in _seen.items() if now - t > TTL]:
            _seen.pop(old, None)
    return True
  
