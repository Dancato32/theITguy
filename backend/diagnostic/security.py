"""
Security diagnostics — virus scan, scareware, hosts file, suspicious processes.
"""
import json
import logging
import os

import psutil
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("diagnostic.security")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")

KNOWN_SCAREWARE = {
    "mackeeper", "pc optimizer pro", "registry cleaner",
    "speedmypc", "errorfix", "winfixer", "cleanmaster",
    "advancedmaccare", "macbooster", "iobit",
}


async def run_security_scan(ws=None) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    results = {}
    os_type = get_os()
    if ws: await streamer.stream_status(ws, "Running security scan…")

    # 1. OS-level scan
    if os_type == "windows":
        if ws: await streamer.stream_status(ws, "Running Windows Defender quick scan…")
        scan = await shell.run(
            r'powershell -Command "Start-MpScan -ScanType QuickScan; Get-MpThreat | Select-Object ThreatName, SeverityID, StatusID | ConvertTo-Json -Compress"',
            timeout=120,
        )
        results["defender_output"] = scan[:800]

        # Hosts file
        hosts = await shell.run(r"type C:\Windows\System32\drivers\etc\hosts", timeout=5)
        results["hosts_file"] = hosts

        # Startup entries
        startup_cmd = r'powershell -Command "Get-CimInstance Win32_StartupCommand | Select-Object Name, Command, Location | ConvertTo-Json -Compress"'
        results["startup_entries"] = await shell.run(startup_cmd, timeout=10)

    elif os_type == "macos":
        results["launch_agents"] = await shell.run(
            "ls ~/Library/LaunchAgents/ /Library/LaunchAgents/ /Library/LaunchDaemons/ 2>/dev/null",
            timeout=10,
        )

    else:
        results["processes"] = await shell.run("ps aux 2>/dev/null | tail -30", timeout=10)

    # 2. Scareware detection
    results["suspicious_processes"] = detect_scareware()

    # 3. AI analysis
    try:
        results["analysis"] = await _analyze_security(results)
    except Exception as e:
        log.warning("Security AI analysis failed: %s", e)
        n_threats = len(results.get("suspicious_processes", []))
        results["analysis"] = {
            "threat_level": "low" if n_threats == 0 else "medium",
            "findings":     results.get("suspicious_processes", []),
            "plain_english": "Security scan complete. " + (
                f"Found {n_threats} suspicious process(es)." if n_threats else "No obvious threats detected."
            ),
            "actions": ["remove_threats"] if n_threats else [],
        }

    return results


def detect_scareware() -> list:
    found = []
    for p in psutil.process_iter(["name"]):
        try:
            name = p.info["name"].lower()
            for s in KNOWN_SCAREWARE:
                if s in name:
                    found.append(p.info["name"])
                    break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return found


async def _analyze_security(data: dict) -> dict:
    trimmed = {k: str(v)[:400] for k, v in data.items() if k != "analysis"}
    prompt = f"""Analyze these security scan results from a computer.
Data: {json.dumps(trimmed)[:2000]}

Return JSON only (no markdown):
{{
  "threat_level": "none|low|medium|high",
  "findings": ["plain English finding 1"],
  "plain_english": "Your computer scan results in simple terms",
  "actions": ["remove_threats"]
}}"""
    r = claude.chat.completions.create(
        model="anthropic/claude-sonnet-4.6",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    text = r.choices[0].message.content.strip()
    if text.startswith("```"):
        text = "\n".join(text.split("\n")[1:-1])
    return json.loads(text)

