"""
Permissions repair module.
"""
import logging
import os
import platform

log = logging.getLogger("permissions")


async def fix_folder_permissions(path: str, ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    if ws: await streamer.stream_step(ws, f"Fixing permissions on {path}…")

    if system == "Windows":
        result = await shell.run(f'icacls "{path}" /reset /T /Q')
    elif system == "Darwin":
        result = await shell.run(f'sudo chmod -R u+rwX "{path}"')
    else:
        result = await shell.run(f'sudo chmod -R u+rwX "{path}"')

    if ws: await streamer.stream_step(ws, "✓ Permissions fixed")
    return {"status": "ok", "path": path}


async def fix_home_directory(ws=None) -> dict:
    from core import streamer
    from utils import shell

    home = os.path.expanduser("~")
    system = platform.system()

    if ws: await streamer.stream_step(ws, "Repairing home directory permissions…")

    if system == "Darwin":
        await shell.run(f'sudo chown -R $(whoami) "{home}"')
    elif system == "Linux":
        await shell.run(f'sudo chown -R $USER:$USER "{home}"')

    if ws: await streamer.stream_step(ws, "✓ Home directory permissions repaired")
    return {"status": "ok"}

