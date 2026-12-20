#!/usr/bin/env python3
"""
Checks that the intro feature is installed correctly. Run from the bot folder:  python3 check_intro.py
Prints ✅ / ❌ for each step and what to do about it. Changes nothing.
"""
import ast, datetime, json, os, re, subprocess, sys

ok_all = True
def ok(msg):  print("✅", msg)
def bad(msg, fix):
    global ok_all; ok_all = False
    print("❌", msg); print("   → fix:", fix)
def read(p):
    try: return open(p, encoding="utf-8").read()
    except Exception: return None

def env_vars():
    out = {}
    for line in (read(".env") or "").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1); out[k.strip()] = v.strip().strip('"').strip("'")
    return out
E = env_vars()

# 1) files + template version
tpl, isn = read("watch_template.py"), read("intro_setting.py")
if tpl is None: bad("watch_template.py is missing", "upload it to GitHub, then `git pull --no-edit`")
elif 'TEMPLATE.replace("__REVEAL__", REVEAL)' in tpl and "intro_on and intro_video" in tpl: ok("watch_template.py is the latest version")
else: bad("watch_template.py is an OLD version (this is why OFF shows a plain poster)",
          "upload the newest watch_template.py to GitHub, run `git pull --no-edit` (if git refuses: `git checkout -- watch_template.py` first)")
if isn is None: bad("intro_setting.py is missing", "upload it to GitHub, then `git pull --no-edit`")
elif "OFF = play the built-in" in isn or "OFF = built-in animated logo reveal" in isn: ok("intro_setting.py is the latest version")
else: bad("intro_setting.py is an OLD version", "upload the newest intro_setting.py, then `git pull --no-edit`")

# 2) bot.py and server.py patched
bot, srv = read("bot.py"), read("server.py")
if bot is None: bad("bot.py not found (run this from /root/Streambot)", "cd /root/Streambot")
elif "intro_setting.register(app, is_admin)" in bot and "import intro_setting" in bot: ok("bot.py has the /intro command")
else: bad("bot.py does NOT have the /intro command (this is why /intro does nothing)", "python3 patch_bot.py")
if srv is None: bad("server.py not found", "cd /root/Streambot")
elif "intro_enabled()" in srv and "intro_video=" in srv and "render_watch_page" in srv: ok("server.py passes the intro settings to the page")
else: bad("server.py is not wired to the intro switch", "python3 patch_server.py  (if it says it can't find the render call, your server.py still has the old built-in page; tell me)")
for name, src in (("bot.py", bot), ("server.py", srv)):
    if src:
        try: ast.parse(src)
        except SyntaxError as e: bad(f"{name} has a syntax error: {e}", "restore the backup: cp %s.bak %s" % (name, name))

# 3) what the page will do
saved = None
try: saved = json.load(open("site_settings.json")).get("intro")
except Exception: pass
default_on = E.get("INTRO", "on").lower() not in ("off", "0", "false", "no")
on = default_on if saved is None else bool(saved)
video = E.get("INTRO_VIDEO", "")
print(f"\nSettings: .env INTRO={E.get('INTRO','(not set)')} | INTRO_VIDEO={video or '(not set)'} | saved bot choice: "
      + ("none" if saved is None else ("ON" if saved else "OFF")))
if saved is not None and saved != default_on:
    print(f"⚠️  The bot's saved choice ({'ON' if saved else 'OFF'}) overrides .env. To use .env instead: rm site_settings.json")
if video.startswith("/static/") and not os.path.exists(video.lstrip("/")):
    bad(f"INTRO_VIDEO points to {video} but that file does not exist", "put the video in the static folder, or remove INTRO_VIDEO")
style = "your intro video" if (on and video) else "the built-in animated logo reveal"
print(f"👉 Right now the page should play: {style}\n")

# 4) real render test
try:
    sys.path.insert(0, os.getcwd()); sys.modules.pop("watch_template", None)
    from watch_template import render_watch_page
    h = render_watch_page(meta={"file_name": "t.mkv", "mime_type": "video/x-matroska", "file_size": 1, "views": 0},
                          token="1", hash="a", base_url="http://x", size_text="1 B", channel_link="#", disclaimer="",
                          brand=("A", "B", "C"), theme_name="bronze", intro_on=on, intro_video=video)
    (ok if 'class="reveal' in h else lambda m: bad("page has no intro element", "update watch_template.py"))("test page contains the intro layer")
except TypeError as e: bad(f"watch_template.py is too old ({e})", "upload the newest watch_template.py and `git pull --no-edit`")
except Exception as e: bad(f"could not build a test page: {e}", "send me this message")

# 5) restart needed?
try:
    t = subprocess.run(["systemctl", "show", "streambot", "--property=ActiveEnterTimestamp", "--value"],
                       capture_output=True, text=True, timeout=5).stdout.strip()
    started = datetime.datetime.strptime(" ".join(t.split()[1:3]), "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    newer = [f for f in (".env", "watch_template.py", "intro_setting.py", "bot.py", "server.py", "site_settings.json")
             if os.path.exists(f) and datetime.datetime.fromtimestamp(os.path.getmtime(f), datetime.timezone.utc) > started]
    if newer: bad("files changed after the bot started: " + ", ".join(newer), "systemctl restart streambot")
    else: ok("the bot was started after the last file change")
except Exception:
    print("ℹ️  Could not read the service start time. Run `systemctl restart streambot` once to be sure.")

print("\nAdmin ID the bot accepts for /intro: ADMIN_IDS=" + E.get("ADMIN_IDS", "(not set)") + "  (send /intro from that account)")
print("\nAll checks passed." if ok_all else "\nFix the ❌ items above, restart, and open the file link in a NEW tab.")
print("If it all passes but you still see no animation: your phone may have 'Remove animations' / reduced motion turned on; the page respects that setting.")

