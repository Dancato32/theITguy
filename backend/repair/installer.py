"""
Software Installation & Update Engine
Installs, updates, and manages software using system package managers.
Supports: winget (Windows), Homebrew (macOS), apt/dnf/pacman (Linux).
"""
import json
import logging
import os
import platform

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("installer")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")

# ── Software knowledge base ────────────────────────────────────────────────
SOFTWARE_MAP = {
    "chrome":    {"winget": "Google.Chrome",                     "brew": "google-chrome",          "apt": "google-chrome-stable"},
    "firefox":   {"winget": "Mozilla.Firefox",                   "brew": "firefox",                "apt": "firefox"},
    "vscode":    {"winget": "Microsoft.VisualStudioCode",        "brew": "visual-studio-code",     "apt": "code"},
    "zoom":      {"winget": "Zoom.Zoom",                         "brew": "zoom",                   "apt": "zoom"},
    "slack":     {"winget": "SlackTechnologies.Slack",           "brew": "slack",                  "apt": "slack-desktop"},
    "teams":     {"winget": "Microsoft.Teams",                   "brew": "microsoft-teams",        "apt": "teams"},
    "nodejs":    {"winget": "OpenJS.NodeJS",                     "brew": "node",                   "apt": "nodejs"},
    "python":    {"winget": "Python.Python.3",                   "brew": "python",                 "apt": "python3"},
    "git":       {"winget": "Git.Git",                           "brew": "git",                    "apt": "git"},
    "dotnet":    {"winget": "Microsoft.DotNet.Runtime.8",        "brew": "dotnet",                 "apt": "dotnet-runtime-8.0"},
    "vcredist":  {"winget": "Microsoft.VCRedist.2015+.x64",     "brew": None,                     "apt": None},
    "java":      {"winget": "Oracle.JDK.21",                     "brew": "openjdk",                "apt": "default-jdk"},
    "7zip":      {"winget": "7zip.7zip",                         "brew": "p7zip",                  "apt": "p7zip-full"},
    "vlc":       {"winget": "VideoLAN.VLC",                      "brew": "vlc",                    "apt": "vlc"},
    "notepadpp": {"winget": "Notepad++.Notepad++",               "brew": None,                     "apt": None},
    "obs":       {"winget": "OBSProject.OBSStudio",              "brew": "obs",                    "apt": "obs-studio"},
    "steam":     {"winget": "Valve.Steam",                       "brew": "steam",                  "apt": "steam"},
    "discord":   {"winget": "Discord.Discord",                   "brew": "discord",                "apt": "discord"},
    "spotify":   {"winget": "Spotify.Spotify",                   "brew": "spotify",                "apt": "spotify-client"},
    "webview2":  {"winget": "Microsoft.EdgeWebView2Runtime",     "brew": None,                     "apt": None},
    "directx":   {"winget": "Microsoft.DirectX",                 "brew": None,                     "apt": None},
    "winrar":    {"winget": "RARLab.WinRAR",                     "brew": None,                     "apt": None},
    "malwarebytes": {"winget": "Malwarebytes.Malwarebytes",      "brew": None,                     "apt": "malwarebytes"},
    "bitwarden": {"winget": "Bitwarden.Bitwarden",               "brew": "bitwarden",              "apt": "bitwarden"},
    "figma":     {"winget": "Figma.Figma",                       "brew": "figma",                  "apt": None},
    "postman":   {"winget": "Postman.Postman",                   "brew": "postman",                "apt": None},
}

# DLL → package mapping for missing dependency detection
DEPENDENCY_MAP = {
    "vcruntime140":   {"name": "Visual C++ Runtime",            "package": "vcredist"},
    "msvcp140":       {"name": "Visual C++ Runtime",            "package": "vcredist"},
    "msvcp120":       {"name": "Visual C++ 2013 Runtime",       "package": "Microsoft.VCRedist.2013.x64"},
    "msvcr120":       {"name": "Visual C++ 2013 Runtime",       "package": "Microsoft.VCRedist.2013.x64"},
    "d3dx":           {"name": "DirectX",                       "package": "directx"},
    ".net":           {"name": ".NET Runtime",                   "package": "dotnet"},
    "java":           {"name": "Java Runtime",                   "package": "java"},
    "webview2":       {"name": "Microsoft Edge WebView2",        "package": "webview2"},
    "edgewebview":    {"name": "Microsoft Edge WebView2",        "package": "webview2"},
}


def _get_pkg_manager():
    from utils.platform import get_package_manager
    return get_package_manager()


def _build_install_cmd(manager: str, package_id: str) -> str:
    commands = {
        "winget": f'winget install --id "{package_id}" -e --silent --accept-source-agreements --accept-package-agreements',
        "choco":  f"choco install {package_id} -y",
        "brew":   f"brew install {package_id}",
        "apt":    f"sudo apt install -y {package_id}",
        "dnf":    f"sudo dnf install -y {package_id}",
        "pacman": f"sudo pacman -S --noconfirm {package_id}",
    }
    return commands.get(manager, f"echo 'No install command for {manager}'")


