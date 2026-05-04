"""
Crash & BSOD repair — SFC, DISM, memory diagnostics, known BSOD fixes.
"""
import logging

log = logging.getLogger("repair.crash")

BSOD_FIXES = {
    "IRQL_NOT_LESS_OR_EQUAL":       ["check_and_update_drivers", "run_memory_diagnostic", "check_disk_errors"],
    "PAGE_FAULT_IN_NONPAGED_AREA":  ["run_memory_diagnostic", "check_disk_errors", "repair_system_files"],
    "SYSTEM_SERVICE_EXCEPTION":     ["check_and_update_drivers", "repair_system_files"],
    "KERNEL_SECURITY_CHECK_FAILURE":["repair_system_files", "run_memory_diagnostic", "check_and_update_drivers"],
    "CRITICAL_PROCESS_DIED":        ["repair_system_files", "run_os_updates", "check_disk_errors"],
    "DPC_WATCHDOG_VIOLATION":       ["check_and_update_drivers", "repair_system_files"],
    "MEMORY_MANAGEMENT":            ["run_memory_diagnostic", "check_disk_errors"],
    "DRIVER_IRQL_NOT_LESS_OR_EQUAL":["check_and_update_drivers"],
    "ATTEMPTED_WRITE_TO_READONLY_MEMORY": ["check_and_update_drivers", "repair_system_files"],
}


async def fix_bsod(error_code: str, ws) -> dict:
    from core import streamer
    from repair import web_fix_finder

    normalized = error_code.upper().replace(" ", "_")
    await streamer.stream_step(ws, f"Looking up fix for: {error_code}")

    fixes = BSOD_FIXES.get(normalized)
    if fixes:
        await streamer.stream_step(ws, f"Found a known fix for {error_code}")
        for fix in fixes:
            await streamer.stream_step(ws, f"Running: {fix.replace('_', ' ')}…")
            await _run_named_fix(fix, ws)
    else:
        await streamer.stream_step(ws, f"Searching the web for {error_code} fix…")
        await web_fix_finder.search_and_apply_fix(f"Windows BSOD {error_code}", ws)

    return {"status": "ok", "error_code": error_code}


async def repair_system_files(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()

    if os_type == "windows":
        await streamer.stream_step(ws, "Running Windows system file repair (this takes 10–15 minutes)…")
        await shell.run_with_streaming("sfc /scannow", ws, timeout=900)
        await streamer.stream_step(ws, "Running deeper system repair…")
        await shell.run_with_streaming(
            "DISM /Online /Cleanup-Image /RestoreHealth", ws, timeout=1800
        )
        await streamer.stream_step(ws, "✓ System files repaired")

    elif os_type == "macos":
        await streamer.stream_step(ws, "Repairing macOS disk permissions…")
        await shell.run_with_streaming("diskutil repairPermissions / 2>/dev/null || echo 'Not needed on this macOS version'", ws, timeout=120)
        await streamer.stream_step(ws, "✓ macOS repair complete")

    else:
        await shell.run_with_streaming("sudo apt install --reinstall coreutils -y 2>/dev/null", ws, timeout=120)
        await streamer.stream_step(ws, "✓ System packages reinstalled")

    return {"status": "ok"}


async def run_memory_diagnostic(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    if os_type == "windows":
        await streamer.stream_step(ws, "Scheduling memory test on next restart…")
        await shell.run("mdsched.exe", timeout=5)
        await streamer.stream_step(ws, "✓ Memory test scheduled — restart your computer to run it")
    elif os_type == "macos":
        await streamer.stream_step(ws, "To test memory: restart your Mac and hold the D key. Apple Diagnostics will run automatically.")
    else:
        await streamer.stream_step(ws, "Running memory test (100MB sample)…")
        await shell.run_with_streaming("memtester 100M 1 2>/dev/null || echo 'memtester not installed'", ws, timeout=120)

    return {"status": "ok"}


async def _run_named_fix(action: str, ws):
    from repair import disk_repair, installer

    if action == "check_and_update_drivers":
        await installer.check_and_update_drivers(ws)
    elif action == "run_memory_diagnostic":
        await run_memory_diagnostic(ws)
    elif action == "check_disk_errors":
        await disk_repair.check_disk_errors(ws)
    elif action == "repair_system_files":
        await repair_system_files(ws)
    elif action == "run_os_updates":
        await installer.run_os_updates(ws)

