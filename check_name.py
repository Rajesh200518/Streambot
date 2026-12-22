#!/usr/bin/env python3
"""
Shows how the bot reads a file name (title, season, episodes, quality, audio, post group).
Usage (in the bot folder):
    python3 check_name.py "Show S01 EP(81-85) 720p.mkv" "Another name.mkv"
    python3 check_name.py "File name.mkv" --caption "Caption text of the file"
    python3 check_name.py            # then paste names, one per line
No database or Telegram needed; nothing is changed.
"""
import sys
import types

sys.modules["db"] = types.SimpleNamespace(db={})        # the real database is not needed
import post_settings as P


def show(name, caption=""):
    i = P.parse_best(name, caption)
    ep = P._ep_tag(i)
    label = P.size_text(450 * 1024 ** 2) + (f" ({i['res']})" if i["res"] else "") + (" #HEVC" if i["hevc"] else "")
    print(f"\nFile    : {name}")
    print(f"Title   : {i['title']}    Year: {i['year'] or '-'}")
    if i["series"]:
        print(f"Series  : season {i['season'] if i['season'] is not None else '(not found)'}, episode tag {ep or '(none)'}")
    else:
        print("Series  : no (read as a movie)")
    print(f"Quality : {', '.join(x for x in (i['src'], i['res']) if x) or '-'}   Audio: {' + '.join(i['langs']) or '-'}")
    print(f"Link    : {(ep + ' - ') if ep else ''}{label} - https://...")
    print(f"Group   : {i['key']}   (files with the same group go into the same post)")


args = sys.argv[1:]
caption = ""
if "--caption" in args:
    k = args.index("--caption"); caption = " ".join(args[k + 1:]); args = args[:k]
names = args or [l.strip() for l in sys.stdin if l.strip()]
for n in names:
    show(n, caption)
    
