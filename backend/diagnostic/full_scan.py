"""
Full system scan — orchestrates all diagnostic modules.
Returns a complete health snapshot with AI analysis.
"""
import asyncio
import json
import logging
import os
from datetime import datetime

import psutil
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

from diagnostic import cpu, memory, disk, network, processes, startup, temperature, errors, security
from core.health import detect_issues, calculate_health_score

log    = logging.getLogger("full_scan")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")


def bytes_to_gb(b: int) -> float:
    return round(b / (1024 ** 3), 2)


async def full_scan() -> dict:
    """Complete diagnostic scan — all subsystems."""
    log.info("Starting full scan…")
    results = {}

    # CPU
    results["cpu"] = cpu.check()

    # Memory
    results["memory"] = memory.check()

    # Disk — all partitions
    results["disk"] = disk.check()

    # Temperature
    results["temps"] = temperature.check()

    # GPU (optional)
    results["gpu"] = _check_gpu()

    # Top processes
    results["top_processes"] = processes.check()

    # Startup apps
    results["startup_apps"] = startup.check()

    # Network
    results["network"] = await network.check()

    # System error logs (last 24h)
    results["recent_errors"] = errors.check(hours=24)

    # Security scan
    results["security"] = await security.run_security_scan()

    # Uptime
    boot = datetime.fromtimestamp(psutil.boot_time())
    results["uptime"] = str(datetime.now() - boot).split(".")[0]

    # Issues + health score
    results["issues"]       = detect_issues(results)
    results["health_score"] = calculate_health_score(results)

    # AI plain-English summary
    try:
        results["ai_summary"] = await ai_analyze(results)
    except Exception as e:
        log.warning("AI analysis failed: %s", e)
        results["ai_summary"] = _fallback_summary(results)

    log.info("Full scan complete. Score: %d", results["health_score"])
    return results


async def quick_check() -> dict:
    """Fast 5-second check for monitor loop — no AI, no slow ops."""
    results = {}
    results["cpu"]          = cpu.check()
    results["memory"]       = memory.check()
    results["disk"]         = disk.check()
    results["temps"]        = temperature.check()
    results["startup_apps"] = startup.check()
    results["network"]      = {"status": "ok"}
    results["top_processes"]= processes.check()
    results["recent_errors"]= []
    results["issues"]       = detect_issues(results)
    results["health_score"] = calculate_health_score(results)
    boot = datetime.fromtimestamp(psutil.boot_time())
    results["uptime"] = str(datetime.now() - boot).split(".")[0]
    return results


def _check_gpu() -> list:
    try:
        import GPUtil
        return [
            {
                "name":         g.name,
                "load_pct":     round(g.load * 100),
                "mem_used_mb":  g.memoryUsed,
                "mem_total_mb": g.memoryTotal,
                "temp_c":       g.temperature,
                "status":       "ok" if g.temperature < 80 else "warning",
            }
            for g in GPUtil.getGPUs()
        ]
    except Exception:
        return []


async def ai_analyze(data: dict) -> dict:
    # Trim data to avoid huge prompts
    trimmed = {
        "cpu":          data.get("cpu"),
        "memory":       data.get("memory"),
        "disk":         data.get("disk", [])[:3],
        "temps":        data.get("temps", [])[:5],
        "startup_count": len(data.get("startup_apps", [])),
        "health_score": data.get("health_score"),
        "issues":       data.get("issues", [])[:8],
        "security":     data.get("security", {}).get("analysis", {}),
    }

    prompt = f"""
You are reviewing a computer health scan result.
Write a brief plain English summary for a non-technical user.

Data: {json.dumps(trimmed)}

Return JSON only (no markdown):
{{
  "headline": "Your computer is in good health" OR a specific problem statement (1 sentence),
  "top_issues": ["plain English issue 1", "plain English issue 2"],
  "quick_wins": ["easiest thing to fix first"],
  "reassurance": "warm closing sentence — calm, like a doctor giving good test results"
}}

Tone: calm, friendly doctor. Never alarming. Always actionable. Zero jargon.
"""
    r = claude.chat.completions.create(
        model="anthropic/claude-sonnet-4.6",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    text = r.choices[0].message.content.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1])
    return json.loads(text)


def _fallback_summary(data: dict) -> dict:
    score = data.get("health_score", 75)
    n_issues = len(data.get("issues", []))
    if score >= 80:
        headline = "Your computer is in good shape"
        reassurance = "Keep it up — I'll keep watching in the background."
    elif score >= 60:
        headline = "A few things could be improved"
        reassurance = "Nothing serious — small fixes will make a big difference."
    else:
        headline = "Your computer needs some attention"
        reassurance = "Don't worry — most of these are easy to fix."
    return {
        "headline":    headline,
        "top_issues":  [i.get("description", "") for i in data.get("issues", [])[:3]],
        "quick_wins":  ["Clear temporary files to free up space"],
        "reassurance": reassurance,
    }

