"""System error log parser — Windows Event Log / macOS syslog / Linux journald."""
import platform
import subprocess
from datetime import datetime, timedelta


def check(hours: int = 24) -> list:
    os_type = platform.system()
    try:
        if os_type == "Windows":
            return _windows_errors(hours)
        elif os_type == "Darwin":
            return _macos_errors(hours)
        else:
            return _linux_errors(hours)
    except Exception as e:
        return [{"source": "error_parser", "message": str(e), "severity": "info"}]


def _windows_errors(hours: int) -> list:
    results = []
    try:
        script = f"""
Get-WinEvent -LogName System,Application -MaxEvents 200 |
Where-Object {{
    $_.LevelDisplayName -in @('Error','Critical') -and
    $_.TimeCreated -gt (Get-Date).AddHours(-{hours})
}} |
Select-Object TimeCreated, LevelDisplayName, Message, ProviderName |
ConvertTo-Json -Depth 1 -Compress
"""
        out = subprocess.run(
            ["powershell", "-Command", script],
            capture_output=True, text=True, timeout=20
        )
        if out.stdout.strip():
            import json
            raw = json.loads(out.stdout)
            if isinstance(raw, dict):
                raw = [raw]
            for item in raw[:20]:
                msg = item.get("Message", "")
                results.append({
                    "time":     item.get("TimeCreated", ""),
                    "severity": item.get("LevelDisplayName", "Error").lower(),
                    "source":   item.get("ProviderName", "System"),
                    "message":  msg[:300] if msg else "",
                })
    except Exception as e:
        results.append({"source": "windows_events", "message": str(e), "severity": "info"})
    return results


def _macos_errors(hours: int) -> list:
    results = []
    try:
        out = subprocess.run(
            ["log", "show", "--predicate", "messageType == 16 OR messageType == 17",
             "--last", f"{hours}h", "--style", "syslog"],
            capture_output=True, text=True, timeout=15
        )
        for line in out.stdout.splitlines()[-30:]:
            if line.strip():
                results.append({"source": "macos_log", "message": line[:300], "severity": "error"})
    except Exception as e:
        results.append({"source": "macos_log", "message": str(e), "severity": "info"})
    return results


def _linux_errors(hours: int) -> list:
    results = []
    try:
        out = subprocess.run(
            ["journalctl", "-p", "err", "--since", f"{hours} hours ago",
             "--no-pager", "-n", "30"],
            capture_output=True, text=True, timeout=10
        )
        for line in out.stdout.splitlines():
            if line.strip():
                results.append({"source": "journald", "message": line[:300], "severity": "error"})
    except Exception as e:
        results.append({"source": "journald", "message": str(e), "severity": "info"})
    return results

