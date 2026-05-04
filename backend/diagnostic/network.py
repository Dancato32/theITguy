"""Network diagnostic module."""
import asyncio
import platform
import socket
import subprocess


async def check() -> dict:
    result = {
        "connected": False,
        "latency_ms": None,
        "dns_ok": False,
        "status": "unknown",
        "adapters": [],
    }
    try:
        # Basic connectivity
        sock = socket.create_connection(("8.8.8.8", 53), timeout=3)
        sock.close()
        result["connected"] = True

        # DNS check
        socket.gethostbyname("google.com")
        result["dns_ok"] = True

        # Latency via ping
        result["latency_ms"] = await _ping("8.8.8.8")
        result["status"] = "ok"
    except OSError:
        result["status"] = "no_connection"
    except Exception as e:
        result["status"] = f"error: {e}"

    # Adapter info
    try:
        import psutil
        for name, addrs in psutil.net_if_addrs().items():
            for addr in addrs:
                if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                    result["adapters"].append({"name": name, "ip": addr.address})
    except Exception:
        pass

    return result


async def _ping(host: str) -> float | None:
    try:
        cmd = ["ping", "-n", "1", host] if platform.system() == "Windows" else ["ping", "-c", "1", host]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
        out_str = out.decode()
        # Extract ms from output
        for token in out_str.split():
            if "ms" in token.lower():
                try:
                    return float(token.replace("ms", "").replace("time=", "").strip("<>"))
                except ValueError:
                    pass
    except Exception:
        pass
    return None

