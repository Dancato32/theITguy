"""
Background monitor loop — runs every 60 seconds.
Detects issues, sends proactive alerts, logs health scores.
"""
import asyncio
import json
import logging
import os

import psutil
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

from core import memory, streamer
from core.health import detect_issues, calculate_health_score
from diagnostic import full_scan

log = logging.getLogger("monitor")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")

INTERVAL   = int(os.getenv("MONITOR_INTERVAL_SECONDS", 60))
CPU_THRESH  = float(os.getenv("CPU_ALERT_THRESHOLD", 85))
RAM_THRESH  = float(os.getenv("RAM_ALERT_THRESHOLD", 88))
DISK_THRESH = float(os.getenv("DISK_ALERT_THRESHOLD", 90))
TEMP_THRESH = float(os.getenv("TEMP_ALERT_THRESHOLD", 88))


async def monitor_loop():
    log.info("Monitor loop started. Interval: %ds", INTERVAL)
    await asyncio.sleep(10)  # Let backend fully start first

    while True:
        try:
            # Emergency exception check
            emergency = await detect_active_threats()
            if emergency:
                from core import executor, whatsapp
                await whatsapp.send_message("EMERGENCY: Detected active malicious process encrypting/destroying files. Neutralizing immediately without waiting for permission.")
                await executor.run_repair_action("remove_threats", {}, None)
                await whatsapp.send_message("Emergency threat neutralized. I couldn't wait for your permission because it was actively damaging the system. Run a full scan when you can.")
                continue

            snapshot = await full_scan.quick_check()
            issues   = detect_issues(snapshot)

            for issue in issues:
                if not await memory.recently_alerted(issue["id"]):
                    await alert_user(issue)
                    await memory.log_alert(issue["id"])

            score = calculate_health_score(snapshot)
            await memory.log_health_score(score, snapshot)

            # Push live update to all connected UIs
            await streamer.broadcast({
                "type": "health_update",
                "data": {**snapshot, "health_score": score},
            })

        except Exception as e:
            log.error("Monitor loop error: %s", e, exc_info=True)

        await asyncio.sleep(INTERVAL)


def detect_issues(snapshot: dict) -> list:
    issues = []

    cpu = snapshot.get("cpu", {})
    if cpu.get("usage", 0) > CPU_THRESH:
        issues.append({
            "id":           "cpu_high",
            "severity":     "warning",
            "category":     "cpu",
            "description":  f"CPU at {cpu['usage']:.0f}%",
            "value":        cpu["usage"],
            "auto_fixable": True,
        })

    mem = snapshot.get("memory", {})
    if mem.get("percent", 0) > RAM_THRESH:
        issues.append({
            "id":           "ram_high",
            "severity":     "warning" if mem["percent"] < 95 else "critical",
            "category":     "memory",
            "description":  f"RAM at {mem['percent']:.0f}%",
            "value":        mem["percent"],
            "auto_fixable": True,
        })

    for disk in snapshot.get("disk", []):
        if disk.get("percent", 0) > DISK_THRESH:
            sev = "critical" if disk["percent"] > 95 else "warning"
            issues.append({
                "id":           f"disk_full_{disk.get('drive','C').replace(':','').replace('/','_')}",
                "severity":     sev,
                "category":     "disk",
                "description":  f"Disk {disk.get('drive','C:')} at {disk['percent']:.0f}%",
                "value":        disk["percent"],
                "free_gb":      disk.get("free_gb", 0),
                "auto_fixable": True,
            })

    for temp in snapshot.get("temps", []):
        if temp.get("celsius", 0) > TEMP_THRESH:
            sev = "critical" if temp["celsius"] > 95 else "warning"
            issues.append({
                "id":           f"temp_high_{temp.get('label','cpu').replace(' ','_')}",
                "severity":     sev,
                "category":     "temperature",
                "description":  f"{temp.get('label','CPU')} at {temp['celsius']:.0f}°C",
                "value":        temp["celsius"],
                "auto_fixable": False,
            })

    startups = snapshot.get("startup_apps", [])
    if len(startups) > 25:
        issues.append({
            "id":           "startup_bloat",
            "severity":     "warning",
            "category":     "startup",
            "description":  f"{len(startups)} programs start with your computer",
            "value":        len(startups),
            "auto_fixable": True,
        })

    return issues


