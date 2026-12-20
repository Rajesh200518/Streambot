"""
Animated watch-page template for StreamBot.
Uses the colours from themes.py (THEME env var), so every theme still works.
"""
import html
import themes as _themes


def _on_color(hex_color: str) -> str:
    """Pick black or white text for readable contrast on the accent colour."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#1a1200" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


def render_watch_page(*, meta, token, hash, base_url, size_text, channel_link,
                      disclaimer, brand, theme_name, bot_link="", intro_video="", intro_on=True):
    name = meta["file_name"]
    mime = meta["mime_type"]
    kind = "video" if mime.startswith("video") else "audio" if mime.startswith("audio") else "file"
    stream_url = f"{base_url}/stream/{token}?hash={hash}"
    dl_url = f"{base_url}/download/{token}?hash={hash}"

    theme = _themes.THEMES.get(theme_name, _themes.THEMES["dark_gold"])
    esc = lambda s: html.escape(str(s), quote=True)

    if kind == "video":
        player = f'<video id="player" playsinline preload="metadata" src="{esc(stream_url)}"></video>'
    elif kind == "audio":
        player = (f'<div class="art"><svg viewBox="0 0 24 24"><path d="M9 18V5l12-2v13"/>'
                  f'<circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg></div>'
                  f'<audio id="player" preload="metadata" src="{esc(stream_url)}"></audio>')
    else:
        player = ('<div class="art"><svg viewBox="0 0 24 24"><path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z"/>'
                  '<path d="M14 3v5h5"/></svg></div>')

    badge = '<span class="badge">4GB+</span>' if meta["file_size"] > 2 * 1024 ** 3 else ""
    kind_label = {"video": "Video", "audio": "Audio", "file": "File"}[kind]
    disc = (f'<details><summary>DMCA disclaimer</summary><p>{esc(disclaimer)}</p></details>'
            if disclaimer.strip() else "")

    bot = (f'<a class="botbtn" href="{esc(bot_link)}" target="_blank" rel="noopener">'
           '<svg class="i" viewBox="0 0 24 24"><path d="M21 3L3 10.5l6 2.5 2.5 6L21 3z"/><path d="M9 13l5-4"/></svg>Bot</a>'
           if bot_link.strip() else "")

    intro = (f'<video class="rvid" src="{esc(intro_video)}" muted playsinline autoplay preload="auto"></video>'
             if (intro_on and intro_video.strip()) else "")

    page = TEMPLATE.replace("__REVEAL__", REVEAL)
    for key, val in {
        "__THEME_CSS__": _themes.get_css_vars(theme_name),
        "__ON_ACCENT__": _on_color(theme["--accent"]),
        "__NAME__": esc(name),
        "__SIZE__": esc(size_text),
        "__VIEWS__": esc(meta.get("views", 0)),
        "__KIND__": kind,
        "__KIND_LABEL__": kind_label,
        "__BADGE__": badge,
        "__PLAYER__": player,
        "__STREAM__": esc(stream_url),
        "__DL__": esc(dl_url),
        "__BYTES__": esc(meta["file_size"]),
        "__CHANNEL__": esc(channel_link),
        "__B1__": esc(brand[0]),
        "__B2__": esc(brand[1]),
        "__TAG__": esc(brand[2]),
        "__DISC__": disc,
        "__INTRO__": intro,
        "__REVEAL_CLASS__": "reveal vid" if intro else "reveal",
        "__TOKEN__": esc(token),
        "__HASH__": esc(hash),
        "__BOT__": bot,
    }.items():
        page = page.replace(key, val)
    return page


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>__NAME__ — __B1__ __B2__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Manrope:wght@400;600;700&display=swap" rel="stylesheet">
<style>
__THEME_CSS__
:root{--on:__ON_ACCENT__;--warn:#ff9f43}
*,*::before,*::after{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:400 15px/1.5 Manrope,system-ui,sans-serif;min-height:100vh;overflow-x:hidden;-webkit-tap-highlight-color:transparent;padding:env(safe-area-inset-top,0) 0 env(safe-area-inset-bottom,0)}
.brand b,.sec{font-family:Cinzel,Georgia,serif;letter-spacing:.03em}
h1{font-family:Manrope,system-ui,sans-serif;font-weight:800}
.aurora{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;opacity:.5;transition:opacity .8s}
body.playing .aurora{opacity:1}
.blob{position:absolute;width:70vmax;height:70vmax;border-radius:50%;filter:blur(90px);opacity:.3}
.b1{background:var(--accent);top:-30vmax;left:-25vmax;animation:d1 22s ease-in-out infinite alternate}
.b2{background:var(--accent2);bottom:-38vmax;right:-30vmax;opacity:.25;animation:d2 26s ease-in-out infinite alternate}
@keyframes d1{to{transform:translate(18vmax,14vmax) scale(1.15)}}
@keyframes d2{to{transform:translate(-16vmax,-12vmax) scale(1.2)}}
.wrap{position:relative;z-index:1;max-width:620px;margin:0 auto;padding:16px 16px 36px}
header{display:flex;align-items:center;gap:12px;padding:6px 2px 18px}
.logo{width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,var(--accent),var(--accent2));display:grid;place-items:center;color:var(--on);box-shadow:0 6px 22px color-mix(in srgb,var(--accent) 45%,transparent)}
.logo svg{width:18px;height:18px;margin-left:2px;fill:currentColor}
.brand b{display:block;font-size:20px;line-height:1.1}
.brand b em{font-style:normal;color:var(--accent)}
.brand span{font-size:13px;color:var(--muted)}
.live{display:flex;align-items:center;gap:7px;font-size:13px;font-weight:700;color:var(--text);white-space:nowrap;margin-right:auto}
.dot{width:8px;height:8px;border-radius:50%;background:var(--green);position:relative;flex:none}
.dot::after{content:"";position:absolute;inset:0;border-radius:50%;background:inherit;animation:ping 1.8s ease-out infinite}
@keyframes ping{to{transform:scale(3.2);opacity:0}}
.live.err .dot{background:var(--warn)}
@property --a{syntax:"<angle>";initial-value:0deg;inherits:false}
@keyframes spin{to{--a:360deg}}
@keyframes rise{from{opacity:0;transform:translateY(24px) scale(.97)}to{opacity:1;transform:none}}
.stage{position:relative;border-radius:22px;padding:2px;background:conic-gradient(from var(--a,0deg),var(--accent),var(--accent2) 40%,var(--accent) 62%,var(--text) 80%,var(--accent));animation:spin 7s linear infinite paused,rise .7s cubic-bezier(.2,.8,.2,1) both;box-shadow:0 20px 60px -20px color-mix(in srgb,var(--accent) 60%,transparent)}
body.playing .stage{animation-play-state:running,running}
.screen{position:relative;border-radius:20px;overflow:hidden;background:#000;min-height:150px}
body[data-kind=video] .screen{aspect-ratio:16/9}
video{width:100%;height:100%;display:block;object-fit:contain;background:#000}
audio{width:calc(100% - 28px);margin:0 14px 16px;display:block}
.art{display:grid;place-items:center;padding:34px 0 18px;color:var(--accent)}
.art svg{width:64px;height:64px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.big{position:absolute;inset:0;display:grid;place-items:center;border:0;background:linear-gradient(transparent 55%,rgba(0,0,0,.3));cursor:pointer;transition:opacity .35s}
.big i{width:68px;height:68px;border-radius:50%;background:rgba(0,0,0,.5);box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.22);backdrop-filter:blur(4px);display:grid;place-items:center;transition:transform .2s,opacity .5s}
.big:active i{transform:scale(.9)}
.big svg{width:24px;height:24px;margin-left:4px;fill:#fff}
body.playing .big{opacity:0;pointer-events:none}
body[data-kind=audio] .big,body[data-kind=file] .big{display:none}
.buffer{position:absolute;left:0;bottom:0;height:3px;width:0;background:var(--accent);transition:width .4s}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px}
.stats div{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:10px 12px}
.stats small{display:block;color:var(--muted);font-size:12px}
.stats b{font-size:15px;font-variant-numeric:tabular-nums}
.card{margin-top:14px;background:var(--card);border:1px solid var(--border);border-radius:22px;padding:18px}
h1{font-size:21px;line-height:1.25;margin:0 0 12px;word-break:break-word;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.badge{background:var(--green);color:#fff;font:700 11px Manrope;padding:3px 9px;border-radius:99px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.chip{display:flex;align-items:center;gap:6px;font-size:13px;font-weight:600;color:var(--muted);padding:6px 11px;border-radius:99px;border:1px solid var(--border);background:var(--surface)}
.chip b{color:var(--text)}
svg.i{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.btn{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center;gap:9px;width:100%;border:0;border-radius:16px;padding:15px;font:700 15px Manrope,sans-serif;color:var(--text);background:transparent;cursor:pointer;text-decoration:none;transition:transform .15s;user-select:none}
.btn:active{transform:scale(.97)}
.btn:focus-visible,.big:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.primary{background:linear-gradient(120deg,var(--accent),var(--accent2) 50%,var(--accent));background-size:200% 100%;color:var(--on);font-size:16px;box-shadow:0 10px 28px -10px var(--accent);animation:sheen 4s ease-in-out infinite}
@keyframes sheen{50%{background-position:100% 0}}
.ghost{border:1px solid var(--border);margin-top:10px}
.ghost.done{border-color:var(--green);color:var(--green)}
.ok{display:none}.done .ok{display:block;animation:pop .4s cubic-bezier(.3,1.6,.5,1)}.done .lk{display:none}
@keyframes pop{from{transform:scale(0) rotate(-40deg)}}
.ripple{position:absolute;border-radius:50%;background:rgba(255,255,255,.4);transform:scale(0);animation:rip .6s ease-out forwards;pointer-events:none}
@keyframes rip{to{transform:scale(4);opacity:0}}
.apps-label{margin:18px 2px 8px;font-size:13px;color:var(--muted);font-weight:600}
.apps{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.vlc{background:#ff8a1f;color:#2a1300}.mx{background:#2f7bff;color:#fff}
body:not([data-kind=video]) .apps-box{display:none}
.help{display:grid;grid-template-rows:0fr;transition:grid-template-rows .5s cubic-bezier(.2,.8,.2,1),margin .5s}
.help.show{grid-template-rows:1fr;margin-top:16px}
.help>div{overflow:hidden}
.help p{margin:0;padding:14px 16px;border-radius:18px;border:1px solid var(--warn);background:color-mix(in srgb,var(--warn) 12%,transparent);font-size:14px}
.help b{color:var(--warn)}
details{margin-top:12px;background:var(--card);border:1px solid var(--border);border-radius:18px;padding:0 16px}
summary{list-style:none;cursor:pointer;padding:15px 0;font-weight:700;display:flex;justify-content:space-between;align-items:center}
summary::-webkit-details-marker{display:none}
summary::after{content:"";width:9px;height:9px;border-right:2px solid var(--muted);border-bottom:2px solid var(--muted);transform:rotate(45deg);transition:transform .3s}
details[open] summary::after{transform:rotate(-135deg)}
details p{margin:0 0 16px;color:var(--muted);font-size:14px;white-space:pre-line}
footer{text-align:center;margin-top:26px;color:var(--muted);font-size:13px}
footer b{color:var(--accent)}
.eq{display:none;gap:2px;align-items:flex-end;height:14px}
body.playing .eq{display:flex}
.eq i{width:3px;background:var(--accent);border-radius:2px;animation:eq 1s ease-in-out infinite}
.eq i:nth-child(2){animation-delay:.2s}.eq i:nth-child(3){animation-delay:.4s}
@keyframes eq{0%,100%{height:3px}50%{height:14px}}

.botbtn{margin-left:auto;display:flex;align-items:center;gap:7px;padding:8px 14px;border-radius:99px;background:var(--surface);border:1px solid var(--border);color:var(--text);font:700 13px Manrope;text-decoration:none;transition:border-color .2s,transform .15s}
.botbtn:active{transform:scale(.95);border-color:var(--accent)}
.botbtn svg{color:var(--accent)}
.spin{position:absolute;inset:0;display:none;place-items:center;pointer-events:none;z-index:2}
.spin.on{display:grid}
.spin::before{content:"";width:44px;height:44px;border-radius:50%;border:3px solid rgba(255,255,255,.2);border-top-color:var(--accent);animation:sp .8s linear infinite}
@keyframes sp{to{transform:rotate(1turn)}}
.sec{font-size:15px;color:var(--accent);margin:20px 2px 10px;display:flex;align-items:center;gap:8px}
.pl{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.pl a{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:7px;min-height:78px;padding:10px 4px;border-radius:14px;background:var(--surface);border:1px solid var(--border);color:var(--text);text-decoration:none;font-size:11.5px;font-weight:700;text-align:center;line-height:1.2;transition:transform .15s,border-color .2s}
.pl a:active{transform:scale(.93);border-color:var(--accent)}
.pl i{width:30px;height:30px;border-radius:50%;display:grid;place-items:center}
.pl i svg{width:14px;height:14px;fill:#fff;margin-left:2px}
.pl svg.vlc{width:30px;height:30px}
body[data-kind=file] #chipDur,body[data-kind=file] #chipQ,body[data-kind=audio] #chipQ{display:none}

.subs{position:absolute;left:5%;right:5%;bottom:var(--sb,8%);z-index:3;text-align:center;pointer-events:none;color:#fff;font:600 16px/1.35 Manrope,system-ui,sans-serif;text-shadow:0 1px 2px #000,0 0 6px rgba(0,0,0,.95),0 0 14px rgba(0,0,0,.7);transition:bottom .25s}
.subs div{margin-top:2px;white-space:pre-line}
.subs i,.subs em{font-style:normal}
.poster{position:absolute;inset:0;display:grid;place-items:center;background:radial-gradient(120% 90% at 50% 30%,color-mix(in srgb,var(--accent) 28%,#0a0806),#050403 75%);transition:opacity .45s}
.poster .wm,.poster>b{transition:opacity .5s}
.reveal{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;background:radial-gradient(90% 80% at 50% 42%,color-mix(in srgb,var(--accent) 34%,#0a0806),#030202 78%);opacity:0;pointer-events:none;transition:opacity .5s}
.screen.intro .reveal{opacity:1}
.screen.intro .poster .wm,.screen.intro .poster>b,.screen.intro .big i{opacity:0}
.rlogo{position:relative;width:84px;height:84px;border-radius:26px}
.rface{position:absolute;inset:0;border-radius:26px;overflow:hidden;background:linear-gradient(135deg,var(--accent),var(--accent2));display:grid;place-items:center}
.rface svg{width:34px;height:34px;fill:#1a1200;margin-left:4px}
.rface::after{content:"";position:absolute;inset:0;background:linear-gradient(105deg,transparent 35%,rgba(255,255,255,.7) 50%,transparent 65%);transform:translateX(-130%)}
.rname{font:700 21px Cinzel,Georgia,serif;letter-spacing:.18em;color:#fff;text-transform:uppercase}
.rname em{font-style:normal;color:var(--accent)}
.rtag{font:600 12px Manrope,sans-serif;letter-spacing:.1em;color:rgba(255,255,255,.75)}
.screen.intro .rlogo{animation:r-logo 1.5s cubic-bezier(.2,.9,.2,1) .25s both,r-glow 2.4s ease-in-out .6s both}
.screen.intro .rface::after{animation:r-sweep 1s ease-in-out 1.25s both}
.screen.intro .rname{animation:r-name 1.2s ease-out 1.5s both}
.screen.intro .rtag{animation:r-tag .8s ease-out 2.6s both}
@keyframes r-logo{0%{opacity:0;transform:scale(.5) rotate(-14deg);filter:blur(8px)}45%{opacity:1;transform:scale(1.1) rotate(0);filter:blur(0)}70%{transform:scale(.97)}100%{opacity:1;transform:scale(1)}}
@keyframes r-glow{0%{box-shadow:0 0 0 0 transparent}50%{box-shadow:0 0 56px 10px color-mix(in srgb,var(--accent) 60%,transparent)}100%{box-shadow:0 0 32px 2px color-mix(in srgb,var(--accent) 35%,transparent)}}
@keyframes r-sweep{to{transform:translateX(130%)}}
@keyframes r-name{from{opacity:0;letter-spacing:.7em}to{opacity:1;letter-spacing:.18em}}
@keyframes r-tag{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.rvid{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;background:#000}
.reveal.vid>:not(video){display:none}
.poster.hide{opacity:0;pointer-events:none}
.poster .wm{width:96px;height:96px;border-radius:30px;background:linear-gradient(135deg,var(--accent),var(--accent2));opacity:.2;display:grid;place-items:center}
.poster .wm svg{width:40px;height:40px;fill:#000;margin-left:4px;opacity:.55}
.poster b{position:absolute;bottom:14px;left:0;right:0;text-align:center;font:700 13px Cinzel,Georgia,serif;letter-spacing:.16em;color:rgba(255,255,255,.7)}
.poster em{font-style:normal;color:var(--accent)}
body:not([data-kind=video]) .poster{display:none}
.skip{position:absolute;top:50%;transform:translateY(-50%);padding:16px 20px;border-radius:99px;background:rgba(0,0,0,.5);backdrop-filter:blur(6px);color:#fff;font:700 15px Manrope,sans-serif;opacity:0;pointer-events:none;z-index:3;transition:opacity .2s;font-variant-numeric:tabular-nums}
.skip.on{opacity:1}.skip.l{left:9%}.skip.r{right:9%}
.screen.show .subs{bottom:max(var(--sb,8%),76px)}
.ctl{position:absolute;left:0;right:0;bottom:0;padding:30px 10px 6px;background:linear-gradient(transparent,rgba(0,0,0,.82));opacity:0;pointer-events:none;transition:opacity .3s;z-index:4}
.screen.show .ctl{opacity:1;pointer-events:auto}
body:not([data-kind=video]) .ctl,body:not([data-kind=video]) .menu{display:none}
.seek{position:relative;height:20px;display:flex;align-items:center;cursor:pointer;touch-action:none;margin:0 6px}
.seek::before{content:"";position:absolute;left:0;right:0;height:4px;border-radius:4px;background:rgba(255,255,255,.22)}
.seek b,.seek i{position:absolute;left:0;height:4px;border-radius:4px;width:0}
.seek b{background:rgba(255,255,255,.35)}
.seek i{background:linear-gradient(90deg,var(--accent2),var(--accent));z-index:1}
.seek i::after{content:"";position:absolute;right:-6px;top:50%;width:13px;height:13px;margin-top:-6.5px;border-radius:50%;background:var(--accent)}
.row{display:flex;align-items:center;gap:2px;color:#fff}
.row button{width:40px;height:40px;border:0;background:transparent;color:inherit;display:grid;place-items:center;border-radius:50%;cursor:pointer}
.row button:active{background:rgba(255,255,255,.18)}
.row svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.ico-play,.ico-pause{fill:currentColor!important;stroke:none!important}
.ico-pause,.ico-vol-off{display:none}
body.playing .ico-play,body.muted .ico-vol{display:none}
body.playing .ico-pause,body.muted .ico-vol-off{display:block}
.time{font:600 12px Manrope;background:rgba(0,0,0,.5);padding:6px 10px;border-radius:99px;font-variant-numeric:tabular-nums;margin-left:2px}
.grow{flex:1}
.rg{display:flex;background:rgba(0,0,0,.5);border-radius:99px;padding:0 3px;backdrop-filter:blur(8px)}
.rg button.on{color:var(--accent)}
.menu{position:absolute;right:8px;top:8px;bottom:70px;width:min(290px,calc(100% - 16px));overflow:auto;background:rgba(10,8,6,.96);border:1px solid var(--border);border-radius:18px;padding:8px;z-index:5;display:none;color:#fff}
.menu.open{display:block;animation:rise .25s both}
.mh{display:flex;align-items:center;gap:6px;padding:6px 6px 10px;border-bottom:1px solid var(--border);margin-bottom:4px;font-size:15px}
.mb{width:32px;height:32px;border:0;background:transparent;color:#fff;display:grid;place-items:center;border-radius:50%;cursor:pointer}
.mb svg,.mi svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.mi{display:flex;justify-content:space-between;align-items:center;width:100%;border:0;background:transparent;color:#fff;font:600 14px Manrope,sans-serif;padding:12px 10px;border-radius:12px;text-align:left;cursor:pointer;gap:10px}
.mi:active{background:rgba(255,255,255,.1)}
.mi.sel{color:var(--accent)}
.mi.note{color:var(--muted);font-size:12.5px;font-weight:600;cursor:default;white-space:normal}
.mi small{color:var(--muted);font:600 13px Manrope}
.mi span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.net{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px;font-size:13px;color:var(--muted);font-weight:600}
.net b{color:var(--text)}
.now{font:700 15px Cinzel,Georgia,serif;color:var(--accent);letter-spacing:.04em}
.nstat{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.bars{display:flex;gap:3px;align-items:flex-end;height:16px}
.bars i{width:5px;border-radius:2px;background:var(--border)}
.bars i:nth-child(1){height:6px}.bars i:nth-child(2){height:9px}.bars i:nth-child(3){height:12px}.bars i:nth-child(4){height:16px}
.bars i.on{background:var(--green)}
body[data-kind=file] .net{display:none}
.views{color:var(--muted);font-size:13px;margin:-4px 0 0}
.strip{display:flex;justify-content:space-around;align-items:center;gap:8px;margin:14px 0 18px;padding:14px 10px;border:1px solid color-mix(in srgb,var(--accent) 45%,var(--border));border-radius:20px;background:var(--surface);font-weight:700;font-variant-numeric:tabular-nums}
.strip>span{display:flex;align-items:center;gap:7px}
.strip svg{color:var(--accent)}
.pill{padding:4px 11px;border-radius:99px;background:color-mix(in srgb,var(--accent) 16%,transparent);color:var(--accent);font-size:13px}
body[data-kind=file] #sDur,body[data-kind=file] #sQ,body[data-kind=audio] #sQ{display:none}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.001s!important;animation-iteration-count:1!important;transition-duration:.001s!important}}
</style>
</head>
<body data-kind="__KIND__" data-stream="__STREAM__" data-bytes="__BYTES__" data-token="__TOKEN__" data-hash="__HASH__">
<div class="aurora"><div class="blob b1"></div><div class="blob b2"></div></div>
<div class="wrap">
  <header>
    <div class="logo"><svg viewBox="0 0 24 24"><path d="M6 4l14 8-14 8z"/></svg></div>
    <div class="brand"><b>__B1__ <em>__B2__</em></b><span>__TAG__</span></div>
    __BOT__
  </header>

  <div class="stage"><div class="screen">
    <div class="spin" id="spin"></div>
    <div class="subs" id="subs"></div>
    <div class="skip" id="skip"></div>
    __PLAYER__
    <div class="poster" id="poster">__REVEAL__<div class="wm"><svg viewBox="0 0 24 24"><path d="M6 4l14 8-14 8z"/></svg></div><b>__B1__ <em>__B2__</em></b></div>
    <button class="big" id="big" aria-label="Play"><i><svg viewBox="0 0 24 24"><path d="M6 4l14 8-14 8z"/></svg></i></button>
    <div class="ctl" id="ctl">
      <div class="seek" id="seek"><b id="seekbuf"></b><i id="seekfill"></i></div>
      <div class="row">
        <button id="pp" aria-label="Play or pause"><svg class="ico-play" viewBox="0 0 24 24"><path d="M7 4l13 8-13 8z"/></svg><svg class="ico-pause" viewBox="0 0 24 24"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg></button>
        <button id="mute" aria-label="Mute"><svg class="ico-vol" viewBox="0 0 24 24"><path d="M11 5L6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 010 7M18.5 5.5a9 9 0 010 13"/></svg><svg class="ico-vol-off" viewBox="0 0 24 24"><path d="M11 5L6 9H3v6h3l5 4z"/><path d="M22 9l-6 6M16 9l6 6"/></svg></button>
        <span class="time"><span id="cur">0:00</span> / <span id="tot">0:00</span></span>
        <span class="grow"></span>
        <span class="rg">
          <button id="cc" aria-label="Subtitles"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M10 10.5a2 2 0 100 3M17 10.5a2 2 0 100 3"/></svg></button>
          <button id="gear" aria-label="Settings"><svg viewBox="0 0 24 24"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg></button>
          <button id="fs" aria-label="Fullscreen"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button>
        </span>
      </div>
    </div>
    <div class="menu" id="menu"></div>
    <input type="file" id="subfile" accept=".srt,.vtt,text/vtt" hidden>
  </div></div>

  <div class="card">
    <div class="net"><span class="now">Now playing</span><span class="live" id="live"><span class="dot"></span><span id="liveText">Ready</span><span class="eq"><i></i><i></i><i></i></span></span><span class="nstat"><span class="bars" id="bars"><i></i><i></i><i></i><i></i></span><b id="netl">Idle</b>
      <span><svg class="i" viewBox="0 0 24 24"><path d="M12 5v14m0 0l-5-5m5 5l5-5"/></svg> <b id="spd">—</b></span><span><b id="lat">— ms</b></span></span></div>
    <h1>__NAME__ __BADGE__</h1>
    <div class="views">__VIEWS__ views</div>
    <div class="strip">
      <span><svg class="i" viewBox="0 0 24 24"><ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg>__SIZE__</span>
      <span id="sDur"><svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><b id="dur">--:--</b></span>
      <span id="sQ"><svg class="i" viewBox="0 0 24 24"><rect x="2" y="6" width="14" height="12" rx="3"/><path d="M16 10l6-3v10l-6-3z"/></svg><span class="pill" id="qual">—</span></span>
    </div>
    <a class="btn primary" href="__DL__" download><svg class="i" viewBox="0 0 24 24"><path d="M12 3v12m0 0l-5-5m5 5l5-5M4 20h16"/></svg>Download file</a>
    <button class="btn ghost" id="copy"><svg class="i lk" viewBox="0 0 24 24"><path d="M10 14a5 5 0 007 0l3-3a5 5 0 00-7-7l-1 1"/><path d="M14 10a5 5 0 00-7 0l-3 3a5 5 0 007 7l1-1"/></svg><svg class="i ok" viewBox="0 0 24 24"><path d="M5 13l4 4L19 7"/></svg><span id="copyText">Copy link</span></button>
    <a class="btn ghost" href="__CHANNEL__" target="_blank" rel="noopener">More from __B1__ __B2__</a>

    <div class="apps-box">
      <div class="sec">Play in another app</div>
      <div class="pl" id="pl"></div>
      <div class="help" id="help"><div><p><b>No sound or picture?</b> This format needs a stronger player. Open it in one of the players above.</p></div></div>
    </div>
  </div>

  __DISC__
  <footer>Powered by <b>__B1__ __B2__</b> · MTProto · 4 GB+ support</footer>
</div>

<script>
const $=id=>document.getElementById(id), B=document.body, S=B.dataset.stream, BYTES=+B.dataset.bytes;
const v=$("player"), live=$("live"), lt=$("liveText");
const setLive=(t,err)=>{lt.textContent=t;live.classList.toggle("err",!!err)};
const help=()=>$("help").classList.add("show");

// external players. Edit the package names to match the apps you want to offer.
// A null package opens Android's "open with" list instead of one specific app.
const PLAYERS=[
  ["VLC","org.videolan.vlc","#ff8a1f"],
  ["MX Player","com.mxtech.videoplayer.ad","#2f7bff"],
  ["S Player",null,"#3b8bff"],
  ["Playit","com.playit.videoplayer","#22c07a"],
  ["NS Player",null,"#9b7bff"],
  ["HD Player",null,"#f5b82e"],
  ["XPlayer","video.player.videoplayer","#2b2b2b"],
  ["KMPlayer","com.kmplayer","#e5483b"]
];
const VLC='<svg class="vlc" viewBox="0 0 32 32"><path d="M16 3l9 23H7z" fill="#ff8a1f"/><path d="M14.3 9h3.4l.9 3h-5.2zM12 16h8l.9 3H11.1z" fill="#fff"/><rect x="5" y="26" width="22" height="3" rx="1.5" fill="#d9d9d9"/></svg>';
const ios=/iPhone|iPad|iPod/i.test(navigator.userAgent);
const plist=ios?[PLAYERS[0]]:PLAYERS;
$("pl").innerHTML=plist.map(([n,pkg,c])=>{
  const href=ios?"vlc-x-callback://x-callback-url/stream?url="+encodeURIComponent(S)
    :"intent:"+S+"#Intent;"+(pkg?"package="+pkg+";":"")+"type=video/*;end";
  const ico=n==="VLC"?VLC:'<i style="background:'+c+'"><svg viewBox="0 0 24 24"><path d="M6 4l14 8-14 8z"/></svg></i>';
  return '<a href="'+href+'">'+ico+'<span>'+n+'</span></a>';
}).join("");
if(ios)$("pl").style.gridTemplateColumns="1fr";

if(v){
  const video=B.dataset.kind==="video", scr=document.querySelector(".screen"), menu=$("menu"), sp=$("spin"), bars=$("bars").children;
  let stall, hideT, last=0, curSub=null, drag=false, emb=[], dev=[], embSkipped=0;
  const p2=n=>String(n).padStart(2,"0");
  const fmt=t=>{if(!isFinite(t))return"0:00";t=Math.round(t);const h=Math.floor(t/3600),m=Math.floor(t%3600/60);return(h?h+":"+p2(m):m)+":"+p2(t%60)};
  const play=()=>v.play().catch(()=>{});
  const poster=$("poster");
  if(!video) v.controls=true;
  // logo reveal: ~4s animation (or your own intro video), skipped by tapping play
  let introT; const endIntro=()=>{clearTimeout(introT);scr.classList.remove("intro")};
  const rvid=document.querySelector(".rvid");
  if(video&&!matchMedia("(prefers-reduced-motion: reduce)").matches&&document.querySelector(".reveal")){
    scr.classList.add("intro");
    introT=setTimeout(endIntro,rvid?8000:4000);
    if(rvid){rvid.addEventListener("ended",endIntro);rvid.addEventListener("error",endIntro);rvid.play().catch(endIntro)}
  }
  $("big").onclick=()=>{endIntro();play()};
  v.addEventListener("play",endIntro);

  // controls visibility
  const showCtl=()=>{scr.classList.add("show");clearTimeout(hideT);
    if(!v.paused&&!menu.classList.contains("open"))hideT=setTimeout(()=>scr.classList.remove("show"),3200)};
  scr.addEventListener("pointerdown",e=>{
    if(!video||e.target.closest(".big"))return;
    if(menu.classList.contains("open")){ if(!e.target.closest(".menu,#cc,#gear"))menu.classList.remove("open"); return; }
    if(e.target.closest(".ctl"))return showCtl();
    handleTap(e);
  });

  // double-tap: left side = back 10s, right side = forward 10s, middle = play/pause.
  // After a skip, more single taps on the same side keep skipping for a moment.
  let lastTap=0, lastSide="", tapTimer, skipSide="", skipAcc=0, skipT, skipHide;
  const sideOf=e=>{const r=scr.getBoundingClientRect(),x=(e.clientX-r.left)/r.width;return x<.35?"l":x>.65?"r":"m"};
  const skipBy=side=>{
    if(!v.duration)return;
    skipAcc=(skipSide===side&&skipT)?skipAcc+10:10; skipSide=side;
    v.currentTime=Math.min(v.duration,Math.max(0,v.currentTime+(side==="r"?10:-10)));
    const k=$("skip");k.className="skip on "+side;k.textContent=(side==="r"?"+":"−")+skipAcc+"s";
    clearTimeout(skipHide);skipHide=setTimeout(()=>k.classList.remove("on"),650);
    clearTimeout(skipT);skipT=setTimeout(()=>{skipT=null;skipSide=""},700);
  };
  const handleTap=e=>{
    const now=Date.now(),side=sideOf(e);
    if(skipT&&side===skipSide&&side!=="m"){clearTimeout(tapTimer);lastTap=0;return skipBy(side)}
    if(now-lastTap<300&&side===lastSide){
      clearTimeout(tapTimer);lastTap=0;
      return side==="m"?(v.paused?play():v.pause()):skipBy(side);
    }
    lastTap=now;lastSide=side;clearTimeout(tapTimer);
    tapTimer=setTimeout(()=>{scr.classList.contains("show")&&!v.paused?scr.classList.remove("show"):showCtl()},280);
  };

  // basic controls
  $("pp").onclick=()=>v.paused?play():v.pause();
  $("mute").onclick=()=>{v.muted=!v.muted;B.classList.toggle("muted",v.muted)};
  $("fs").onclick=()=>{
    if(document.fullscreenElement||document.webkitFullscreenElement)return(document.exitFullscreen||document.webkitExitFullscreen).call(document);
    const f=scr.requestFullscreen||scr.webkitRequestFullscreen;
    f?f.call(scr):v.webkitEnterFullscreen&&v.webkitEnterFullscreen();
  };

  // seek bar
  const seekTo=e=>{const r=$("seek").getBoundingClientRect(),f=Math.min(1,Math.max(0,(e.clientX-r.left)/r.width));if(v.duration)v.currentTime=f*v.duration};
  $("seek").addEventListener("pointerdown",e=>{drag=true;$("seek").setPointerCapture(e.pointerId);seekTo(e)});
  $("seek").addEventListener("pointermove",e=>{if(drag)seekTo(e)});
  ["pointerup","pointercancel"].forEach(n=>$("seek").addEventListener(n,()=>{drag=false}));
  v.addEventListener("timeupdate",()=>{$("cur").textContent=fmt(v.currentTime);if(v.duration)$("seekfill").style.width=v.currentTime/v.duration*100+"%"});
  v.addEventListener("progress",()=>{if(v.duration&&v.buffered.length)$("seekbuf").style.width=v.buffered.end(v.buffered.length-1)/v.duration*100+"%"});

  // menu helpers (text is set with textContent, so file names can't inject HTML)
  const CHEV='<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>', CHECK='<svg viewBox="0 0 24 24"><path d="M5 13l4 4L19 7"/></svg>';
  const item=(label,fn,sel,val)=>{const b=document.createElement("button");b.className="mi"+(sel?" sel":"");
    const s=document.createElement("span");s.textContent=label;b.appendChild(s);
    if(val){const m=document.createElement("small");m.textContent=val;b.appendChild(m)}
    if(sel)b.insertAdjacentHTML("beforeend",CHECK);b.onclick=fn;return b};
  const head=(title,back)=>{const d=document.createElement("div");d.className="mh";
    if(back){const b=document.createElement("button");b.className="mb";b.innerHTML=CHEV;b.onclick=back;d.appendChild(b)}
    const t=document.createElement("b");t.textContent=title;d.appendChild(t);return d};
  const subs=$("subs");
  const renderSub=()=>{subs.replaceChildren();if(!curSub||!curSub.activeCues)return;
    [...curSub.activeCues].forEach(c=>{const d=document.createElement("div");d.appendChild(c.getCueAsHTML());subs.appendChild(d)})};
  // keep captions on the picture itself (not in the black letterbox bars)
  const placeSubs=()=>{const W=scr.clientWidth,H=scr.clientHeight,vw=v.videoWidth,vh=v.videoHeight;if(!vw||!W)return;
    const k=Math.min(W/vw,H/vh),fw=vw*k,fh=vh*k,sx=(W-fw)/2+fw*.05;
    subs.style.setProperty("--sb",((H-fh)/2+fh*.07)+"px");
    subs.style.left=subs.style.right=sx+"px";subs.style.fontSize=Math.max(14,Math.min(24,fw*.036))+"px"};
  ["loadedmetadata","resize"].forEach(n=>v.addEventListener(n,placeSubs));
  window.addEventListener("resize",placeSubs);document.addEventListener("fullscreenchange",()=>setTimeout(placeSubs,120));
  const setSub=tr=>{if(curSub)curSub.oncuechange=null;
    [...v.textTracks].forEach(t=>t.mode=t===tr?"hidden":"disabled");curSub=tr;
    if(tr)tr.oncuechange=renderSub;renderSub();placeSubs();$("cc").classList.toggle("on",!!tr)};
  const SPEEDS=[0.5,0.75,1,1.25,1.5,2];
  function open(view){
    menu.replaceChildren();menu.classList.add("open");showCtl();
    if(view==="subs"){
      menu.append(head("Subtitles",()=>open("main")),item("Off",()=>{setSub(null);open("subs")},!curSub));
      emb.forEach(t=>menu.append(item(t.label,()=>loadEmb(t),!!t.track&&t.track===curSub)));
      dev.forEach(t=>menu.append(item(t.label||"Subtitle",()=>{setSub(t);open("subs")},t===curSub)));
      if(embSkipped){const d=document.createElement("div");d.className="mi note";d.textContent=embSkipped+" image-based subtitle"+(embSkipped>1?"s":"")+" can't be shown";menu.append(d)}
      menu.append(item("Load from device…",()=>$("subfile").click()));
    }else if(view==="speed"){
      menu.append(head("Playback speed",()=>open("main")));
      SPEEDS.forEach(r=>menu.append(item(r===1?"Normal":r+"x",()=>{v.playbackRate=r;open("speed")},v.playbackRate===r)));
    }else{
      menu.append(item("Subtitles",()=>open("subs"),false,curSub?curSub.label:"Off"),
                  item("Playback speed",()=>open("speed"),false,v.playbackRate===1?"Normal":v.playbackRate+"x"));
    }
  }
  const toggle=view=>menu.classList.contains("open")?menu.classList.remove("open"):open(view);
  $("cc").onclick=()=>toggle("subs"); $("gear").onclick=()=>toggle("main");
  const addTrack=(label,text)=>new Promise(res=>{
    const el=document.createElement("track");el.kind="subtitles";el.label=label;
    el.addEventListener("load",()=>res(el.track));
    el.src=URL.createObjectURL(new Blob([text],{type:"text/vtt"}));v.appendChild(el);el.track.mode="hidden";
  });
  $("subfile").onchange=async e=>{
    const f=e.target.files[0]; if(!f)return; e.target.value="";
    let t=(await f.text()).replace(/\r/g,"");
    if(!/^\uFEFF?WEBVTT/.test(t)) t="WEBVTT\n\n"+t.replace(/(\d\d:\d\d:\d\d),(\d{3})/g,"$1.$2");
    const tr=await addTrack(f.name.replace(/\.[^.]+$/,""),t);dev.push(tr);setSub(tr);open("subs");
  };

  // subtitles stored inside the file (prepared by the server with ffmpeg)
  const T=B.dataset.token, H=encodeURIComponent(B.dataset.hash||"");
  if(video) fetch("/tracks/"+encodeURIComponent(T)+"?hash="+H).then(r=>r.json())
    .then(j=>{emb=j.subs||[];embSkipped=j.skipped||0}).catch(()=>{});
  async function loadEmb(t){
    if(t.track){setSub(t.track);return open("subs")}
    menu.replaceChildren();menu.classList.add("open");
    menu.append(head("Subtitles",()=>open("subs")));
    const msg=document.createElement("div");msg.className="mi note";
    msg.textContent="Preparing subtitles… large files can take a few minutes.";menu.append(msg);
    for(let i=0;i<400;i++){
      let r;try{r=await fetch("/sub/"+encodeURIComponent(T)+"/"+t.index+"?hash="+H)}catch(e){break}
      if(r.status===200){
        t.track=await addTrack(t.label,await r.text());setSub(t.track);
        if(menu.classList.contains("open"))open("subs");return;
      }
      if(r.status!==202)break;
      await new Promise(z=>setTimeout(z,3000));
    }
    msg.textContent="Couldn't load these subtitles.";
  }

  // status
  v.addEventListener("play",()=>{scr.classList.add("show");showCtl();sp.classList.add("on");clearTimeout(stall);
    stall=setTimeout(()=>{if(v.readyState<3){setLive("Slow to load",1);if(video)help()}},7000)});
  v.addEventListener("playing",()=>{if(poster)poster.classList.add("hide");clearTimeout(stall);B.classList.add("playing");setLive("Streaming");$("help").classList.remove("show")});
  v.addEventListener("pause",()=>{B.classList.remove("playing");setLive("Paused");scr.classList.add("show");sp.classList.remove("on")});
  v.addEventListener("ended",()=>{B.classList.remove("playing");setLive("Finished");scr.classList.add("show")});
  v.addEventListener("error",()=>{setLive("Can't play here",1);if(video)help()});
  ["waiting","seeking"].forEach(n=>v.addEventListener(n,()=>sp.classList.add("on")));
  ["canplay","playing","seeked","error"].forEach(n=>v.addEventListener(n,()=>sp.classList.remove("on")));
  v.addEventListener("loadedmetadata",()=>{
    if(isFinite(v.duration)){$("dur").textContent=fmt(v.duration);$("tot").textContent=fmt(v.duration)}
    const h=v.videoHeight; if(h)$("qual").textContent=(h>=2000?"4K":h>=1000?"FHD":h>=700?"HD":"SD")+" "+h+"p";
  });

  // real speed + connection bars (measured from how fast the file buffers)
  const loaded=()=>v.duration&&v.buffered.length?v.buffered.end(v.buffered.length-1)/v.duration:0;
  const net=(n,l)=>{for(let i=0;i<4;i++)bars[i].className=i<n?"on":"";$("netl").textContent=l};
  setInterval(()=>{
    const now=loaded()*BYTES, d=(now-last)/2; last=now;
    if(d>1024){const m=d/1048576;$("spd").textContent=m.toFixed(1)+" MB/s";
      m>=2.5?net(4,"Excellent"):m>=1?net(3,"Good"):m>=.3?net(2,"Fair"):net(1,"Poor")}
    else if(loaded()>=.999)$("spd").textContent="Done";
  },2000);
}

// real server ping
async function ping(){
  const t=performance.now();
  try{await fetch("/",{cache:"no-store"});$("lat").textContent=Math.round(performance.now()-t)+" ms"}catch(e){$("lat").textContent="— ms"}
}
ping();setInterval(ping,10000);

// copy link
$("copy").onclick=async()=>{
  const b=$("copy");
  try{await navigator.clipboard.writeText(location.href)}catch(e){
    const t=document.createElement("textarea");t.value=location.href;document.body.appendChild(t);t.select();
    try{document.execCommand("copy")}catch(_){}t.remove()}
  b.classList.add("done");$("copyText").textContent="Link copied";
  setTimeout(()=>{b.classList.remove("done");$("copyText").textContent="Copy link"},2000);
};

// tap ripple
document.querySelectorAll(".btn").forEach(b=>b.addEventListener("pointerdown",e=>{
  const r=b.getBoundingClientRect(),s=Math.max(r.width,r.height)/4,el=document.createElement("span");
  el.className="ripple";el.style.cssText=`width:${s}px;height:${s}px;left:${e.clientX-r.left-s/2}px;top:${e.clientY-r.top-s/2}px`;
  b.appendChild(el);setTimeout(()=>el.remove(),650);
}));
</script>
</body>
</html>
"""


REVEAL = r"""<div class="__REVEAL_CLASS__" aria-hidden="true">__INTRO__<div class="rlogo"><div class="rface"><svg viewBox="0 0 24 24"><path d="M6 4l14 8-14 8z"/></svg></div></div><div class="rname">__B1__ <em>__B2__</em></div><div class="rtag">__TAG__</div></div>"""
