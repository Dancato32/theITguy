"""
Crash & freeze diagnostics — BSOD, event logs, minidumps, crash analysis.
"""
import json
import logging
import os

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("diagnostic.crashes")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")


async def diagnose_freezing(ws=None) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    results = {}
    os_type = get_os()
    if ws: await streamer.stream_status(ws, "Analyzing crash and freeze history…")

    if os_type == "windows":
        # Event log errors
        events_cmd = r"""powershell -Command "
Get-WinEvent -LogName System,Application -MaxEvents 100 -ErrorAction SilentlyContinue |
Where-Object { $_.LevelDisplayName -in @('Error','Critical') } |
Select-Object TimeCreated, LevelDisplayName, ProviderName, Message |
ConvertTo-Json -Compress -Depth 1
" """
        results["system_errors"] = await shell.run(events_cmd, timeout=25)

        # BSOD minidumps
        minidump_cmd = r"""powershell -Command "
Get-ChildItem C:\Windows\Minidump -ErrorAction SilentlyContinue |
Sort-Object LastWriteTime -Descending |
Select-Object -First 5 Name, LastWriteTime |
ConvertTo-Json -Compress
" """
        results["bsod_dumps"] = await shell.run(minidump_cmd, timeout=10)

    elif os_type == "macos":
        results["crash_logs"] = await shell.run(
            "log show --last 24h --predicate 'eventType == fault' --style compact 2>/dev/null | head -30",
            timeout=20,
        )
        results["panic_logs"] = await shell.run(
            "ls -la /Library/Logs/DiagnosticReports/ 2>/dev/null | head -10",
            timeout=10,
        )

    else:
        results["syslog"] = await shell.run("journalctl -p err -n 30 --no-pager", timeout=10)
        results["dmesg"]  = await shell.run("dmesg --level=err,crit,alert,emerg 2>/dev/null | tail -20", timeout=10)

    # AI analysis
    try:
        results["analysis"] = await analyze_crashes_with_claude(results)
    except Exception as e:
        log.warning("Crash AI analysis failed: %s", e)
        results["analysis"] = {
            "root_cause":    "Could not analyze logs automatically.",
            "plain_english": "I checked your crash history. Run a full scan for more details.",
            "severity":      "medium",
            "fix_actions":   ["repair_system_files", "check_disk_errors"],
        }

    return results


async def analyze_crashes_with_claude(data: dict) -> dict:
    # Trim to avoid huge prompts
    trimmed = {k: str(v)[:400] for k, v in data.items() if k != "analysis"}
    prompt = f"""Analyze these crash logs and error events from a computer. 
Identify the root cause in plain English for a non-technical user.

Data: {json.dumps(trimmed)[:2500]}

Return JSON only (no markdown):
{{
  "root_cause": "plain English one-sentence explanation",
  "likely_culprit": "specific app or driver name if identifiable, else null",
  "severity": "low|medium|high|critical",
  "fix_actions": ["repair_system_files", "check_and_update_drivers"],
  "plain_english": "Here is what is causing your computer to crash..."
}}"""
    r = claude.chat.completions.create(
        model="anthropic/claude-sonnet-4.6",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    text = r.choices[0].message.content.strip()
    if text.startswith("```"):
        text = "\n".join(text.split("\n")[1:-1])
    return json.loads(text)

