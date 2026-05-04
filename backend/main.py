"""
theITguy — FastAPI Backend Entry Point
Handles WebSocket streaming, HTTP routes, and background monitoring.
"""
import asyncio
import logging
import os
import sys

import psutil
import uvicorn
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from dotenv import load_dotenv

load_dotenv()

# ── Add backend dir to path ────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(__file__))

from core import monitor, memory, streamer, executor, planner, whatsapp
from diagnostic import full_scan as scanner
from cron import weekly_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
log = logging.getLogger("theITguy")

app = FastAPI(title="theITguy Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Startup ───────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    log.info("theITguy backend starting…")
    # Start weekly report scheduler
    weekly_report.start_scheduler()
    
    # Start the monitor loop
    asyncio.create_task(monitor.monitor_loop())
    log.info("Monitor loop started. Backend ready on port %s", os.getenv("TASK_PILOT_PORT", 8765))


# ─── WebSocket ─────────────────────────────────────────────────────────────
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    streamer.register(websocket)
    log.info("WebSocket client connected")

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "chat_message":
                # Route desktop chat to the Brain
                from core import brain, executor
                
                text = data.get("text", "")
                brain.log_whatsapp_msg("desktop", text, True)
                
                # Send typing status
                await streamer.stream_status(websocket, "Thinking…")
                
                decision = await brain.process_event("whatsapp_message", text, "desktop")
                
                action_type = decision.get("action", "chat")
                msg_out = decision.get("message", "")
                action_name = decision.get("action_name")
                params = decision.get("params", {})
                
                if msg_out:
                    brain.log_whatsapp_msg("desktop", msg_out, False)
                    await websocket.send_json({
                        "type": "chat_response",
                        "message": msg_out,
                        "action_type": action_type,
                        "action_name": action_name,
                        "params": params
                    })
                    
                if action_type == "execute":
                    # Brain decided to execute immediately (or user approved via desktop chat)
                    import asyncio
                    asyncio.create_task(executor.run_repair_action(action_name, params, websocket))
                    
                elif action_type == "research_web":
                    query = decision.get("params", {}).get("query", action_name)
                    async def _run_research_and_reply():
                        from core import internet
                        results = await internet.research_software(query)
                        follow_up = await brain.process_event("research_result", json.dumps(results), "desktop")
                        if follow_up.get("message"):
                            brain.log_whatsapp_msg("desktop", follow_up["message"], False)
                            await websocket.send_json({
                                "type": "chat_response",
                                "message": follow_up["message"],
                                "action_type": follow_up.get("action"),
                                "action_name": follow_up.get("action_name"),
                                "params": follow_up.get("params", {})
                            })
                    import asyncio
                    asyncio.create_task(_run_research_and_reply())
                    
                elif action_type == "list_accounts":
                    from core import vault
                    services = vault.get_all_services()
                    reply = "Accounts I manage: " + ", ".join(services) if services else "No accounts in the vault yet."
                    brain.log_whatsapp_msg("desktop", reply, False)
                    await websocket.send_json({
                        "type": "chat_response",
                        "message": reply,
                        "action_type": "chat"
                    })
                    
                elif action_type == "delete_account":
                    from core import vault
                    service = params.get("service", "")
                    if vault.delete_service(service):
                        reply = f"Removed {service} from the vault."
                    else:
                        reply = f"Couldn't find '{service}' in the vault."
                    brain.log_whatsapp_msg("desktop", reply, False)
                    await websocket.send_json({
                        "type": "chat_response",
                        "message": reply,
                        "action_type": "chat"
                    })
                
                await streamer.stream_status(websocket, "Monitoring your computer")

            elif msg_type == "user_command":
                asyncio.create_task(
                    executor.handle_user_command(data["text"], websocket)
                )

            elif msg_type == "run_scan":
                asyncio.create_task(
                    executor.handle_full_scan(websocket)
                )

            elif msg_type == "confirm":
                await executor.resolve_confirmation(
                    data["action_id"],
                    data["confirmed"],
                    websocket,
                )

            elif msg_type == "quick_fix":
                asyncio.create_task(
                    executor.handle_quick_fix(data["issue_id"], websocket)
                )

            elif msg_type == "run_action":
                asyncio.create_task(
                    executor.handle_run_action(data["action"], data.get("params", {}), websocket)
                )

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        log.info("WebSocket client disconnected")
    except Exception as e:
        log.error("WebSocket error: %s", e)
    finally:
        streamer.unregister(websocket)


# ─── HTTP Routes ───────────────────────────────────────────────────────────
@app.get("/health/live")
async def live_health():
    """Fast live metrics — polled every 5s by UI."""
    try:
        cpu  = psutil.cpu_percent(interval=0.3)
        mem  = psutil.virtual_memory()
        disk = psutil.disk_usage("/") if os.name != "nt" else psutil.disk_usage("C:\\")
        score = await memory.get_latest_health_score()
        return {
            "cpu":    round(cpu, 1),
            "ram":    round(mem.percent, 1),
            "disk":   round(disk.percent, 1),
            "score":  score,
            "status": "ok",
        }
    except Exception as e:
        return {"error": str(e), "status": "error"}


@app.get("/health/history")
async def health_history():
    """7-day health score history for the graph."""
    return await memory.get_health_log(days=7)


@app.get("/health/repairs")
async def repair_history():
    return await memory.get_repair_history()


@app.get("/ping")
async def ping():
    return {"status": "ok", "service": "theITguy"}

# ─── Twilio Webhook ────────────────────────────────────────────────────────
@app.post("/api/whatsapp")
async def whatsapp_webhook(request: Request):
    """Webhook for incoming Twilio WhatsApp messages."""
    form_data = await request.form()
    incoming_msg = form_data.get("Body", "")
    sender = form_data.get("From", "user")

    log.info("Incoming WhatsApp from %s: %s", sender, incoming_msg)

    if not incoming_msg:
        return PlainTextResponse("OK")

    # Route everything through the Brain — it decides action + message
    response_text = await whatsapp.handle_incoming(incoming_msg, sender)

    # If Brain returned a chat reply, send it to the user
    if response_text and response_text != "OK":
        await whatsapp.send_message(response_text)

    return PlainTextResponse("OK")


# ─── Entry ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("TASK_PILOT_PORT", 8765))
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=port,
        log_level="info",
        reload=False,
    )

