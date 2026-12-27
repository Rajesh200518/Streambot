"""
Who earns from a link:
  Bot PM files          -> always the owner's (admin) shortener
  Connected channels    -> the channel's own shortener, else the owner's
The owner's shortener and its on/off switch live in the admin's Bot PM settings.
"""
import os

import db

ADMINS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip() not in ("", "0")]
_OFF = {"shortener_url": None, "shortener_api_key": None, "shortener_enabled": False}


async def owner() -> dict:
    for uid in ADMINS:
        u = await db.get_user(uid)
        if u.get("shortener_url") and u.get("shortener_api_key"):
            if not u.get("shortener_enabled", True):
                break
            return {"shortener_url": u["shortener_url"],
                    "shortener_api_key": u["shortener_api_key"], "shortener_enabled": True}
    return dict(_OFF)


async def pm(user_cfg):
    """Bot PM files use the owner's shortener and button layout."""
    layout = None
    for uid in ADMINS:
        layout = (await db.get_user(uid)).get("button_layout")
        if layout:
            break
    return {**(user_cfg or {}), **await owner(), "button_layout": layout}


async def channel(ch_cfg):
    if not ch_cfg:
        return ch_cfg
    if ch_cfg.get("shortener_url") and ch_cfg.get("shortener_api_key") and ch_cfg.get("shortener_enabled", True):
        return ch_cfg
    return {**ch_cfg, **await owner()}


async def post(cfg):
    """Post Settings uses its own field names."""
    if cfg.get("short_url") and cfg.get("short_key"):
        return cfg
    o = await owner()
    return {**cfg, "short_url": o["shortener_url"], "short_key": o["shortener_api_key"]}
  
