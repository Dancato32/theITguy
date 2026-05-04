"""Driver repair — Windows-only driver diagnostics and updates."""
import logging
import platform

log = logging.getLogger("driver_repair")


async def check_driver_status(ws=None) -> dict:
    if platform.system() != "Windows":
        return {"status": "not_applicable"}
    from utils import shell
    out = await shell.run(
        r'powershell -Command "Get-WmiObject Win32_PnPEntity | Where-Object {$_.ConfigManagerErrorCode -ne 0} | Select-Object Name, ConfigManagerErrorCode | ConvertTo-Json"',
        timeout=15
    )
    return {"status": "ok", "output": out[:500]}


async def reinstall_driver(device_name: str, ws=None) -> dict:
    if platform.system() != "Windows":
        return {"status": "not_applicable"}
    from core import streamer
    from utils import shell
    if ws: await streamer.stream_step(ws, f"Reinstalling driver for {device_name}…")
    await shell.run(f'pnputil /remove-device "{device_name}"', timeout=30)
    await shell.run("pnputil /scan-devices", timeout=60)
    if ws: await streamer.stream_step(ws, f"✓ Driver reinstalled for {device_name}")
    return {"status": "ok"}