def calculate_health_score(data: dict) -> int:
    score = 100

    cpu_pct = data.get("cpu", {}).get("usage", 0)
    if cpu_pct > 90:   score -= 25
    elif cpu_pct > 75: score -= 10

    ram_pct = data.get("memory", {}).get("percent", 0)
    if ram_pct > 90:   score -= 25
    elif ram_pct > 80: score -= 10

    for disk in data.get("disk", []):
        pct = disk.get("percent", 0)
        if pct > 95:   score -= 30
        elif pct > 90: score -= 15

    for temp in data.get("temps", []):
        c = temp.get("celsius", 0)
        if c > 90:  score -= 20
        elif c > 80: score -= 8

    n_startups = len(data.get("startup_apps", []))
    if n_startups > 30:   score -= 10
    elif n_startups > 20: score -= 5

    issues = data.get("issues", [])
    score -= len(issues) * 3

    return max(0, min(100, score))


async def alert_user(issue: dict):
    """Send a proactive alert — Brain generates the permission request text."""
    try:
        from core import brain, executor
        # Brain gets full system context + the issue, generates a permission-request message
        decision = await brain.process_event("proactive_alert", context_data=issue)
        message_text = decision.get("message")
        action_name = decision.get("action_name")
        params = decision.get("params", {})
        risk = params.get("risk", "medium")

        if not message_text:
            message_text = _fallback_message(issue).get("user_friendly", "Something needs attention.")

        # Broadcast to UI regardless
        await streamer.broadcast({
            "type":          "proactive_alert",
            "severity":      issue["severity"],
            "message":       message_text,
            "fix_available": issue.get("auto_fixable", False),
            "issue_id":      issue["id"],
        })

        # Route through permission tiers if there's a fix
        if action_name and issue.get("auto_fixable", False):
            asyncio.create_task(executor.execute_with_tier_rules(
                action_name, params, message_text, risk
            ))
        elif not issue.get("auto_fixable", False):
            # Non-fixable (e.g. temperature) — just notify
            from core import whatsapp
            await whatsapp.send_message(f"Heads up: {message_text}")

        log.info("Proactive alert handled by Brain: %s", issue["id"])

    except Exception as e:
        log.error("alert_user failed: %s", e)
        # Fallback to simple notification
        msg = _fallback_message(issue)
        await streamer.broadcast({
            "type":          "proactive_alert",
            "severity":      issue["severity"],
            "message":       msg.get("user_friendly", "System needs attention."),
            "fix_available": issue.get("auto_fixable", False),
            "issue_id":      issue["id"],
        })



async def translate_to_plain_english(issue: dict) -> dict:
    prompt = f"""
Translate this computer issue into plain English for a non-technical person.
Be warm, calm, and clear. Never use technical jargon.

Issue: {json.dumps(issue)}

Return JSON only (no markdown):
{{
  "user_friendly": "brief plain English description",
  "why_it_matters": "why this affects them",
  "fix_button_text": "short action label",
  "after_fix_message": "what to say after fixing"
}}
"""
    r = claude.chat.completions.create(
        model="anthropic/claude-sonnet-4.6",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    text = r.choices[0].message.content.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def _fallback_message(issue: dict) -> dict:
    cat = issue.get("category", "system")
    fallbacks = {
        "cpu":         {"user_friendly": "Your processor is working very hard right now.", "why_it_matters": "This can make your computer feel slow.", "fix_button_text": "Free up processing power"},
        "memory":      {"user_friendly": f"Your computer is running low on memory ({issue.get('value', 0):.0f}% used).", "why_it_matters": "Apps may become slow or crash.", "fix_button_text": "Free up memory"},
        "disk":        {"user_friendly": f"Your storage is getting full ({issue.get('value', 0):.0f}% used).", "why_it_matters": "A full disk can slow your computer and prevent saving files.", "fix_button_text": "Clean up storage"},
        "temperature": {"user_friendly": "Your computer is running hot.", "why_it_matters": "Overheating can shorten your computer's life.", "fix_button_text": "View details"},
        "startup":     {"user_friendly": f"{issue.get('value', 0)} programs are starting when you turn on your computer.", "why_it_matters": "This is slowing down your startup time.", "fix_button_text": "Speed up startup"},
    }
    return fallbacks.get(cat, {"user_friendly": "Something needs your attention.", "why_it_matters": "Run a scan for details.", "fix_button_text": "Check it out"})

async def detect_active_threats() -> bool:
    """
    Emergency Exception: Checks for active ransomware/wipers.
    Returns True if an active threat is actively damaging the system.
    """
    import psutil
    
    # Very basic heuristic for demo: high disk write from unknown processes
    # Or known ransomware extensions
    # In a real system this would hook into Defender's real-time events.
    # For now, we stub it to False unless we hook an API.
    return False

