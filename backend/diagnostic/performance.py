"""
Performance diagnostics — diagnoses all causes of slowness.
"""
import asyncio
import json
import logging
import os

import psutil
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("diagnostic.performance")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")


def bytes_to_gb(b): return round(b / (1024 ** 3), 2)


async def diagnose_slowness(ws=None) -> dict:
    from core import streamer
    from diagnostic.startup import check as get_startups
    from utils.platform import get_os
    from utils import shell

    results = {}
    if ws: await streamer.stream_status(ws, "Checking what's slowing your computer…")

    # 1. Startup programs
    startups = get_startups()
    results["startup_count"] = len(startups)
    results["startup_apps"]  = startups

    # 2. RAM
    mem = psutil.virtual_memory()
    results["ram_percent"] = round(mem.percent, 1)
    results["ram_free_gb"]  = bytes_to_gb(mem.available)

    # 3. Disk
    try:
        disk = psutil.disk_usage("C:\\" if get_os() == "windows" else "/")
        results["disk_percent"] = round(disk.percent, 1)
        results["disk_free_gb"] = bytes_to_gb(disk.free)
    except Exception:
        results["disk_percent"] = 0
        results["disk_free_gb"] = 0

    # 4. CPU over 10s
    if ws: await streamer.stream_status(ws, "Measuring CPU usage…")
    samples = []
    for _ in range(3):
        samples.append(psutil.cpu_percent(interval=2))
    results["avg_cpu"] = round(sum(samples) / len(samples), 1)

    # 5. Swap
    swap = psutil.swap_memory()
    results["swap_percent"] = round(swap.percent, 1)

    # 6. Process count
    results["process_count"] = len(psutil.pids())

    # 7. Disk I/O
    try:
        io = psutil.disk_io_counters()
        results["disk_io"] = {
            "read_mb":  round(io.read_bytes / 1e6, 1),
            "write_mb": round(io.write_bytes / 1e6, 1),
        }
    except Exception:
        results["disk_io"] = {}

    # Build causes list
    causes = []

    if results["startup_count"] > 20:
        causes.append({
            "problem":      "Too many startup programs",
            "impact":       "HIGH",
            "fix":          "disable_startup_bloat",
            "plain_english": f"You have {results['startup_count']} programs starting when your computer turns on. Most of them you don't need.",
        })
    if results["ram_percent"] > 80:
        causes.append({
            "problem":      "Low memory",
            "impact":       "HIGH",
            "fix":          "free_ram",
            "plain_english": "Your computer is running out of working memory — like a desk that's too cluttered to work on.",
        })
    if results["disk_percent"] > 85:
        causes.append({
            "problem":      "Low disk space",
            "impact":       "HIGH",
            "fix":          "deep_clean_disk",
            "plain_english": "Your storage is almost full. This makes everything slower.",
        })
    if results["avg_cpu"] > 70:
        causes.append({
            "problem":      "CPU overloaded",
            "impact":       "HIGH",
            "fix":          "kill_cpu_hogs",
            "plain_english": "Something is working your computer too hard in the background.",
        })

    results["causes"] = causes
    results["plain_english_diagnosis"] = (
        f"I found {len(causes)} reason(s) your computer is slow." if causes
        else "Your computer looks healthy — the slowness may be temporary."
    )
    return results

