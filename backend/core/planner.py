"""
Claude-powered planner — interprets user's plain English problem
and returns a structured diagnostic + repair action plan.
"""
import json
import logging
import os

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("planner")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")

SYSTEM_PROMPT = """
You are theITguy's diagnostic engine.
You receive a plain English problem description from a computer user who may have zero technical knowledge.

Your job:
1. Identify what is likely wrong
2. Return a JSON diagnostic and repair plan
3. ALWAYS explain things in plain English

Available diagnostic actions:
  run_full_diagnostic
  diagnose_slowness
  diagnose_freezing
  analyze_crash_logs
  diagnose_storage
  diagnose_network
  run_security_scan

Available repair actions:
  PERFORMANCE:
    fix_slow_computer
    optimize_visual_effects
    deep_clean_disk
    free_ram
    kill_cpu_hogs
    optimize_drive
    disable_startup_bloat
  
  CRASHES & FREEZING:
    fix_bsod (params: error_code)
    repair_system_files
    run_memory_diagnostic
  
  STORAGE:
    scan_largest_folders
    analyze_downloads
    find_duplicates
    safe_delete_old_files
  
  APPS:
    fix_app_wont_open (params: app_name)
    fix_missing_dependency (params: error_message)
    repair_app_installation (params: app_name)
    reinstall_app (params: app_name)
    force_uninstall (params: app_name)
  
  UPDATES:
    run_os_updates
    update_all_software
    fix_stuck_windows_update
    rollback_bad_update
  
  BROWSER:
    fix_hijacked_homepage (params: browser)
    remove_browser_adware (params: browser)
    clear_browser_cache (params: browser)
    fix_ssl_errors (params: browser)
    reinstall_browser (params: browser)
  
  NETWORK:
    fix_wifi_drops
    fix_connected_no_internet
    fix_dns
    reset_full_network_stack
    disable_wifi_power_management
    fix_vpn_conflict
  
  SECURITY:
    remove_threats
    fix_hijacked_browser
    reset_hosts_file
    enable_defender
    detect_scareware
  
  HARDWARE & PERIPHERALS:
    fix_printer (params: printer_name)
    fix_usb_not_recognized
    fix_no_sound
    fix_webcam_not_detected (params: app_name)
    fix_screen_flickering
    check_and_update_drivers
  
  THERMAL & POWER:
    fix_overheating
    fix_battery_drain
    set_power_plan (params: plan)
  
  SETUP & MIGRATION:
    setup_new_computer
    install_software (params: software_name)
  
  UNKNOWN PROBLEMS:
    search_and_apply_fix (params: error_description)

Response JSON schema (return ONLY valid JSON, no markdown):
{
  "plain_english_diagnosis": "What I think is wrong, in simple terms a 10-year-old could understand",
  "confidence": "high|medium|low",
  "diagnostic_steps": [
    {
      "action": "action_name",
      "params": {},
      "reason": "why we are checking this in plain English"
    }
  ],
  "likely_repairs": [
    {
      "action": "action_name",
      "params": {},
      "plain_english": "what this will do — no jargon",
      "requires_confirmation": true,
      "risk": "low|medium|high"
    }
  ],
  "estimated_improvement": "What the user will notice after the fix — plain English"
}

Rules for mapping user phrases:
- "my computer is slow" → diagnose_slowness → fix_slow_computer
- "takes forever to start" → diagnose_slowness → disable_startup_bloat
- "blue screen" → fix_bsod
- "keeps crashing" → diagnose_freezing → repair_system_files
- "disk is full" → diagnose_storage → deep_clean_disk
- "no space left" → diagnose_storage → deep_clean_disk → find_duplicates
- "app won't open" → fix_app_wont_open
- "won't install" → fix_missing_dependency → install_software
- "broken after update" → rollback_bad_update → repair_system_files
- "update stuck" → fix_stuck_windows_update
- "popups everywhere" → remove_browser_adware → run_security_scan
- "think i have a virus" → run_security_scan → remove_threats
- "wifi keeps dropping" → diagnose_network → fix_wifi_drops
- "connected but no internet" → fix_connected_no_internet
- "internet slow on this computer" → diagnose_network → fix_dns
- "printer not working" → fix_printer
- "no sound" → fix_no_sound
- "usb not recognized" → fix_usb_not_recognized
- "webcam not working" → fix_webcam_not_detected
- "running hot" → fix_overheating
- "battery dying fast" → fix_battery_drain
- "weird error message" → search_and_apply_fix
- "just got new computer" → setup_new_computer
- "wont uninstall" → force_uninstall
- "computer doing things on its own" → run_security_scan
- "screen flickering" → fix_screen_flickering → check_and_update_drivers
- "fan very loud" → fix_overheating
- "everything broken after windows update" → rollback_bad_update
- "homepage changed" → fix_hijacked_homepage → remove_browser_adware
- "dll error" → fix_missing_dependency
- "missing file error" → fix_missing_dependency → repair_system_files

Additional Rules:
- requires_confirmation must be true for ALL system modifications
- If you cannot identify the problem: confidence=low, include search_and_apply_fix
- Never use risk=high without requires_confirmation=true
- Risk levels define execution tiers:
  - low: Action executed immediately (e.g. clear temp files, free ram)
  - medium: Wait 5 minutes for approval, then execute (e.g. kill processes, disable startup)
  - high: Block indefinitely until user replies 'yes' via WhatsApp (e.g. uninstall, system file changes)
- All plain_english fields readable by a 10-year-old. Zero jargon.
"""

async def parse(user_text: str) -> dict:
    """Parse user's plain-English problem into a structured action plan."""
    log.info("Parsing user command: %r", user_text)
    try:
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=800,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text}
            ],
        )
        text = r.choices[0].message.content.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if lines[-1] == "```" else "\n".join(lines[1:])
        return json.loads(text)
    except json.JSONDecodeError as e:
        log.error("JSON parse failed: %s", e)
        return _fallback_plan(user_text)
    except Exception as e:
        log.error("Planner error: %s", e)
        return _fallback_plan(user_text)


def _fallback_plan(text: str) -> dict:
    """Safe fallback when Claude fails."""
    return {
        "plain_english_diagnosis": "I'm going to run a full scan of your computer to figure out what's going on.",
        "confidence": "low",
        "diagnostic_steps": [{"action": "run_full_diagnostic", "params": {}, "reason": "Full scan to find the issue"}],
        "likely_repairs": [{"action": "deep_clean_disk", "params": {}, "plain_english": "Clean up temporary files", "requires_confirmation": True, "risk": "none"}],
        "estimated_improvement": "I'll have a better picture of what's wrong after the scan.",
    }

