"""
Intro switch, shared by the bot and the web server.

  ON  = play your intro video (the file set in INTRO_VIDEO)
  OFF = play the built-in animated logo reveal

The state lives in site_settings.json next to this file, so a change made in the bot
shows up on the next page load, with no restart.
Default when nothing has been saved yet: the INTRO env var ("off" = built-in animation), otherwise ON.
Bot command (admins only):  /intro   /intro on   /intro off
"""
import json
import os

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site_settings.json")
_is_admin = lambda uid: False


def _default():
    return os.getenv("INTRO", "on").strip().lower() not in ("off", "0", "false", "no")


def intro_enabled():
    try:
        with open(_FILE, encoding="utf-8") as f:
            return bool(json.load(f).get("intro", _default()))
    except Exception:
        return _default()


def set_intro(value):
    try:
        with open(_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data["intro"] = bool(value)
    tmp = _FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, _FILE)                      # atomic, so the web server never reads half a file


def _text(on):
    has_video = bool(os.getenv("INTRO_VIDEO", "").strip())
    if on and has_video:
        now = "Your intro video is playing."
    elif on:
        now = "No INTRO_VIDEO is set, so the built-in logo reveal plays. Add INTRO_VIDEO to .env to use your own video."
    else:
        now = "The built-in animated logo reveal is playing."
    return (f"🎬 <b>Intro video</b>\n\nStatus: <b>{'ON ✅' if on else 'OFF ❌'}</b>\n{now}\n\n"
            "ON = your intro video.  OFF = built-in animated logo reveal.\n"
            "Viewers can skip either by tapping play. Changes apply to the next page load.")


def _kb(on):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton(
        "🔴 Turn OFF video" if on else "🟢 Turn ON video", callback_data="intro:off" if on else "intro:on")]])


async def intro_cmd(update, ctx):
    if not _is_admin(update.effective_user.id):
        await update.message.reply_text("❌ Admins only.")
        return
    arg = (ctx.args[0].lower() if ctx.args else "")
    if arg in ("on", "off"):
        set_intro(arg == "on")
    on = intro_enabled()
    await update.message.reply_text(_text(on), parse_mode="HTML", reply_markup=_kb(on))


async def intro_callback(update, ctx):
    q = update.callback_query
    if not _is_admin(q.from_user.id):
        await q.answer("Admins only.", show_alert=True)
        return
    set_intro(q.data.split(":", 1)[1] == "on")
    on = intro_enabled()
    await q.answer("Intro is now " + ("ON" if on else "OFF"))
    try:
        await q.edit_message_text(_text(on), parse_mode="HTML", reply_markup=_kb(on))
    except Exception:
        pass


def register(app, is_admin):
    global _is_admin
    _is_admin = is_admin
    from telegram.ext import CommandHandler, CallbackQueryHandler
    app.add_handler(CommandHandler("intro", intro_cmd))
    app.add_handler(CallbackQueryHandler(intro_callback, pattern="^intro:"))
  
