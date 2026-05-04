"""Memory (RAM) diagnostic module."""
import psutil


def bytes_to_gb(b): return round(b / (1024**3), 2)


def check() -> dict:
    try:
        mem  = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "total_gb":  bytes_to_gb(mem.total),
            "used_gb":   bytes_to_gb(mem.used),
            "free_gb":   bytes_to_gb(mem.available),
            "percent":   round(mem.percent, 1),
            "swap_used": bytes_to_gb(swap.used),
            "swap_pct":  round(swap.percent, 1),
            "status":    _grade(mem.percent, 75, 90),
        }
    except Exception as e:
        return {"error": str(e), "status": "unknown"}


def _grade(val, warn, crit):
    if val >= crit: return "critical"
    if val >= warn: return "warning"
    return "ok"

