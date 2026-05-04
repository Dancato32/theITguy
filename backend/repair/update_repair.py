"""
Update repair — fixes stuck Windows Update, rollback bad updates.
"""
import logging
log = logging.getLogger("repair.update")


async def fix_stuck_windows_update(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    if get_os() != "windows":
        await streamer.stream_step(ws, "Windows Update repair is Windows-only")
        return {"status": "not_applicable"}

    await streamer.stream_step(ws, "Fixing stuck Windows Update…")

    steps = [
        ("net stop wuauserv",   "Stopping Windows Update service…"),
        ("net stop cryptSvc",   "Stopping Cryptographic service…"),
        ("net stop bits",       "Stopping BITS service…"),
        ("net stop msiserver",  "Stopping Windows Installer…"),
        (r'rmdir /s /q "C:\Windows\SoftwareDistribution\Download"', "Clearing update cache…"),
        (r'rmdir /s /q "C:\Windows\System32\catroot2"', "Clearing catalog cache…"),
        ("netsh winsock reset", "Resetting network socket…"),
        ("netsh int ip reset",  "Resetting IP configuration…"),
        ("net start wuauserv",  "Restarting Windows Update…"),
        ("net start cryptSvc",  "Restarting Cryptographic service…"),
        ("net start bits",      "Restarting BITS service…"),
        ("net start msiserver", "Restarting Windows Installer…"),
    ]

    for cmd, msg in steps:
        await streamer.stream_step(ws, msg)
        await shell.run(f'powershell -Command "{cmd}"', timeout=30)

    await streamer.stream_step(ws, "✓ Windows Update reset — try running Windows Update again")
    return {"status": "ok"}


async def rollback_bad_update(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    if get_os() != "windows":
        await streamer.stream_step(ws, "Update rollback is Windows-only")
        return {"status": "not_applicable"}

    updates = await shell.run(
        r'powershell -Command "Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 10 HotFixID, Description, InstalledOn | ConvertTo-Json"',
        timeout=20,
    )
    confirmed = await streamer.request_confirmation(ws, {
        "title": "Roll back recent Windows update?",
        "explanation": "I can remove the most recently installed Windows update. Useful if something broke after an update.",
        "detail": updates[:500],
        "warning": "Your computer will need to restart.",
        "button": "Roll Back Update",
    })
    if not confirmed:
        return {"status": "cancelled"}

    kb_out = await shell.run(
        r'powershell -Command "Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1 -ExpandProperty HotFixID"',
        timeout=10,
    )
    kb = kb_out.strip().replace("KB", "")
    if kb:
        await streamer.stream_step(ws, f"Rolling back KB{kb}…")
        await shell.run_with_streaming(f"wusa /uninstall /kb:{kb} /quiet /norestart", ws, timeout=300)
        await streamer.stream_step(ws, "✓ Update rolled back — restart to complete")
    return {"status": "ok"}

