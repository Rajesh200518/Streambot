"""Button layout editor and the Shortener / Buttons settings pages."""
import html
import re

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as M
from telegram.ext import ApplicationHandlerStop, CallbackQueryHandler, MessageHandler, filters

import db
import shortrules

DEFAULT = "▶️ Watch Online = {watch}\n📥 Download = {download}"
_waiting = {}       # uid -> "pm" or channel id (as text)


def parse(text):
    """One line per row, '|' between buttons, 'Label = target'. Raises ValueError."""
    rows = []
    for line in filter(None, (l.strip() for l in text.splitlines())):
        row = []
        for part in line.split("|"):
            label, sep, target = (x.strip() for x in part.partition("="))
            if not (sep and label and target):
                raise ValueError(f"Write it as Label = link: {part.strip()}")
            if target not in ("{watch}", "{download}") and not re.match(r"https?://[^\s/]+\.\S+$", target):
                raise ValueError(f"Use {{watch}}, {{download}} or a full https:// link: {target}")
            row.append((label[:40], target))
        if len(row) > 3:
            raise ValueError("Maximum 3 buttons in one row.")
        rows.append(row)
    if not rows or len(rows) > 8:
        raise ValueError("Send between 1 and 8 rows.")
    return rows


def _rows(cfg, watch, dl):
    try:
        rows = parse((cfg or {}).get("button_layout") or DEFAULT)
    except ValueError:
        rows = parse(DEFAULT)
    links = {"{watch}": watch, "{download}": dl}
    return [[(label, links.get(target, target)) for label, target in row] for row in rows]


def ptb(cfg, watch, dl, delete=None):
    kb = [[B(label, url=url) for label, url in row] for row in _rows(cfg, watch, dl)]
    if delete:
        kb.append([B("🗑 Delete", callback_data=f"del:{delete}")])
    return M(kb)


def tl(cfg, watch, dl):
    from telethon import Button
    return [[Button.url(label, url) for label, url in row] for row in _rows(cfg, watch, dl)]


# ── Pages ─────────────────────────────────────────────────────────────────────
async def _cfg(uid, target):
    """Settings for 'pm' or a channel; None if the channel isn't this user's."""
    if target == "pm":          # the Bot PM layout belongs to the owner
        return await db.get_user(uid) if uid in shortrules.ADMINS else None
    c = await db.get_channel(int(target))
    return c if c and c.get("added_by") == uid else None


async def _save(uid, target, value):
    if target == "pm":
        await db.set_user_field(uid, "button_layout", value)
    else:
        await db.set_channel_field(int(target), "button_layout", value)


async def _edit(q, text, rows):
    kw = dict(parse_mode="HTML", reply_markup=M(rows))
    try:
        await q.edit_message_text(text, **kw)
    except Exception:
        try:
            await q.edit_message_caption(caption=text, **kw)
        except Exception:
            pass


def _mark(cfg):
    if not cfg.get("shortener_url"):
        return "➖"
    return "🟢" if cfg.get("shortener_enabled", True) else "🔴"


async def _short_page(q):
    uid = q.from_user.id
    rows = []
    if uid in shortrules.ADMINS:
        rows.append([B(f"{_mark(await db.get_user(uid))} Bot PM", callback_data="set:pm:shortmenu")])
    for c in await db.list_channels(added_by=uid):
        rows.append([B(f"{_mark(c)} {c['title']}", callback_data=f"set:ch:shortmenu:{c['_id']}")])
    text = "🔗 <b>Shortener</b>\n\n🟢 on   🔴 off   ➖ not set"
    if uid not in shortrules.ADMINS:
        if not rows:
            text = "🔗 <b>Shortener</b>\n\nAdd a channel first to set a shortener."
        text += "\n\nWithout your own shortener, the bot owner's shortener is used."
    rows.append([B("◀️ Back", callback_data="set:back")])
    await _edit(q, text, rows)


async def _buttons_list(q):
    rows = [[B("👤 Bot PM", callback_data="ui:b:pm")]]
    for c in await db.list_channels(added_by=q.from_user.id):
        rows.append([B(f"📣 {c['title']}", callback_data=f"ui:b:{c['_id']}")])
    rows.append([B("◀️ Back", callback_data="set:back")])
    await _edit(q, "🎛 <b>Button Layout</b>\n\nChoose where to change it.", rows)


async def _layout_page(q, target):
    cfg = await _cfg(q.from_user.id, target)
    if cfg is None:
        return
    current = cfg.get("button_layout") or DEFAULT
    preview = [[B(label, url=url) for label, url in row]
               for row in _rows(cfg, "https://example.com/watch", "https://example.com/download")]
    await _edit(
        q, f"🎛 <b>Button Layout</b>\n\n<code>{html.escape(current)}</code>\n\nThe top buttons are a preview.",
        preview + [[B("✏️ Edit", callback_data=f"ui:e:{target}"), B("♻️ Default", callback_data=f"ui:r:{target}")],
                   [B("◀️ Back", callback_data="set:pm" if target == "pm" else f"set:ch:view:{target}")]])


async def on_button(update, ctx):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    _, action, *rest = q.data.split(":")
    target = rest[0] if rest else None
    _waiting.pop(uid, None)
    if action == "short":
        await _short_page(q)
    elif action == "btns":
        await _buttons_list(q)
    elif await _cfg(uid, target) is None:
        return
    elif action == "b":
        await _layout_page(q, target)
    elif action == "r":
        await _save(uid, target, None)
        await _layout_page(q, target)
    elif action == "e":
        _waiting[uid] = target
        await _edit(
            q, "✏️ <b>Send the new layout</b>\n\nOne line = one row. Use <code>|</code> to put buttons side by side.\n\n"
               "<code>▶️ Watch = {watch} | 📥 Download = {download}\n📢 Join Channel = https://t.me/yourchannel</code>",
            [[B("◀️ Cancel", callback_data=f"ui:b:{target}")]])


class _Waiting(filters.MessageFilter):
    def filter(self, message):
        return bool(message.from_user and message.from_user.id in _waiting)


async def on_text(update, ctx):
    uid = update.effective_user.id
    text = update.message.text.strip()
    try:
        parse(text)
    except ValueError as e:
        await update.message.reply_text(f"❌ {e}\nSend it again.")
        raise ApplicationHandlerStop
    target = _waiting.pop(uid)
    cfg = await _cfg(uid, target)
    if cfg is not None:
        await _save(uid, target, text)
        await update.message.reply_text(
            "✅ Saved. Preview:",
            reply_markup=ptb({"button_layout": text}, "https://example.com/watch", "https://example.com/download"))
    raise ApplicationHandlerStop


def register(app):
    app.add_handler(CallbackQueryHandler(on_button, pattern="^ui:"), group=-1)
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND & _Waiting(), on_text), group=-1)

