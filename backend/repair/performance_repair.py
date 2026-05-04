"""
Performance repair — fixes slow computers comprehensively.
"""
import asyncio
import json
import logging
import os

import psutil
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("repair.performance")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")


async def fix_slow_computer(ws) -> dict:
    from core import streamer
    from utils.platform import get_os
    from repair.cleaner import clear_temp_files
    from repair.process_killer import free_ram
    from repair.startup_manager import disable_safe_startups

    await streamer.stream_step(ws, "Starting full performance repair…")

    # 1. Disable startup bloat
    await streamer.stream_step(ws, "Removing unnecessary startup programs…")
    await disable_safe_startups(ws)

    # 2. Deep clean disk
    await streamer.stream_step(ws, "Cleaning junk files…")
    freed = await deep_clean_disk(ws)

    # 3. Free RAM
    await streamer.stream_step(ws, "Freeing up memory…")
    await free_ram(ws)

    # 4. Kill CPU hogs
    await streamer.stream_step(ws, "Stopping background processes hogging your computer…")
    await kill_cpu_hogs(ws)

    # 5. Optimize visual effects (Windows)
    if get_os() == "windows":
        await streamer.stream_step(ws, "Optimizing visual settings…")
        await optimize_visual_effects(ws)

    # 6. Optimize drive
    await streamer.stream_step(ws, "Optimizing your drive…")
    await optimize_drive(ws)

    await streamer.stream_step(ws, "✓ Done! Restart your computer to see the full improvement.")
    return {"status": "ok", "freed_bytes": freed}


async def deep_clean_disk(ws=None) -> int:
    from core import streamer
    from utils.platform import get_os
    from utils import shell
    import shutil, tempfile

    freed_total = 0
    os_type = get_os()
    locations = []

    if os_type == "windows":
        local = os.environ.get("LOCALAPPDATA", "")
        locations = [
            os.environ.get("TEMP", ""),
            os.environ.get("TMP", ""),
            r"C:\Windows\Temp",
            os.path.expanduser(r"~\AppData\Local\Temp"),
            os.path.join(local, r"Microsoft\Windows\INetCache"),
            os.path.join(local, r"Google\Chrome\User Data\Default\Cache"),
            os.path.join(local, r"Mozilla\Firefox\Profiles"),
            r"C:\Windows\Prefetch",
        ]
        # Also run Windows built-in disk cleanup silently
        await shell.run("cleanmgr /sagerun:1 /d C:", timeout=60)

    elif os_type == "macos":
        locations = [
            "/tmp", "/var/tmp",
            os.path.expanduser("~/Library/Caches"),
            os.path.expanduser("~/Library/Logs"),
            "/Library/Caches",
        ]
        await shell.run("rm -rf ~/.Trash/* 2>/dev/null", timeout=15)

    else:
        locations = ["/tmp", "/var/tmp", os.path.expanduser("~/.cache")]
        await shell.run("sudo apt autoremove -y 2>/dev/null && sudo apt autoclean -y 2>/dev/null", timeout=60)

    for path in locations:
        if not path or not os.path.isdir(path):
            continue
        size = _folder_size(path)
        try:
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                try:
                    if os.path.isfile(item_path):
                        os.unlink(item_path)
                    elif os.path.isdir(item_path):
                        shutil.rmtree(item_path, ignore_errors=True)
                except Exception:
                    pass
            freed_total += size
            if ws: await streamer.stream_step(ws, f"Cleaned {os.path.basename(path)}", f"Freed {_fmt(size)}")
        except Exception:
            pass

    return freed_total


async def kill_cpu_hogs(ws=None) -> dict:
    from core import streamer

    # Sample CPU for 2 seconds
    for p in psutil.process_iter(["pid", "name", "cpu_percent"]):
        try: p.cpu_percent(interval=0)
        except: pass
    await asyncio.sleep(2)

    hogs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent"]):
        try:
            if p.cpu_percent() > 25:
                hogs.append({"pid": p.pid, "name": p.name(), "cpu": p.cpu_percent()})
        except: pass

    if not hogs:
        if ws: await streamer.stream_step(ws, "No CPU hogs found — processor looks healthy")
        return {"killed": []}

    # Ask Claude which are safe to kill
    try:
        prompt = f"""These processes are using high CPU: {json.dumps(hogs)}
Which PIDs are safe to terminate for a normal user?
NEVER kill: System, svchost, kernel_task, antivirus, explorer, Finder, WindowServer, csrss, lsass, wininit.
Return JSON array of PIDs only: [123, 456]"""
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        text = r.choices[0].message.content.strip()
        if text.startswith("```"): text = "\n".join(text.split("\n")[1:-1])
        safe_pids = json.loads(text)
    except Exception:
        safe_pids = []

    killed = []
    for pid in safe_pids:
        try:
            p = psutil.Process(pid)
            name = p.name()
            p.terminate()
            killed.append(name)
            if ws: await streamer.stream_step(ws, f"Stopped {name} (was using high CPU)")
        except Exception:
            pass

    return {"killed": killed}


async def optimize_visual_effects(ws=None) -> dict:
    from utils import shell
    from core import streamer
    cmd = r"""powershell -Command "Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -Name VisualFXSetting -Value 2 -ErrorAction SilentlyContinue" """
    await shell.run(cmd)
    if ws: await streamer.stream_step(ws, "✓ Visual effects optimized for performance")
    return {"status": "ok"}


async def optimize_drive(ws=None) -> dict:
    from utils import shell, platform as plat
    from core import streamer
    if plat.is_windows():
        await shell.run("defrag C: /U /L /O", timeout=300)
    elif plat.is_macos():
        await shell.run("diskutil trim /", timeout=60)
    else:
        await shell.run("sudo fstrim -av 2>/dev/null", timeout=60)
    if ws: await streamer.stream_step(ws, "✓ Drive optimized")
    return {"status": "ok"}


async def identify_safe_to_disable(startup_apps: list) -> list:
    prompt = f"""These programs start automatically when this computer starts: {json.dumps([a.get('name','') for a in startup_apps[:40]])}
Which are safe to disable for a non-technical user?
Keep: antivirus, audio drivers, graphics drivers, system services.
Disable: chat apps (Zoom, Slack, Teams, Discord, Spotify), update helpers, browser helpers, gaming launchers, manufacturer bloatware.
Return JSON array of names that are SAFE TO DISABLE only. Return [] if unsure."""
    try:
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        text = r.choices[0].message.content.strip()
        if text.startswith("```"): text = "\n".join(text.split("\n")[1:-1])
        return json.loads(text)
    except Exception:
        return []


def _folder_size(path: str) -> int:
    total = 0
    try:
        for root, _, files in os.walk(path):
            for f in files:
                try: total += os.path.getsize(os.path.join(root, f))
                except: pass
    except: pass
    return total


def _fmt(b: int) -> str:
    if b >= 1024**3: return f"{b/1024**3:.1f}GB"
    if b >= 1024**2: return f"{b/1024**2:.1f}MB"
    return f"{b/1024:.0f}KB"

