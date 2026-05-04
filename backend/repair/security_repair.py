"""
Security repair — remove threats, reset hosts file, enable Defender.
"""
import logging
log = logging.getLogger("repair.security")


async def remove_threats(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Removing detected threats…")

    if os_type == "windows":
        await shell.run_with_streaming(
            r'powershell -Command "Remove-MpThreat -ErrorAction SilentlyContinue"', ws, timeout=120
        )
        await reset_hosts_file(ws)
        await enable_defender(ws)

    elif os_type == "macos":
        from diagnostic.security import detect_scareware
        found = detect_scareware()
        for name in found:
            await shell.run(f'pkill -f "{name}" 2>/dev/null', timeout=5)
            await streamer.stream_step(ws, f"Stopped {name}")

    await streamer.stream_step(ws, "✓ Threat removal complete")
    return {"status": "ok"}


async def reset_hosts_file(ws) -> dict:
    from core import streamer
    from utils.platform import get_os

    os_type = get_os()
    default_hosts = "# Hosts file\n127.0.0.1\tlocalhost\n::1\t\tlocalhost\n"

    await streamer.stream_step(ws, "Resetting hosts file…")
    try:
        if os_type == "windows":
            path = r"C:\Windows\System32\drivers\etc\hosts"
        else:
            path = "/etc/hosts"
        with open(path, "w") as f:
            f.write(default_hosts)
        await streamer.stream_step(ws, "✓ Hosts file reset — browser redirects should stop")
    except PermissionError:
        await streamer.stream_step(ws, "⚠ Need admin rights to reset hosts file")

    return {"status": "ok"}


async def enable_defender(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    if get_os() != "windows":
        return {"status": "not_applicable"}

    await shell.run(
        r'powershell -Command "Set-MpPreference -DisableRealtimeMonitoring $false; Update-MpSignature -ErrorAction SilentlyContinue"',
        timeout=60,
    )
    await streamer.stream_step(ws, "✓ Windows Defender enabled and updated")
    return {"status": "ok"}


async def run_defender_scan(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    if get_os() != "windows":
        await streamer.stream_step(ws, "Windows Defender is Windows-only")
        return {"status": "not_applicable"}

    await streamer.stream_step(ws, "Running Windows Defender quick scan…")
    await shell.run_with_streaming(
        r'powershell -Command "Start-MpScan -ScanType QuickScan"', ws, timeout=300
    )
    await streamer.stream_step(ws, "✓ Scan complete")
    return {"status": "ok"}

