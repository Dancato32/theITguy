"""
Disk repair — check errors, repair, SSD trim.
"""
import logging
import platform

log = logging.getLogger("disk_repair")


async def check_disk_errors(ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    if ws: await streamer.stream_step(ws, "Scanning disk for errors…")

    if system == "Windows":
        result = await shell.run("chkdsk C: /scan /perf", timeout=120)
        repaired = "no problems" not in result.lower() and "completed" in result.lower()
        if ws: await streamer.stream_step(ws, "✓ Disk scan complete")
        return {"status": "ok", "output": result[:500], "errors_found": repaired}

    elif system == "Darwin":
        result = await shell.run("diskutil verifyDisk /", timeout=120)
        if ws: await streamer.stream_step(ws, "✓ Disk verification complete")
        return {"status": "ok", "output": result[:500]}

    else:
        result = await shell.run("sudo fsck -n /", timeout=120)
        if ws: await streamer.stream_step(ws, "✓ File system check complete")
        return {"status": "ok", "output": result[:500]}


async def trim_ssd(ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    if ws: await streamer.stream_step(ws, "Optimizing SSD…")

    if system == "Windows":
        result = await shell.run("defrag C: /U /V /L", timeout=300)
    elif system == "Darwin":
        result = await shell.run("diskutil trim /")
    else:
        result = await shell.run("sudo fstrim -av")

    if ws: await streamer.stream_step(ws, "✓ SSD optimized")
    return {"status": "ok", "output": result[:200]}

