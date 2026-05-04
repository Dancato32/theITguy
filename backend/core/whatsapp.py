"""
WhatsApp messaging interface via Twilio.
Handles sending proactive alerts, receiving commands, and IT Guy persona chat.
"""
import asyncio
import json
import logging
import os
import re

from twilio.rest import Client
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger("whatsapp")

TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")  # e.g., whatsapp:+1234567890
USER_NUMBER = os.getenv("USER_PHONE_NUMBER")      # e.g., whatsapp:+0987654321

# Initialize clients if environment variables are present
twilio_client = Client(TWILIO_SID, TWILIO_TOKEN) if TWILIO_SID else None
ai_client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.getenv("OPENROUTER_API_KEY", "sk-or-v1-***"))


async def send_message(text: str):
    """Send a WhatsApp message to the registered user."""
    if not twilio_client or not TWILIO_NUMBER or not USER_NUMBER:
        log.warning("Twilio not configured. Skipping WhatsApp message: %s", text)
        return

    try:
        # Strip any accidental markdown (WhatsApp uses simple formatting)
        text = re.sub(r'[*_~`]', '', text)
        msg = twilio_client.messages.create(
            body=text,
            from_=TWILIO_NUMBER if TWILIO_NUMBER.startswith('whatsapp:') else f"whatsapp:{TWILIO_NUMBER}",
            to=USER_NUMBER if USER_NUMBER.startswith('whatsapp:') else f"whatsapp:{USER_NUMBER}"
        )
        log.info("WhatsApp sent: %s", msg.sid)
    except Exception as e:
        log.error("Failed to send WhatsApp message: %s", e)


async def handle_incoming(body: str, sender: str = "user") -> str:
    """
    Process incoming WhatsApp messages by routing them entirely through the ARIA Brain.
    """
    from core import brain, executor
    
    # Log incoming message to DB
    brain.log_whatsapp_msg(sender, body, True)
    
    # Let the Brain decide what to do
    decision = await brain.process_event("whatsapp_message", body, sender)
    
    action_type = decision.get("action", "chat")
    msg_out = decision.get("message")
    
    # If the brain generated a message, log it and send it
    if msg_out:
        brain.log_whatsapp_msg(sender, msg_out, False)
        # We return it to the FastAPI webhook to send, or send it directly.
        # It's cleaner to return it if FastAPI expects it, but since some actions take time,
        # we might just return the text.
    
    if action_type == "execute":
        # The user granted permission — run the repair async and text when done
        action_name = decision.get("action_name")
        params = decision.get("params", {})
        risk = params.get("risk", "high")  # default high for safety
        asyncio.create_task(executor.run_repair_action(action_name, params, None))

    elif action_type == "request_permission":
        # Brain wants to ask permission — route through tier rules
        action_name = decision.get("action_name", "")
        params = decision.get("params", {})
        explanation = msg_out or f"I want to run: {action_name}"
        risk = params.get("risk", decision.get("risk", "medium"))
        asyncio.create_task(executor.execute_with_tier_rules(action_name, params, explanation, risk))
        # The tier function sends its own WhatsApp messages — don't send msg_out again
        return "OK"
        
    elif action_type == "research_web":
        query = decision.get("params", {}).get("query", decision.get("action_name", ""))
        
        async def _run_research_and_ask():
            from core import internet
            results = await internet.research_software(query)
            follow_up = await brain.process_event("research_result", json.dumps(results), sender)
            if follow_up.get("message"):
                await send_message(follow_up["message"])
                brain.log_whatsapp_msg(sender, follow_up["message"], False)
                
        asyncio.create_task(_run_research_and_ask())
        if not msg_out:
            msg_out = "Looking into that now..."
            brain.log_whatsapp_msg(sender, msg_out, False)

    elif action_type == "list_accounts":
        from core import vault
        services = vault.get_all_services()
        if services:
            msg_out = "Accounts I manage: " + ", ".join(services) + ". Text 'remove [service]' to delete one."
        else:
            msg_out = "No accounts in the vault yet."
        brain.log_whatsapp_msg(sender, msg_out, False)

    elif action_type == "delete_account":
        from core import vault
        service = decision.get("params", {}).get("service", "")
        if service and vault.delete_service(service):
            msg_out = f"Removed {service} from the vault. Credentials gone."
        else:
            msg_out = f"Couldn't find '{service}' in the vault."
        brain.log_whatsapp_msg(sender, msg_out, False)

    return msg_out or "OK"


