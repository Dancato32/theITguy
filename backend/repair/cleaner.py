"""
Temp file cleaner — removes junk to free up disk space.
"""
import logging
import os
import platform
import shutil
import tempfile

from send2trash import send2trash

log = logging.getLogger("cleaner")


async def clear_temp_files(ws=None) -> dict:
    from core import streamer
    freed = 0

    dirs_to_clean = _get_temp_dirs()
    for d in dirs_to_clean:
        if not os.path.isdir(d):
            continue
        for item in os.listdir(d):
            item_path = os.path.join(d, item)
            try:
                size = _dir_size(item_path)
                if os.path.isfile(item_path):
                    os.unlink(item_path)
                elif os.path.isdir(item_path):
                    shutil.rmtree(item_path, ignore_errors=True)
                freed += size
                if ws: await streamer.stream_step(ws, f"Cleared {item}", f"Freed {_fmt(size)}")
            except Exception:
                pass

    msg = f"Freed {_fmt(freed)} of temporary files"
    if ws: await streamer.stream_step(ws, f"✓ {msg}")
    log.info(msg)
    return {"freed_bytes": freed, "freed_human": _fmt(freed)}


async def clear_browser_cache(ws=None) -> dict:
    from core import streamer
    freed = 0
    system = platform.system()
    home   = os.path.expanduser("~")

    browser_caches = []
    if system == "Windows":
        local = os.environ.get("LOCALAPPDATA", "")
        browser_caches = [
            os.path.join(local, r"Google\Chrome\User Data\Default\Cache"),
            os.path.join(local, r"Google\Chrome\User Data\Default\Code Cache"),
            os.path.join(local, r"Mozilla\Firefox\Profiles"),
            os.path.join(local, r"Microsoft\Edge\User Data\Default\Cache"),
        ]
    elif system == "Darwin":
        browser_caches = [
            os.path.join(home, "Library/Caches/Google/Chrome"),
            os.path.join(home, "Library/Caches/Firefox"),
            os.path.join(home, "Library/Caches/com.microsoft.edgemac"),
        ]
    else:
        browser_caches = [
            os.path.join(home, ".cache/google-chrome"),
            os.path.join(home, ".cache/mozilla/firefox"),
        ]

    for cache_dir in browser_caches:
        if os.path.isdir(cache_dir):
            size = _dir_size(cache_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)
            freed += size
            if ws: await streamer.stream_step(ws, f"Cleared browser cache", f"Freed {_fmt(size)}")

    return {"freed_bytes": freed, "freed_human": _fmt(freed)}


async def clear_system_cache(ws=None) -> dict:
    from core import streamer
    system = platform.system()
    if system == "Darwin":
        from utils.shell import run
        await run("sudo purge")
        if ws: await streamer.stream_step(ws, "Cleared macOS system cache")
    return {"status": "ok"}


def _get_temp_dirs() -> list:
    dirs = [tempfile.gettempdir()]
    if platform.system() == "Windows":
        win_temp = os.environ.get("TEMP", "")
        local = os.environ.get("LOCALAPPDATA", "")
        dirs += [
            win_temp,
            os.path.join(local, "Temp"),
            r"C:\Windows\Temp",
        ]
    elif platform.system() == "Darwin":
        dirs += ["/private/var/folders", os.path.expanduser("~/Library/Caches")]
    else:
        dirs += ["/tmp", "/var/tmp"]
    return list(set(d for d in dirs if d))


def _dir_size(path: str) -> int:
    total = 0
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        for root, _, files in os.walk(path):
            for f in files:
                try: total += os.path.getsize(os.path.join(root, f))
                except: pass
    except: pass
    return total


def _fmt(b: int) -> str:
    if b >= 1024**3: return f"{b/1024**3:.1f}GB"
    if b >= 1024**2: return f"{b/1024**2:.1f}MB"
    if b >= 1024:    return f"{b/1024:.0f}KB"
    return f"{b}B"

