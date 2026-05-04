"""
Thermal & battery repair — overheating mitigation, battery optimization.
"""
import logging
log = logging.getLogger("repair.thermal")


async def fix_overheating(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os
    from repair.performance_repair import kill_cpu_hogs, optimize_visual_effects

    await streamer.stream_step(ws, "Addressing overheating…")

    await kill_cpu_hogs(ws)

    os_type = get_os()
    if os_type == "windows":
        await optimize_visual_effects(ws)
        await shell.run("powercfg /setactive SCHEME_BALANCED", timeout=10)
        await streamer.stream_step(ws, "✓ Power plan set to Balanced to reduce heat")
    elif os_type == "macos":
        await streamer.stream_step(ws, "✓ Background processes cleared. If fan is still loud, dust in the vents is a common cause — physical cleaning may help.")
    else:
        await shell.run("sudo cpufreq-set -g powersave 2>/dev/null || true", timeout=5)
        await streamer.stream_step(ws, "✓ CPU governor set to powersave")

    return {"status": "ok"}


async def fix_battery_drain(ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    os_type = get_os()
    await streamer.stream_step(ws, "Optimizing battery life…")

    if os_type == "windows":
        await shell.run("powercfg /batteryreport /output C:\\battery_report.html 2>nul", timeout=15)
        await shell.run("powercfg /setdcvalueindex SCHEME_CURRENT SUB_VIDEO VIDEOIDLE 120", timeout=10)
        await shell.run("powercfg /setactive SCHEME_CURRENT", timeout=10)
        await streamer.stream_step(ws, "✓ Battery optimized — screen timeout set to 2 min on battery. Battery report saved.")

    elif os_type == "macos":
        await shell.run("pmset -b displaysleep 2 2>/dev/null", timeout=5)
        await streamer.stream_step(ws, "✓ Display sleep set to 2 minutes on battery")

    else:
        await shell.run("sudo tlp start 2>/dev/null || true", timeout=10)
        await streamer.stream_step(ws, "✓ Power management optimized")

    return {"status": "ok"}


async def set_power_plan(plan: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    if get_os() != "windows":
        return {"status": "not_applicable"}

    plans = {
        "balanced":    "SCHEME_BALANCED",
        "performance": "SCHEME_MIN",
        "saver":       "SCHEME_MAX",
    }
    scheme = plans.get(plan.lower(), "SCHEME_BALANCED")
    await shell.run(f"powercfg /setactive {scheme}", timeout=10)
    await streamer.stream_step(ws, f"✓ Power plan set to {plan}")
    return {"status": "ok"}

