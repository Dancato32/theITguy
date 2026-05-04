"""
Safe subprocess wrapper — all commands go through here.
Validates against SafetyGuard before execution.
Logs all actions to audit.log.
"""
import asyncio
import logging
import os
import subprocess
from datetime import datetime

from utils.safety import SafetyGuard

log    = logging.getLogger("shell")
guard  = SafetyGuard()

# Route audit logs to ~/aria/logs/
_home = os.path.expanduser("~")
AUDIT = os.path.join(_home, "aria", "logs", "audit.log")


def _audit(command: str, result: str):
    with open(AUDIT, "a", encoding="utf-8") as f:
        f.write(f"{datetime.utcnow().isoformat()} | {command[:200]} | {result[:200]}\n")


async def run(command: str, timeout: int = 30) -> str:
    """Run a shell command safely and return stdout."""
    status = guard.validate(command)
    if status == "blocked":
        raise PermissionError(f"Command blocked by SafetyGuard: {command}")

    log.info("Running: %s", command[:120])
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        decoded = out.decode("utf-8", errors="replace").strip()
        _audit(command, f"exit={proc.returncode}")
        return decoded
    except asyncio.TimeoutError:
        _audit(command, "TIMEOUT")
        return "Command timed out."
    except Exception as e:
        _audit(command, f"ERROR: {e}")
        return f"Error: {e}"


async def run_with_streaming(command: str, ws, timeout: int = 300):
    """Run a command and stream each output line to the WebSocket."""
    from core import streamer as st

    status = guard.validate(command)
    if status == "blocked":
        await st.stream_status(ws, "That command is blocked for safety.")
        return 1

    log.info("Streaming: %s", command[:120])
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        async for line in proc.stdout:
            decoded = line.decode("utf-8", errors="replace").strip()
            if decoded:
                await st.send(ws, {"type": "progress", "message": decoded})

        await asyncio.wait_for(proc.wait(), timeout=timeout)
        _audit(command, f"streaming exit={proc.returncode}")
        return proc.returncode
    except asyncio.TimeoutError:
        _audit(command, "STREAMING TIMEOUT")
        return 1
    except Exception as e:
        _audit(command, f"STREAMING ERROR: {e}")
        return 1

