"""
Hardware & peripheral repair — printer, USB, sound, webcam.
"""
import logging
log = logging.getLogger("repair.hardware")


async def fix_printer(printer_name: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Fixing printer…")

    if os_type == "windows":
        for cmd, msg in [
            ("net stop spooler",  "Stopping print service…"),
            (r'del /Q /F /S "%systemroot%\System32\spool\PRINTERS\*"', "Clearing print queue…"),
            ("net start spooler", "Restarting print service…"),
        ]:
            await streamer.stream_step(ws, msg)
            await shell.run(f'powershell -Command "{cmd}"', timeout=15)
        await streamer.stream_step(ws, "✓ Printer service reset — try printing again")

    elif os_type == "macos":
        await shell.run("sudo launchctl stop org.cups.cupsd && sudo launchctl start org.cups.cupsd", timeout=10)
        await streamer.stream_step(ws, "✓ Print service restarted")

    else:
        await shell.run("sudo systemctl restart cups", timeout=10)
        await streamer.stream_step(ws, "✓ CUPS print service restarted")

    return {"status": "ok"}


async def fix_usb_not_recognized(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Fixing USB recognition…")

    if os_type == "windows":
        await shell.run(
            r'powershell -Command "powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0"',
            timeout=10,
        )
        await shell.run(
            r'powershell -Command "Get-PnpDevice -Class USB | Where-Object {$_.Status -eq \"Error\"} | Disable-PnpDevice -Confirm:$false; Get-PnpDevice -Class USB | Where-Object {$_.Status -eq \"Error\"} | Enable-PnpDevice -Confirm:$false"',
            timeout=20,
        )
        await streamer.stream_step(ws, "✓ USB controllers reset — unplug and replug your device")

    elif os_type == "macos":
        await shell.run("sudo kextunload -b com.apple.iokit.IOUSBFamily 2>/dev/null; sudo kextload -b com.apple.iokit.IOUSBFamily 2>/dev/null", timeout=10)
        await streamer.stream_step(ws, "✓ USB subsystem restarted")

    return {"status": "ok"}


async def fix_no_sound(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Restarting audio service…")

    if os_type == "windows":
        for cmd in ["net stop audiosrv", "net stop AudioEndpointBuilder", "net start audiosrv", "net start AudioEndpointBuilder"]:
            await shell.run(f'powershell -Command "{cmd}"', timeout=10)
        await shell.run(
            r'powershell -Command "Get-PnpDevice -Class Media | Disable-PnpDevice -Confirm:$false; Start-Sleep 2; Get-PnpDevice -Class Media | Enable-PnpDevice -Confirm:$false"',
            timeout=15,
        )
    elif os_type == "macos":
        await shell.run("sudo killall coreaudiod", timeout=5)
    else:
        await shell.run("pulseaudio --kill 2>/dev/null; pulseaudio --start 2>/dev/null", timeout=10)

    await streamer.stream_step(ws, "✓ Audio restarted — if still no sound, try restarting your computer")
    return {"status": "ok"}


async def fix_webcam_not_detected(app_name: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Fixing camera detection…")

    if os_type == "windows":
        privacy = await shell.run(
            r'powershell -Command "Get-ItemProperty -Path HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam -ErrorAction SilentlyContinue | Select-Object Value"',
            timeout=10,
        )
        if "Deny" in privacy:
            await shell.run(
                r'powershell -Command "Set-ItemProperty -Path HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam -Name Value -Value Allow"',
                timeout=10,
            )
            await streamer.stream_step(ws, "Camera access was blocked — enabled it")

        await shell.run(
            r'powershell -Command "Get-PnpDevice -Class Camera | Disable-PnpDevice -Confirm:$false; Start-Sleep 2; Get-PnpDevice -Class Camera | Enable-PnpDevice -Confirm:$false"',
            timeout=15,
        )

    await streamer.stream_step(ws, "✓ Camera driver reset — try opening your camera app again")
    return {"status": "ok"}


async def fix_screen_flickering(ws) -> dict:
    from core import streamer
    from repair.installer import check_and_update_drivers
    await streamer.stream_step(ws, "Checking display drivers for screen flickering…")
    await check_and_update_drivers(ws)
    await streamer.stream_step(ws, "✓ Display drivers updated — restart to apply changes")
    return {"status": "ok"}

