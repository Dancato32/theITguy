"""Process diagnostic — top CPU/RAM consumers."""
import psutil


def check(top_n: int = 15) -> list:
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
        try:
            info = p.info
            if info["cpu_percent"] is not None:
                procs.append(info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    procs.sort(key=lambda x: x.get("cpu_percent", 0), reverse=True)
    return procs[:top_n]


def find_runaway() -> list:
    """Return processes using > 20% CPU."""
    return [p for p in check(50) if (p.get("cpu_percent") or 0) > 20]

