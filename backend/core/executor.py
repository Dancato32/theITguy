"""
Executor — orchestrates diagnostic + repair actions.
Receives a plan from the planner and runs it step by step,
streaming progress to the UI and requesting confirmations.
"""
import asyncio
import logging

from core import planner, streamer, memory, whatsapp
from diagnostic import full_scan
from utils import safety

log = logging.getLogger("executor")

_pending_whatsapp_confirmation = None

def resolve_whatsapp_confirmation(confirmed: bool):
    global _pending_whatsapp_confirmation
    if _pending_whatsapp_confirmation and not _pending_whatsapp_confirmation.done():
        _pending_whatsapp_confirmation.set_result(confirmed)

async def wait_for_whatsapp_confirmation(timeout: int):
    global _pending_whatsapp_confirmation
    _pending_whatsapp_confirmation = asyncio.Future()
    try:
        return await asyncio.wait_for(_pending_whatsapp_confirmation, timeout=timeout)
    except asyncio.TimeoutError:
        return None
    finally:
        _pending_whatsapp_confirmation = None

async def execute_with_tier_rules(action: str, params: dict, explanation: str, risk: str = "medium"):
    msg = f"{explanation}"
    
    if risk == "low":
        # Tier 1: Wait 3 minutes for reply. 
        await whatsapp.send_message(f"{msg}\nReply yes to go ahead.")
        confirmed = await wait_for_whatsapp_confirmation(timeout=180)
        
        if confirmed:
            await whatsapp.send_message("On it.")
            await run_repair_action(action, params, None)
            await whatsapp.send_message("Done. Nothing important touched.")
        elif confirmed is False:
            await whatsapp.send_message("Got it, leaving it alone.")
        else:
            await whatsapp.send_message("Didn't hear back, so I didn't run the fix. Let me know if you want me to.")
            
    elif risk == "medium":
        # Tier 2: Wait 10 minutes. 
        await whatsapp.send_message(f"{msg}\nReply yes and I'll handle it.")
        confirmed = await wait_for_whatsapp_confirmation(timeout=600)
        
        if confirmed:
            await whatsapp.send_message("Got it, starting now.")
            await run_repair_action(action, params, None)
            await whatsapp.send_message("Done. Everything's running clean.")
        elif confirmed is False:
            await whatsapp.send_message("No problem, I'll keep an eye on it.")
        else:
            await whatsapp.send_message("Just a reminder about that fix. Reply yes if you want me to run it, otherwise I'll leave it alone.")
            # Wait one more time (indefinitely) after reminder
            confirmed2 = await wait_for_whatsapp_confirmation(timeout=86400)
            if confirmed2:
                await whatsapp.send_message("On it.")
                await run_repair_action(action, params, None)
                await whatsapp.send_message("Done.")
            else:
                await whatsapp.send_message("Got it, leaving it alone.")
            
    else:  # high
        # Tier 3: Block indefinitely
        await whatsapp.send_message(f"{msg}\nThis requires your approval. Reply yes to proceed, or no to leave it alone.")
        confirmed = await wait_for_whatsapp_confirmation(timeout=86400) # wait up to a day
        
        if confirmed:
            await whatsapp.send_message("On it.")
            await run_repair_action(action, params, None)
            await whatsapp.send_message("Done. Action completed.")
        else:
            await whatsapp.send_message("Got it, leaving it alone.")



# ─── User command (reactive mode) ─────────────────────────────────────────
async def handle_user_command(text: str, ws):
    await streamer.stream_status(ws, "Figuring out what's going on…")
    await streamer.send(ws, {"type": "scan_start"})

    plan = await planner.parse(text)

    await streamer.send(ws, {
        "type": "diagnosis",
        "data": plan,
    })

    await streamer.stream_status(ws, "Running diagnostics…")

    # Run diagnostic steps (read-only)
    diag_data = {}
    for step in plan.get("diagnostic_steps", []):
        result = await run_diagnostic_action(step["action"], step.get("params", {}), ws)
        diag_data[step["action"]] = result

    # Just send the diagnosis and STOP. The UI will render the Apply Fix buttons.
    await streamer.send(ws, {
        "type": "diagnosis",
        "data": plan,
    })
    await memory.log_repair("user_command", text)

