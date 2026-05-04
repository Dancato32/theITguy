"""CPU diagnostic module."""
import psutil


def check() -> dict:
    try:
        freq  = psutil.cpu_freq()
        usage = psutil.cpu_percent(interval=1)
        return {
            "usage":     round(usage, 1),
            "cores":     psutil.cpu_count(logical=True),
            "physical":  psutil.cpu_count(logical=False),
            "freq_mhz":  round(freq.current, 0) if freq else None,
            "freq_max":  round(freq.max, 0) if freq else None,
            "per_core":  psutil.cpu_percent(percpu=True, interval=0),
            "status":    _grade(usage, 70, 90),
        }
    except Exception as e:
        return {"error": str(e), "status": "unknown"}


def _grade(val, warn, crit):
    if val >= crit: return "critical"
    if val >= warn: return "warning"
    return "ok"

