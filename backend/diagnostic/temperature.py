"""Temperature diagnostic module."""
import psutil


def check() -> list:
    results = []
    try:
        temps = psutil.sensors_temperatures()
        if not temps:
            return []
        for name, entries in temps.items():
            for e in entries:
                results.append({
                    "label":   e.label or name,
                    "celsius": round(e.current, 1),
                    "high":    e.high,
                    "critical": e.critical,
                    "status":  _grade(e.current, 80, 90),
                })
    except (AttributeError, Exception):
        # Windows: psutil doesn't support sensors_temperatures
        pass
    return results


def _grade(val, warn, crit):
    if val >= crit: return "critical"
    if val >= warn: return "warning"
    return "ok"