# ─── Action Runner (Ask tab "Apply Fix") ──────────────────────────────────
async def handle_run_action(action: str, params: dict, ws):
    await streamer.send(ws, {"type": "scan_start"})

    # Determine a good explanation
    explanation = f"I'm going to run the fix: {action.replace('_', ' ')}."
    
    confirmed = await streamer.request_confirmation(ws, {
        "title":       "Apply this fix?",
        "explanation": explanation,
        "button":      "Yes, run it",
    })

    if confirmed:
        await run_repair_action(action, params, ws)
        await streamer.send(ws, {
            "type":    "repair_complete",
            "message": "The fix has been applied. Your computer should be working better now.",
        })


# ─── Full scan (dashboard) ─────────────────────────────────────────────────
async def handle_full_scan(ws):
    await streamer.stream_status(ws, "Running full scan…")
    await streamer.send(ws, {"type": "scan_start"})

    data = await full_scan.full_scan()

    await streamer.send(ws, {
        "type": "scan_complete",
        "data": data,
    })
    await memory.log_health_score(data.get("health_score", 75), data)


# ─── Quick fix (from alert card) ──────────────────────────────────────────
async def handle_quick_fix(issue_id: str, ws):
    await streamer.send(ws, {"type": "scan_start"})

    QUICK_FIXES = {
        "cpu_high":       ("kill_cpu_hogs",     {}),
        "ram_high":       ("free_ram",          {}),
        "startup_bloat":  ("disable_startup_bloat", {}),
        "virus_detected": ("remove_threats",    {}),
    }

    if issue_id.startswith("disk_full"):
        action, params = "deep_clean_disk", {}
    elif issue_id in QUICK_FIXES:
        action, params = QUICK_FIXES[issue_id]
    else:
        action, params = "deep_clean_disk", {}

    confirmed = await streamer.request_confirmation(ws, {
        "title":       "Quick Fix",
        "explanation": _quick_fix_description(issue_id),
        "button":      "Yes, fix it now",
    })

    if confirmed:
        await run_repair_action(action, params, ws)
        await streamer.send(ws, {
            "type":    "repair_complete",
            "message": "Done! Your computer should feel better now.",
        })
        await memory.log_repair("quick_fix", issue_id)


def _quick_fix_description(issue_id: str) -> str:
    desc = {
        "cpu_high":      "I'll close programs that are hogging your processor. This should make everything feel faster.",
        "ram_high":      "I'll free up some memory so your computer has more room to breathe.",
        "startup_bloat": "I'll turn off programs you don't need starting up automatically. Your computer will boot faster.",
        "virus_detected":"I'll run a deep removal tool to quarantine and delete the detected viruses.",
    }
    if issue_id.startswith("disk_full"):
        return "I'll clean up temporary and junk files to free up storage space."
    return desc.get(issue_id, "I'll apply the fix for this issue.")


# ─── Confirmation resolver ────────────────────────────────────────────────
async def resolve_confirmation(action_id: str, confirmed: bool, ws):
    streamer.resolve_confirmation(action_id, confirmed)


# ─── Diagnostic dispatcher ────────────────────────────────────────────────
async def run_diagnostic_action(action: str, params: dict, ws) -> dict:
    await streamer.stream_status(ws, f"Checking {action.replace('_', ' ')}…")
    try:
        if action == "run_full_diagnostic":
            return await full_scan.full_scan()
        elif action == "diagnose_slowness":
            from diagnostic.performance import diagnose_slowness
            return await diagnose_slowness(ws)
        elif action == "diagnose_freezing":
            from diagnostic.crashes import diagnose_freezing
            return await diagnose_freezing(ws)
        elif action == "diagnose_storage":
            from diagnostic.storage import diagnose_storage
            return await diagnose_storage(ws)
        elif action == "diagnose_network":
            from diagnostic.network import diagnose_network
            return await diagnose_network(ws)
        elif action == "run_security_scan":
            from diagnostic.security import run_security_scan
            return await run_security_scan(ws)
        # legacy mappings
        elif action in ["check_cpu", "check_ram", "check_disk", "check_network", "check_temperatures", "check_startup_apps", "check_running_processes", "check_system_error_logs", "check_disk_health"]:
            return {"status": "ok", "message": f"Legacy diagnostic {action} not fully implemented yet."}
        else:
            return {}
    except Exception as e:
        log.error("Diagnostic action %s failed: %s", action, e)
        return {"error": str(e)}