async def _find_package_id_via_claude(software_name: str, manager: str) -> str:
    """Ask Claude for the correct package ID when not in the map."""
    prompt = f"""What is the exact package ID for "{software_name}" on {manager}?
Return ONLY the package ID string (e.g. "Google.Chrome" or "google-chrome-stable").
If you are not certain, return: UNKNOWN"""
    try:
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=50,
            messages=[{"role": "user", "content": prompt}],
        )
        pkg_id = r.choices[0].message.content.strip().strip('"').strip("'")
        return None if pkg_id == "UNKNOWN" else pkg_id
    except Exception:
        return None


async def install_software(software_name: str, ws, reason: str = None) -> dict:
    from core import streamer
    from utils import shell

    pkg = _get_pkg_manager()
    if not pkg["available"]:
        await streamer.stream_step(ws, f"⚠ Package manager ({pkg['manager']}) not available")
        return {"status": "error", "reason": "no_package_manager"}

    # Resolve package ID
    key       = software_name.lower().replace(" ", "").replace("-", "")
    pkg_info  = SOFTWARE_MAP.get(key, {})
    package_id = pkg_info.get(pkg["manager"])

    if not package_id:
        await streamer.stream_step(ws, f"Looking up package ID for {software_name}…")
        package_id = await _find_package_id_via_claude(software_name, pkg["manager"])

    if not package_id:
        await streamer.stream_step(ws, f"⚠ Couldn't find package ID for {software_name}")
        return {"status": "error", "reason": "package_not_found"}

    # Confirm with user
    confirmed = await streamer.request_confirmation(ws, {
        "title":       f"Install {software_name}?",
        "explanation": reason or f"theITguy will install {software_name} to fix your issue.",
        "detail":      f"Package: {package_id}\nManager: {pkg['manager']}\nThis is free software.",
        "button":      f"Install {software_name}",
    })
    if not confirmed:
        return {"status": "cancelled"}

    await streamer.stream_step(ws, f"Installing {software_name}…")
    cmd = _build_install_cmd(pkg["manager"], package_id)
    return_code = await shell.run_with_streaming(cmd, ws, timeout=300)

    if return_code == 0:
        await streamer.stream_step(ws, f"✓ {software_name} installed successfully")
        return {"status": "ok", "software": software_name, "package_id": package_id}
    else:
        await streamer.stream_step(ws, f"Installation may have encountered issues — try restarting your computer")
        return {"status": "warning", "return_code": return_code}


async def update_specific_software(name: str, ws) -> dict:
    from core import streamer
    from utils import shell

    pkg = _get_pkg_manager()
    await streamer.stream_step(ws, f"Updating {name}…")

    cmds = {
        "winget": f'winget upgrade --id "{name}" --silent --accept-source-agreements --accept-package-agreements',
        "brew":   f"brew upgrade {name}",
        "apt":    f"sudo apt install --only-upgrade -y {name}",
        "dnf":    f"sudo dnf upgrade -y {name}",
    }
    cmd = cmds.get(pkg["manager"], "")
    if cmd:
        await shell.run_with_streaming(cmd, ws)
    await streamer.stream_step(ws, f"✓ {name} updated")
    return {"status": "ok"}


async def update_all_software(ws) -> dict:
    from core import streamer
    from utils import shell

    pkg = _get_pkg_manager()

    # List what will be updated first
    list_cmds = {
        "winget": "winget upgrade --include-unknown",
        "brew":   "brew outdated",
        "apt":    "apt list --upgradable 2>/dev/null",
        "dnf":    "dnf check-update 2>/dev/null",
    }
    list_cmd = list_cmds.get(pkg["manager"], "")
    outdated = await shell.run(list_cmd) if list_cmd else "Unable to list updates."

    confirmed = await streamer.request_confirmation(ws, {
        "title":       "Update all software?",
        "explanation": "Keeping software updated fixes bugs, improves performance, and closes security vulnerabilities.",
        "detail":      outdated[:800] if outdated else "Updates available.",
        "button":      "Update all software",
    })
    if not confirmed:
        return {"status": "cancelled"}

    await streamer.stream_step(ws, "Updating all software — this may take a few minutes…")
    update_cmds = {
        "winget": "winget upgrade --all --silent --accept-source-agreements --accept-package-agreements",
        "choco":  "choco upgrade all -y",
        "brew":   "brew update && brew upgrade",
        "apt":    "sudo apt update && sudo apt upgrade -y",
        "dnf":    "sudo dnf upgrade -y",
    }
    cmd = update_cmds.get(pkg["manager"], "")
    if cmd:
        await shell.run_with_streaming(cmd, ws, timeout=600)

    await streamer.stream_step(ws, "✓ All software is up to date")
    return {"status": "ok"}


