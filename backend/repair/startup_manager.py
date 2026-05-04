"""
Startup manager — disable unnecessary startup programs.
"""
import logging
import os
import platform

log = logging.getLogger("startup_manager")

# Programs that are almost always safe to disable from startup
SAFE_TO_DISABLE = {
    "zoom", "spotify", "discord", "slack", "teams",
    "skype", "onedrive", "dropbox", "googledrivefs",
    "itunes", "quicktime", "adobeupdater", "ccleaner",
    "steam", "epicgameslauncher", "razer", "logitech",
    "cortana", "bingdesktop", "windowsdefender",
    "adobeacrobat", "justnotepad",
}


async def list_startup_apps() -> list:
    from diagnostic.startup import check
    return check()


async def disable_startup(names: list, ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    disabled = []

    for name in names:
        try:
            if system == "Windows":
                cmd = f'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v "{name}" /f'
                await shell.run(cmd)
            elif system == "Darwin":
                home = os.path.expanduser("~")
                plist = os.path.join(home, f"Library/LaunchAgents/{name}.plist")
                if os.path.exists(plist):
                    await shell.run(f"launchctl unload -w {plist}")
            else:
                autostart = os.path.expanduser(f"~/.config/autostart/{name}.desktop")
                if os.path.exists(autostart):
                    os.rename(autostart, autostart + ".disabled")

            disabled.append(name)
            if ws: await streamer.stream_step(ws, f"Disabled {name} from startup")
        except Exception as e:
            log.warning("Could not disable %s: %s", name, e)

    return {"disabled": disabled, "count": len(disabled)}


async def disable_safe_startups(ws=None) -> dict:
    """Automatically disable programs that are known-safe to remove from startup."""
    from core import streamer
    from diagnostic.startup import check

    apps = check()
    to_disable = []

    for app in apps:
        name_lower = app.get("name", "").lower()
        for safe in SAFE_TO_DISABLE:
            if safe in name_lower:
                to_disable.append(app["name"])
                break

    if not to_disable:
        if ws: await streamer.stream_step(ws, "No unnecessary startup programs found")
        return {"disabled": [], "count": 0}

    if ws: await streamer.stream_step(ws, f"Disabling {len(to_disable)} unnecessary startup programs…")
    return await disable_startup(to_disable, ws)