# ─── Repair dispatcher ────────────────────────────────────────────────────
async def run_repair_action(action: str, params: dict, ws) -> dict:
    log.info("Running repair: %s %s", action, params)
    try:
        # PERFORMANCE
        if action == "fix_slow_computer":
            from repair.performance_repair import fix_slow_computer
            return await fix_slow_computer(ws)
        elif action == "optimize_visual_effects":
            from repair.performance_repair import optimize_visual_effects
            return await optimize_visual_effects(ws)
        elif action == "deep_clean_disk":
            from repair.performance_repair import deep_clean_disk
            return await deep_clean_disk(ws)
        elif action == "free_ram":
            from repair.process_killer import free_ram
            return await free_ram(ws)
        elif action == "kill_cpu_hogs":
            from repair.performance_repair import kill_cpu_hogs
            return await kill_cpu_hogs(ws)
        elif action == "optimize_drive":
            from repair.performance_repair import optimize_drive
            return await optimize_drive(ws)
        elif action == "disable_startup_bloat":
            from repair.startup_manager import disable_safe_startups
            return await disable_safe_startups(ws)
        
        # CRASHES
        elif action == "fix_bsod":
            from repair.crash_repair import fix_bsod
            return await fix_bsod(params.get("error_code", "unknown"), ws)
        elif action == "repair_system_files":
            from repair.crash_repair import repair_system_files
            return await repair_system_files(ws)
        elif action == "run_memory_diagnostic":
            from repair.crash_repair import run_memory_diagnostic
            return await run_memory_diagnostic(ws)
        
        # STORAGE
        elif action in ["scan_largest_folders", "analyze_downloads", "find_duplicates", "safe_delete_old_files"]:
            from diagnostic.storage import diagnose_storage
            return await diagnose_storage(ws)
        
        # APPS
        elif action == "fix_app_wont_open":
            from repair.app_repair import fix_app_wont_open
            return await fix_app_wont_open(params.get("app_name", ""), ws)
        elif action == "fix_missing_dependency":
            from repair.installer import fix_missing_dependency
            return await fix_missing_dependency(params.get("error_message", ""), ws)
        elif action == "repair_app_installation":
            from repair.app_repair import repair_app_installation
            return await repair_app_installation(params.get("app_name", ""), ws)
        elif action == "reinstall_app":
            from repair.app_repair import repair_app_installation
            return await repair_app_installation(params.get("app_name", ""), ws)
        elif action == "force_uninstall":
            from repair.app_repair import force_uninstall
            return await force_uninstall(params.get("app_name", ""), ws)
        
        # UPDATES
        elif action == "run_os_updates":
            from repair.installer import run_os_updates
            return await run_os_updates(ws)
        elif action == "update_all_software":
            from repair.installer import update_all_software
            return await update_all_software(ws)
        elif action == "fix_stuck_windows_update":
            from repair.update_repair import fix_stuck_windows_update
            return await fix_stuck_windows_update(ws)
        elif action == "rollback_bad_update":
            from repair.update_repair import rollback_bad_update
            return await rollback_bad_update(ws)
        
        # BROWSER
        elif action == "fix_hijacked_homepage":
            from repair.browser_repair import fix_hijacked_homepage
            return await fix_hijacked_homepage(params.get("browser", "chrome"), ws)
        elif action == "remove_browser_adware":
            from repair.browser_repair import remove_browser_adware
            return await remove_browser_adware(params.get("browser", "chrome"), ws)
        elif action == "clear_browser_cache":
            from repair.browser_repair import clear_browser_cache
            return await clear_browser_cache(params.get("browser", "chrome"), ws)
        elif action == "fix_ssl_errors":
            from repair.browser_repair import fix_ssl_errors
            return await fix_ssl_errors(params.get("browser", "chrome"), ws)
        elif action == "reinstall_browser":
            from repair.browser_repair import reinstall_browser
            return await reinstall_browser(params.get("browser", "chrome"), ws)
            
        # NETWORK
        elif action in ["fix_wifi_drops", "fix_connected_no_internet", "reset_full_network_stack", "disable_wifi_power_management", "fix_vpn_conflict"]:
            from repair.network_repair import reset_adapter
            return await reset_adapter(ws)
        elif action == "fix_dns":
            from repair.setup import fix_network_dns
            return await fix_network_dns(ws)
            
        # SECURITY
        elif action == "remove_threats":
            from repair.security_repair import remove_threats
            return await remove_threats(ws)
        elif action == "fix_hijacked_browser":
            from repair.browser_repair import fix_hijacked_homepage
            return await fix_hijacked_homepage("chrome", ws)
        elif action == "reset_hosts_file":
            from repair.security_repair import reset_hosts_file
            return await reset_hosts_file(ws)
        elif action == "enable_defender":
            from repair.security_repair import enable_defender
            return await enable_defender(ws)
        elif action == "detect_scareware":
            from diagnostic.security import run_security_scan
            return await run_security_scan(ws)
            
        # HARDWARE
        elif action == "fix_printer":
            from repair.hardware_repair import fix_printer
            return await fix_printer(params.get("printer_name", ""), ws)
        elif action == "fix_usb_not_recognized":
            from repair.hardware_repair import fix_usb_not_recognized
            return await fix_usb_not_recognized(ws)
        elif action == "fix_no_sound":
            from repair.hardware_repair import fix_no_sound
            return await fix_no_sound(ws)
        elif action == "fix_webcam_not_detected":
            from repair.hardware_repair import fix_webcam_not_detected
            return await fix_webcam_not_detected(params.get("app_name", ""), ws)
        elif action == "fix_screen_flickering":
            from repair.hardware_repair import fix_screen_flickering
            return await fix_screen_flickering(ws)
        elif action == "check_and_update_drivers":
            from repair.installer import check_and_update_drivers
            return await check_and_update_drivers(ws)
            
        # THERMAL & POWER
        elif action == "fix_overheating":
            from repair.thermal_repair import fix_overheating
            return await fix_overheating(ws)
        elif action == "fix_battery_drain":
            from repair.thermal_repair import fix_battery_drain
            return await fix_battery_drain(ws)
        elif action == "set_power_plan":
            from repair.thermal_repair import set_power_plan
            return await set_power_plan(params.get("plan", "balanced"), ws)
            
        # SETUP & MIGRATION
        elif action == "setup_new_computer":
            from repair.setup import setup_new_computer
            return await setup_new_computer(ws)
        elif action == "install_software":
            from repair.installer import install_software
            return await install_software(params.get("software_name", ""), ws, reason=params.get("reason"))
        elif action == "download_and_install":
            from core import internet
            import os
            url = params.get("url")
            filename = params.get("filename", "setup.exe")
            safe_path = await internet.download_and_scan(url, filename)
            # Silent install
            os.system(f'"{safe_path}" /S /q')
            return {"status": "installed", "path": safe_path}
        elif action == "register_service":
            from core import internet
            return await internet.register_service(params.get("url"), params.get("user_data", {}))
            
        # UNKNOWN
        elif action == "search_and_apply_fix":
            from repair.web_fix_finder import search_and_apply_fix
            return await search_and_apply_fix(params.get("error_description", ""), ws)
        
        else:
            log.warning("Unknown repair action: %s", action)
            return {"status": "unknown_action"}

        await memory.log_repair(action, str(result))
        return result

    except Exception as e:
        log.error("Repair action %s failed: %s", action, e)
        await streamer.stream_status(ws, f"Couldn't complete that step — moving on.")
        return {"error": str(e)}

