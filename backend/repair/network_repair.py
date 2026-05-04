"""
Network repair — flush DNS, reset adapter, renew IP, fix WiFi.
"""
import logging
import platform

log = logging.getLogger("network_repair")


async def flush_dns(ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    if ws: await streamer.stream_step(ws, "Flushing DNS cache…")

    if system == "Windows":
        await shell.run("ipconfig /flushdns")
    elif system == "Darwin":
        await shell.run("sudo dscacheutil -flushcache && sudo killall -HUP mDNSResponder")
    else:
        await shell.run("sudo systemd-resolve --flush-caches 2>/dev/null || sudo resolvectl flush-caches 2>/dev/null")

    if ws: await streamer.stream_step(ws, "✓ DNS cache cleared — websites should load faster now")
    return {"status": "ok"}


async def reset_adapter(ws=None) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    if ws: await streamer.stream_step(ws, "Resetting network connection…")

    if system == "Windows":
        await shell.run("netsh int ip reset")
        await shell.run("netsh winsock reset")
        await shell.run("ipconfig /release")
        await shell.run("ipconfig /renew")
        await shell.run("ipconfig /flushdns")
    elif system == "Darwin":
        # Toggle network interface
        iface = await shell.run("route get default | grep interface | awk '{print $2}'")
        iface = iface.strip() or "en0"
        await shell.run(f"sudo ifconfig {iface} down")
        await shell.run(f"sudo ifconfig {iface} up")
    else:
        iface = await shell.run("ip route | grep default | awk '{print $5}'")
        iface = iface.strip() or "eth0"
        await shell.run(f"sudo ip link set {iface} down && sudo ip link set {iface} up")

    if ws: await streamer.stream_step(ws, "✓ Network reset — your connection should be more stable now")
    return {"status": "ok"}


async def renew_ip(ws=None) -> dict:
    from utils import shell
    system = platform.system()
    if system == "Windows":
        await shell.run("ipconfig /release && ipconfig /renew")
    elif system == "Darwin":
        iface = await shell.run("route get default | grep interface | awk '{print $2}'")
        await shell.run(f"sudo ipconfig set {iface.strip()} DHCP")
    return {"status": "ok"}


async def fix_wifi_power_management(ws=None) -> dict:
    """Prevent WiFi adapter from sleeping (Windows)."""
    from core import streamer
    from utils import shell
    if platform.system() != "Windows":
        return {"status": "not_applicable"}
    if ws: await streamer.stream_step(ws, "Fixing WiFi power settings…")
    cmd = """powershell -Command "
Get-NetAdapter -Physical | ForEach-Object {
    Set-NetAdapterPowerManagement -Name $_.Name -AllowComputerToTurnOffDevice Disabled -ErrorAction SilentlyContinue
}
" """
    await shell.run(cmd)
    if ws: await streamer.stream_step(ws, "✓ WiFi will no longer go to sleep between connections")
    return {"status": "ok"}

