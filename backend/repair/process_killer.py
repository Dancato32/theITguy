"""
Process killer and RAM freeing.
"""
import logging
import platform

import psutil

log = logging.getLogger("process_killer")


async def kill_by_name(name: str, ws=None) -> dict:
    from core import streamer
    killed = 0
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if name.lower() in p.info["name"].lower():
                p.kill()
                killed += 1
                if ws: await streamer.stream_step(ws, f"Stopped {p.info['name']}")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return {"killed": killed}


async def kill_by_pid(pid: int, ws=None) -> dict:
    from core import streamer
    try:
        p = psutil.Process(pid)
        name = p.name()
        p.kill()
        if ws: await streamer.stream_step(ws, f"Stopped {name}")
        return {"status": "ok", "killed": name}
    except Exception as e:
        return {"status": "error", "error": str(e)}


async def free_ram(ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()

    if ws: await streamer.stream_step(ws, "Freeing up memory…")

    if system == "Windows":
        # Empty working sets of all processes
        result = await shell.run(
            'powershell -Command "Get-Process | ForEach-Object { $_.MinWorkingSet = 1; $_.MinWorkingSet = $null }"'
        )
        # Also flush DNS and standby RAM
        await shell.run("ipconfig /flushdns")

    elif system == "Darwin":
        await shell.run("sudo purge")

    else:
        await shell.run("sync && echo 3 | sudo tee /proc/sys/vm/drop_caches")

    after = psutil.virtual_memory()
    if ws: await streamer.stream_step(ws, f"✓ Memory freed — {after.percent:.0f}% used now")
    return {"status": "ok", "ram_pct_after": round(after.percent, 1)}

