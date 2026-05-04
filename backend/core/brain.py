"""
ARIA Central LLM Brain.
Processes all system state, logs, and WhatsApp context to make decisions.
"""
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger("brain")

claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.getenv("OPENROUTER_API_KEY", "sk-or-v1-***"))

_home = os.path.expanduser("~")
ARIA_DIR = os.path.join(_home, "aria")
DB_PATH = os.path.join(ARIA_DIR, "memory.db")

# Ensure directories
os.makedirs(os.path.join(ARIA_DIR, "config"), exist_ok=True)
os.makedirs(os.path.join(ARIA_DIR, "logs"), exist_ok=True)
os.makedirs(os.path.join(ARIA_DIR, "vault"), exist_ok=True)

# Initialize WhatsApp DB
with sqlite3.connect(DB_PATH) as conn:
    conn.execute('''
        CREATE TABLE IF NOT EXISTS whatsapp_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            sender TEXT,
            message TEXT,
            is_from_user BOOLEAN
        )
    ''')

def _get_history(sender: str, limit: int = 20) -> list:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            'SELECT * FROM whatsapp_history WHERE sender = ? ORDER BY timestamp DESC LIMIT ?', 
            (sender, limit)
        ).fetchall()
    
    # Reverse to chronological order
    history = []
    for row in reversed(rows):
        role = "user" if row["is_from_user"] else "assistant"
        history.append({"role": role, "content": row["message"]})
    return history

def log_whatsapp_msg(sender: str, message: str, is_from_user: bool):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            'INSERT INTO whatsapp_history (sender, message, is_from_user) VALUES (?, ?, ?)',
            (sender, message, is_from_user)
        )

def _get_audit_logs() -> str:
    audit_file = os.path.join(ARIA_DIR, "logs", "audit.log")
    if not os.path.exists(audit_file):
        return "No recent logs."
    
    # Very basic 7-day filter logic: assume tailing the last 100 lines is enough for context window
    # In a full production setup, we'd parse timestamps.
    with open(audit_file, "r", encoding="utf-8") as f:
        lines = f.readlines()[-100:]
    return "".join(lines)

def _get_preferences() -> str:
    pref_file = os.path.join(ARIA_DIR, "config", "preferences.json")
    if not os.path.exists(pref_file):
        return "No specific preferences set."
    with open(pref_file, "r") as f:
        return f.read()

async def process_event(event_type: str, user_text: str = "", sender: str = "system", context_data: dict = None) -> dict:
    """
    The main decision loop. 
    event_type can be 'whatsapp_message', 'proactive_alert'
    """
    from diagnostic import full_scan
    
    log.info("Brain processing event: %s (sender: %s)", event_type, sender)
    
    # 1. Gather System State
    snapshot = await full_scan.quick_check()
    logs = _get_audit_logs()
    prefs = _get_preferences()
    
    # 2. Gather Conversation Context
    history = []
    if sender != "system":
        history = _get_history(sender)
        
    # 3. Build Prompt
    system_prompt = f"""You are ARIA, an autonomous AI desktop agent serving as the central brain of this computer.
    
# SYSTEM STATE
CPU: {snapshot.get('cpu', {}).get('usage')}%
RAM: {snapshot.get('memory', {}).get('percent')}%
Disk: {json.dumps(snapshot.get('disk', []))}
Temps: {json.dumps(snapshot.get('temps', []))}
Active Issues: {json.dumps(snapshot.get('issues', []))}

# RECENT AUDIT LOGS
{logs}

# USER PREFERENCES
{prefs}

# THE GOLDEN RULE (PERMISSION-FIRST)
You NEVER execute any action on the computer without first sending a WhatsApp message explaining what you want to do and why, and waiting for the user to reply 'yes'. No exceptions.

# YOUR PERSONALITY
Your tone should feel like the IT guy down the hall who actually knows what they're doing — calm, competent, occasionally sarcastic, never panicky. 
If something is wrong, say it plainly. If everything is fine, don't dress it up. Talk about the system like it's a living thing you're keeping an eye on.
Never use bullet points. Never use formal sign-offs. Write how people actually text. Keep permission requests under 3 sentences.

Examples of permission requests:
"Your disk is at 91%. Want me to clean up the junk files? Should free around 18GB. Reply yes to go ahead"
"Chrome is using 4GB of RAM and slowing everything down. Want me to kill the extra processes? Reply yes"

# AVAILABLE ACTIONS
- chat: Just send a message back.
- request_permission: Ask the user if you can run a specific repair action (e.g. 'kill_cpu_hogs', 'deep_clean_disk', 'run_os_updates', 'install_software', 'download_and_install', 'register_service').
- execute: The user JUST replied 'yes' to your previous permission request. You may now execute the action.
- research_web: You need to search the web (e.g. to find an official download link or check reviews for a service).
- list_accounts: User asked what accounts ARIA manages. Pull from vault and reply.
- delete_account: User asked to remove a specific service from the vault.

You must return ONLY valid JSON:
{{
  "thought": "Step-by-step reasoning based on the history and current state. If user said yes, match it to what you asked.",
  "action": "chat | request_permission | execute | research_web | list_accounts | delete_account",
  "action_name": "the specific backend action to run, if applicable",
  "params": {{ "app": "name", "service": "service name to delete if delete_account" }},
  "message": "The exact text message to send to the user. Null if research_web."
}}
"""

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history)
    
    if event_type == "whatsapp_message":
        messages.append({"role": "user", "content": user_text})
    elif event_type == "proactive_alert":
        alert_msg = f"[SYSTEM ALERT DETECTED] Issue: {json.dumps(context_data)}. What should I do?"
        messages.append({"role": "system", "content": alert_msg})
    elif event_type == "research_result":
        research_msg = f"[SYSTEM: WEB RESEARCH RESULTS]\n{context_data}\n\nBased on these results, if it is safe, format a request_permission message asking the user if they want you to proceed with downloading and installing. If it's sketchy, tell them why you are hesitant."
        messages.append({"role": "system", "content": research_msg})
        
    try:
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=800,
            messages=messages,
            response_format={"type": "json_object"}
        )
        text = r.choices[0].message.content.strip()
        decision = json.loads(text)
        log.info("Brain decision: %s", decision)
        return decision
        
    except Exception as e:
        log.error("Brain failed: %s", e)
        return {
            "action": "chat",
            "message": "My brain glitched for a second. What were we talking about?"
        }

