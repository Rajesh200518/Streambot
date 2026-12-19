#!/usr/bin/env python3
"""
Run the Telegram bot and the web server together.
Usage: python run.py

If either one stops, the other is stopped too and run.py exits with an error code,
so `systemctl status` shows the failure and systemd restarts both.
A normal stop (systemctl stop/restart) shuts both down cleanly.
"""
import asyncio
import os
import signal
import sys
from dotenv import load_dotenv

load_dotenv()
PORT = os.getenv("PORT", "8000")


async def stop(proc):
    if proc.returncode is None:
        proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), 15)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()


async def run_all():
    loop = asyncio.get_running_loop()
    stopping = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stopping.set)

    bot = await asyncio.create_subprocess_exec(sys.executable, "bot.py")
    web = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", PORT)
    print("✅ Bot started")
    print(f"✅ Web server started on http://0.0.0.0:{PORT}", flush=True)

    waits = [asyncio.create_task(p) for p in (bot.wait(), web.wait(), stopping.wait())]
    await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
    for t in waits:
        t.cancel()

    code = 0
    if stopping.is_set():
        print("Stop requested, shutting down…", flush=True)
    else:
        who, rc = ("bot.py", bot.returncode) if bot.returncode is not None else ("web server", web.returncode)
        print(f"❌ {who} stopped unexpectedly (exit code {rc}). Stopping everything so it can restart.",
              file=sys.stderr, flush=True)
        code = 1
    await asyncio.gather(stop(bot), stop(web))
    return code


if __name__ == "__main__":
    sys.exit(asyncio.run(run_all()))
    
