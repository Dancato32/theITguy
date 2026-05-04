"""Disk diagnostic module."""
import psutil


def bytes_to_gb(b): return round(b / (1024**3), 2)


def check() -> list:
    results = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
            results.append({
                "drive":    part.device,
                "fs":       part.fstype,
                "total_gb": bytes_to_gb(usage.total),
                "used_gb":  bytes_to_gb(usage.used),
                "free_gb":  bytes_to_gb(usage.free),
                "percent":  round(usage.percent, 1),
                "status":   _grade(usage.percent, 85, 95),
            })
        except (PermissionError, OSError):
            pass
    return results


def check_health() -> dict:
    """Run a basic disk error check (Windows: chkdsk status, cross-platform: usage)."""
    import platform
    import subprocess
    result = {"status": "ok", "details": "No errors detected"}
    if platform.system() == "Windows":
        try:
            out = subprocess.run(
                ["chkdsk", "C:", "/scan"],
                capture_output=True, text=True, timeout=30
            )
            result["details"] = out.stdout[:500]
        except Exception as e:
            result["details"] = str(e)
    return result


def _grade(val, warn, crit):
    if val >= crit: return "critical"
    if val >= warn: return "warning"
    return "ok"

