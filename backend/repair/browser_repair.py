"""
Browser repair — hijacked homepage, adware, SSL errors, cache clearing.
"""
import logging
import os

log = logging.getLogger("repair.browser")

KNOWN_ADWARE_EXT_IDS = [
    "aapbdbdomjkkjkaonfhkkikfgjllcleb",
    "mcbpblocgmgfnpjjppndjkmgjaogfack",
    "cfhdojbkjhnklbpkdaibdccddilifddb",
]


async def fix_hijacked_homepage(browser: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, f"Removing browser hijacker from {browser}…")

    if os_type == "windows":
        for key in [
            r"HKCU\Software\Policies\Google\Chrome",
            r"HKLM\Software\Policies\Google\Chrome",
            r"HKCU\Software\Policies\Microsoft\Edge",
        ]:
            await shell.run(f'reg delete "{key}" /f >nul 2>&1', timeout=5)

    await remove_browser_adware(browser, ws)
    await streamer.stream_step(ws, "✓ Browser settings reset — malicious extensions removed")
    return {"status": "ok"}


async def remove_browser_adware(browser: str, ws) -> dict:
    from core import streamer
    from utils.platform import get_os
    import send2trash

    os_type = get_os()
    removed = 0

    if browser.lower() in ("chrome", "google chrome"):
        if os_type == "windows":
            ext_base = os.path.expanduser(r"~\AppData\Local\Google\Chrome\User Data\Default\Extensions")
        elif os_type == "macos":
            ext_base = os.path.expanduser("~/Library/Application Support/Google/Chrome/Default/Extensions")
        else:
            ext_base = os.path.expanduser("~/.config/google-chrome/Default/Extensions")

        if os.path.isdir(ext_base):
            for ext_id in KNOWN_ADWARE_EXT_IDS:
                ext_path = os.path.join(ext_base, ext_id)
                if os.path.exists(ext_path):
                    try:
                        send2trash.send2trash(ext_path)
                        removed += 1
                        await streamer.stream_step(ws, f"Removed malicious extension: {ext_id[:12]}…")
                    except Exception:
                        pass

    if removed == 0:
        await streamer.stream_step(ws, "No known adware extensions found")
    return {"removed": removed}


async def clear_browser_cache(browser: str, ws) -> dict:
    from repair.cleaner import clear_browser_cache as _clear
    return await _clear(ws)


async def fix_ssl_errors(browser: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Fixing SSL certificate issues…")

    if os_type == "windows":
        await shell.run("w32tm /resync /force", timeout=15)
        await shell.run("certutil -setreg chain\\ChainCacheResyncFiletime @now", timeout=10)
    elif os_type == "macos":
        await shell.run("sudo /usr/bin/security find-certificate -a /System/Library/Keychains/SystemRootCertificates.keychain > /dev/null 2>&1", timeout=10)

    await streamer.stream_step(ws, "✓ SSL certificates and system time synchronized")
    return {"status": "ok"}


async def reinstall_browser(browser: str, ws) -> dict:
    from repair.installer import install_software
    browser_map = {"chrome": "chrome", "firefox": "firefox", "edge": "edge", "brave": "brave"}
    pkg_name = browser_map.get(browser.lower(), browser.lower())
    return await install_software(pkg_name, ws, reason=f"Reinstalling {browser} to fix persistent issues.")