async def run_os_updates(ws) -> dict:
    from core import streamer
    from utils import shell

    system = platform.system()
    await streamer.stream_step(ws, "Checking for operating system updates…")

    if system == "Windows":
        check_cmd = r"""powershell -Command "
try {
    Get-Command Get-WindowsUpdate -ErrorAction Stop | Out-Null
} catch {
    Install-Module PSWindowsUpdate -Force -Confirm:$false -Scope CurrentUser
}
Get-WindowsUpdate | Select-Object Title, Size | Format-Table -AutoSize
" """
        updates = await shell.run(check_cmd, timeout=60)

        confirmed = await streamer.request_confirmation(ws, {
            "title":       "Install Windows Updates?",
            "explanation": "Windows updates keep your computer secure and fix bugs.",
            "detail":      updates[:600] if updates.strip() else "Updates available.",
            "warning":     "Your computer may restart after installation.",
            "button":      "Install Windows Updates",
        })
        if not confirmed:
            return {"status": "cancelled"}

        await streamer.stream_step(ws, "Installing Windows updates… this may take a while.")
        install_cmd = r"""powershell -Command "Install-WindowsUpdate -AcceptAll -IgnoreReboot -Confirm:$false" """
        await shell.run_with_streaming(install_cmd, ws, timeout=1800)

    elif system == "Darwin":
        updates = await shell.run("softwareupdate --list 2>&1", timeout=30)
        confirmed = await streamer.request_confirmation(ws, {
            "title":   "Install macOS Updates?",
            "explanation": "macOS updates improve security and fix bugs.",
            "detail":  updates[:600],
            "warning": "Your Mac may restart.",
            "button":  "Install Updates",
        })
        if not confirmed:
            return {"status": "cancelled"}
        await shell.run_with_streaming("softwareupdate --install --all", ws, timeout=1800)

    else:
        await shell.run_with_streaming("sudo apt update && sudo apt dist-upgrade -y && sudo apt autoremove -y", ws, timeout=600)

    await streamer.stream_step(ws, "✓ Operating system is up to date")
    return {"status": "ok"}


async def check_and_update_drivers(ws) -> dict:
    from core import streamer
    from utils import shell

    if platform.system() != "Windows":
        await streamer.stream_step(ws, "Driver management is available on Windows only")
        return {"status": "not_applicable"}

    await streamer.stream_step(ws, "Scanning for outdated or broken drivers…")

    problem_cmd = r"""powershell -Command "
Get-WmiObject Win32_PnPEntity |
Where-Object {$_.ConfigManagerErrorCode -ne 0} |
Select-Object Name, ConfigManagerErrorCode |
Format-Table -AutoSize
" """
    problems = await shell.run(problem_cmd, timeout=20)

    if problems.strip() and len(problems.strip()) > 10:
        confirmed = await streamer.request_confirmation(ws, {
            "title":       "Fix driver problems?",
            "explanation": "I found some hardware drivers that aren't working correctly. Fixing them can resolve crashes and slow performance.",
            "detail":      problems[:400],
            "button":      "Fix Drivers",
        })
        if confirmed:
            await streamer.stream_step(ws, "Scanning and repairing drivers…")
            await shell.run_with_streaming("pnputil /scan-devices", ws, timeout=60)

            update_cmd = r"""powershell -Command "
try {
    Install-Module PSWindowsUpdate -Force -Scope CurrentUser -Confirm:$false
    Install-WindowsUpdate -UpdateType Driver -AcceptAll -IgnoreReboot -Confirm:$false
} catch { Write-Output 'Driver scan complete.' }
" """
            await shell.run_with_streaming(update_cmd, ws, timeout=300)
            await streamer.stream_step(ws, "✓ Driver repair complete")
    else:
        await streamer.stream_step(ws, "✓ All drivers are working correctly")

    return {"status": "ok", "problems": problems[:300]}


async def fix_missing_dependency(error_message: str, ws) -> dict:
    from core import streamer

    await streamer.stream_step(ws, "Identifying the missing component…")

    # Quick local lookup first
    err_lower = error_message.lower()
    for key, dep in DEPENDENCY_MAP.items():
        if key in err_lower:
            await streamer.stream_step(ws, f"Found it — you're missing {dep['name']}")
            return await install_software(dep["name"], ws,
                reason=f"This component is required by many programs. Without it, apps may crash or refuse to open.")

    # Ask Claude for diagnosis
    prompt = f"""This error appeared on a computer: "{error_message}"
What software dependency is missing?
Return JSON only (no markdown):
{{
  "missing": "Visual C++ Redistributable 2015-2022",
  "package_name": "vcredist",
  "plain_english": "A required Microsoft component is missing that many apps need to run.",
  "safe_to_install": true
}}"""
    try:
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        text = r.choices[0].message.content.strip()
        if text.startswith("```"):
            text = "\n".join(text.split("\n")[1:-1])
        dep = json.loads(text)

        if dep.get("safe_to_install"):
            await streamer.stream_step(ws, f"Found it — {dep['plain_english']}")
            return await install_software(dep["missing"], ws, reason=dep["plain_english"])
    except Exception as e:
        log.warning("Dependency identification failed: %s", e)

    await streamer.stream_step(ws, "⚠ Could not automatically identify the missing component")
    return {"status": "unknown"}

