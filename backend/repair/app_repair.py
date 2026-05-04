"""
App repair — fixes apps that won't open, crash on launch, or are broken.
"""
import asyncio
import logging

import psutil

log = logging.getLogger("repair.app")


async def fix_app_wont_open(app_name: str, ws) -> dict:
    from core import streamer
    from repair import installer
    from repair.cleaner import clear_app_cache

    await streamer.stream_step(ws, f"Diagnosing why {app_name} won't open…")
    steps_tried = []

    # 1. Kill stuck/zombie process
    killed = 0
    for proc in psutil.process_iter(["name", "pid"]):
        try:
            if app_name.lower() in proc.info["name"].lower():
                proc.kill()
                killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    if killed:
        await streamer.stream_step(ws, f"Cleared stuck {app_name} process — trying fresh start")
        await asyncio.sleep(2)
        steps_tried.append("killed_stuck")

    # 2. Clear app cache
    await streamer.stream_step(ws, f"Clearing {app_name} cache…")
    await clear_app_cache(app_name, ws)
    steps_tried.append("cleared_cache")

    # 3. Check crash log for missing dependency
    crash_log = await get_app_crash_log(app_name)
    if crash_log:
        from repair.installer import fix_missing_dependency
        await streamer.stream_step(ws, "Checking for missing components…")
        await fix_missing_dependency(crash_log, ws)
        steps_tried.append("fixed_dependency")

    # 4. Repair / force-reinstall via package manager
    await streamer.stream_step(ws, f"Repairing {app_name} installation…")
    await repair_app_installation(app_name, ws)
    steps_tried.append("repaired")

    # 5. Update the app
    await installer.update_specific_software(app_name, ws)
    steps_tried.append("updated")

    await streamer.stream_step(ws, f"✓ Repair complete — try opening {app_name} now")
    return {"status": "ok", "steps": steps_tried}


async def get_app_crash_log(app_name: str) -> str:
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    try:
        if os_type == "windows":
            cmd = f"""powershell -Command "
Get-WinEvent -LogName Application -ErrorAction SilentlyContinue |
Where-Object {{ $_.LevelDisplayName -eq 'Error' -and $_.Message -like '*{app_name}*' }} |
Select-Object -First 3 Message | Format-List
" """
            return await shell.run(cmd, timeout=15)
        elif os_type == "macos":
            return await shell.run(
                f'log show --last 1h --predicate \'process == "{app_name}"\' --style compact 2>/dev/null | tail -10',
                timeout=10,
            )
        else:
            return await shell.run(f"journalctl -u {app_name} --since '1 hour ago' --no-pager 2>/dev/null | tail -10", timeout=10)
    except Exception:
        return ""


async def repair_app_installation(app_name: str, ws) -> dict:
    from utils import shell
    from utils.platform import get_os, get_package_manager

    os_type = get_os()
    pkg     = get_package_manager()

    if os_type == "windows":
        await shell.run_with_streaming(
            f'winget install "{app_name}" --force --silent --accept-source-agreements --accept-package-agreements',
            ws, timeout=300,
        )
    elif os_type == "macos":
        await shell.run_with_streaming(f"brew reinstall {app_name.lower()} 2>/dev/null", ws, timeout=300)
    else:
        await shell.run_with_streaming(
            f"sudo {pkg['manager']} install --reinstall -y {app_name.lower()} 2>/dev/null", ws, timeout=120
        )
    return {"status": "ok"}


async def force_uninstall(app_name: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os
    import os, send2trash

    await streamer.stream_step(ws, f"Force removing {app_name}…")
    os_type = get_os()

    if os_type == "windows":
        await shell.run(f'winget uninstall "{app_name}" --silent --force', timeout=60)
        await shell.run(
            f'powershell -Command "$app = Get-WmiObject -Class Win32_Product | Where-Object {{$_.Name -like \'*{app_name}*\'}}; if ($app) {{$app.Uninstall()}}"',
            timeout=30,
        )
        for leftover in [
            f"C:\\Program Files\\{app_name}",
            f"C:\\Program Files (x86)\\{app_name}",
            os.path.expanduser(f"~\\AppData\\Local\\{app_name}"),
            os.path.expanduser(f"~\\AppData\\Roaming\\{app_name}"),
        ]:
            if os.path.exists(leftover):
                try:
                    send2trash.send2trash(leftover)
                    await streamer.stream_step(ws, f"Removed leftover: {leftover}")
                except Exception:
                    pass

    elif os_type == "macos":
        await shell.run(f"brew uninstall --force {app_name.lower()} 2>/dev/null", timeout=60)

    else:
        from utils.platform import get_package_manager
        pkg = get_package_manager()
        await shell.run(f"sudo {pkg['manager']} remove -y {app_name.lower()} 2>/dev/null", timeout=60)

    await streamer.stream_step(ws, f"✓ {app_name} removed")
    return {"status": "ok"}

