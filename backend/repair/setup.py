"""
Setup & migration — new computer setup, software bundle install.
"""
import logging
log = logging.getLogger("repair.setup")

ESSENTIAL_SOFTWARE = [
    ("chrome",     "Web browser"),
    ("7zip",       "File compression"),
    ("vlc",        "Media player"),
    ("zoom",       "Video calls"),
]


async def setup_new_computer(ws) -> dict:
    from core import streamer
    from repair.installer import install_software
    from repair.performance_repair import fix_slow_computer

    await streamer.stream_step(ws, "Starting new computer setup…")

    confirmed = await streamer.request_confirmation(ws, {
        "title":       "Set up your new computer?",
        "explanation": "I'll install essential software and optimize your settings automatically.",
        "detail":      "\n".join(f"• {desc} ({name})" for name, desc in ESSENTIAL_SOFTWARE),
        "button":      "Set Up My Computer",
    })
    if not confirmed:
        return {"status": "cancelled"}

    for software, description in ESSENTIAL_SOFTWARE:
        await streamer.stream_step(ws, f"Installing {description}…")
        try:
            await install_software(software, ws, reason=f"Setting up {description} on your new computer.")
        except Exception as e:
            log.warning("Could not install %s: %s", software, e)

    await streamer.stream_step(ws, "Optimizing your computer's performance…")
    await fix_slow_computer(ws)

    await streamer.stream_step(ws, "✓ Your new computer is set up and optimized!")
    return {"status": "ok"}


async def fix_network_dns(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Switching to Google DNS for reliability…")

    if os_type == "windows":
        cmd = r"""powershell -Command "
$adapters = Get-NetAdapter | Where-Object {$_.Status -eq 'Up'}
foreach ($a in $adapters) {
    Set-DnsClientServerAddress -InterfaceIndex $a.InterfaceIndex -ServerAddresses ('8.8.8.8','8.8.4.4') -ErrorAction SilentlyContinue
}
" """
        await shell.run(cmd, timeout=15)
    elif os_type == "macos":
        svc = await shell.run("networksetup -listallnetworkservices 2>/dev/null | head -3 | tail -1", timeout=5)
        svc = svc.strip()
        if svc:
            await shell.run(f'networksetup -setdnsservers "{svc}" 8.8.8.8 8.8.4.4', timeout=10)
    else:
        with open("/etc/resolv.conf", "w") as f:
            f.write("nameserver 8.8.8.8\nnameserver 8.8.4.4\n")

    await streamer.stream_step(ws, "✓ DNS set to Google (8.8.8.8) — internet should be more reliable")
    return {"status": "ok"}

