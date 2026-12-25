"""
Safe access to files_db.json, shared by the bot and the web server.

save_db() takes a lock, re-reads the file and applies only what *you* changed,
so one process can no longer wipe entries the other one just added.
"""
import copy
import fcntl
import json
import os
import shutil

DB_FILE = os.getenv("DB_FILE", "files_db.json")


class _Snapshot(dict):
    original: dict


def _read() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, encoding="utf-8") as f:
        return json.load(f)     # a damaged file raises here, so it is never overwritten


def load_db() -> dict:
    data = _Snapshot(_read())
    data.original = copy.deepcopy(dict(data))
    return data


def save_db(data):
    old = data.original
    with open(DB_FILE + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = _read()
        for k, v in data.items():
            if k not in old:
                current[k] = v
            elif v != old[k] and k in current:      # don't bring back a deleted file
                current[k] = v
        for k in old.keys() - data.keys():
            current.pop(k, None)
        if os.path.exists(DB_FILE):
            shutil.copy(DB_FILE, DB_FILE + ".bak")
        tmp = DB_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=2)
        os.replace(tmp, DB_FILE)                    # readers never see a half-written file
    data.original = copy.deepcopy(dict(data))
