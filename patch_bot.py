#!/usr/bin/env python3
"""
Adds the /intro command to bot.py. Safe to run more than once. Usage: python3 patch_bot.py
"""
import ast, re, shutil, sys

P = "bot.py"
s = open(P, encoding="utf-8").read()
orig, done = s, []

if "intro_setting" not in s:
    s, n1 = re.subn(r"^(import settings\n)", r"\1import intro_setting\n", s, count=1, flags=re.M)
    s, n2 = re.subn(r"^([ \t]*)(app\s*=\s*Application\.builder\(\)[^\n]*\n)",
                    r"\1\2\1intro_setting.register(app, is_admin)\n", s, count=1, flags=re.M)
    if not (n1 and n2):
        sys.exit("Could not find `import settings` or the Application.builder() line. Nothing changed.")
    done.append("/intro command")

try:
    ast.parse(s)
except SyntaxError as e:
    sys.exit(f"Result would not compile ({e}). Nothing changed.")

if s != orig:
    shutil.copy(P, P + ".bak")
    open(P, "w", encoding="utf-8").write(s)
print("changed:", ", ".join(done) if done else "nothing, already in place")
