"""Startup program diagnostic — Windows/macOS/Linux."""
import platform
import subprocess


def check() -> list:
    os_type = platform.system()
    try:
        if os_type == "Windows":
            return _windows_startups()
        elif os_type == "Darwin":
            return _macos_startups()
        else:
            return _linux_startups()
    except Exception as e:
        return [{"name": f"Error reading startup: {e}", "enabled": True}]


def _windows_startups() -> list:
    results = []
    # HKCU Run key
    try:
        import winreg
        for hive, path in [
            (winreg.HKEY_CURRENT_USER,  r"Software\Microsoft\Windows\CurrentVersion\Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        ]:
            try:
                key = winreg.OpenKey(hive, path)
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(key, i)
                        results.append({"name": name, "command": val, "enabled": True, "source": "registry"})
                        i += 1
                    except OSError:
                        break
            except OSError:
                pass
    except ImportError:
        pass

    # Task Manager startup via WMIC
    try:
        out = subprocess.run(
            ["wmic", "startup", "get", "Caption,Command", "/format:csv"],
            capture_output=True, text=True, timeout=10
        )
        for line in out.stdout.strip().splitlines()[1:]:
            parts = line.split(",")
            if len(parts) >= 3 and parts[1].strip():
                results.append({"name": parts[1].strip(), "command": parts[2].strip() if len(parts) > 2 else "", "enabled": True, "source": "wmic"})
    except Exception:
        pass

    return results


def _macos_startups() -> list:
    import os, plistlib
    results = []
    dirs = [
        os.path.expanduser("~/Library/LaunchAgents"),
        "/Library/LaunchAgents",
        "/Library/LaunchDaemons",
    ]
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if f.endswith(".plist"):
                try:
                    with open(os.path.join(d, f), "rb") as fh:
                        pl = plistlib.load(fh)
                    results.append({
                        "name":    pl.get("Label", f),
                        "command": str(pl.get("ProgramArguments", "")),
                        "enabled": not pl.get("Disabled", False),
                        "source":  d,
                    })
                except Exception:
                    results.append({"name": f, "enabled": True, "source": d})
    return results


def _linux_startups() -> list:
    import os
    results = []
    autostart_dir = os.path.expanduser("~/.config/autostart")
    if os.path.isdir(autostart_dir):
        for f in os.listdir(autostart_dir):
            if f.endswith(".desktop"):
                results.append({"name": f.replace(".desktop", ""), "enabled": True, "source": autostart_dir})
    return results

