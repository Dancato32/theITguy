"""
WebSocket connection manager — broadcasts to all connected clients.
"""
import logging
from typing import Set
from fastapi import WebSocket

log = logging.getLogger("streamer")

_clients: Set[WebSocket] = set()
_pending_confirmations: dict = {}  # action_id → asyncio.Event + data


def register(ws: WebSocket):
    _clients.add(ws)
    log.info("Client registered. Total: %d", len(_clients))


def unregister(ws: WebSocket):
    _clients.discard(ws)
    log.info("Client unregistered. Total: %d", len(_clients))


async def broadcast(payload: dict):
    """Send a message to ALL connected clients."""
    dead = set()
    for ws in _clients:
        try:
            await ws.send_json(payload)
        except Exception:
            dead.add(ws)
    for ws in dead:
        _clients.discard(ws)


async def send(ws: WebSocket, payload: dict):
    """Send a message to ONE specific client."""
    try:
        await ws.send_json(payload)
    except Exception as e:
        log.warning("Failed to send to client: %s", e)
        _clients.discard(ws)


async def stream_status(ws: WebSocket, message: str):
    await send(ws, {"type": "status", "message": message})


async def stream_step(ws: WebSocket, message: str, detail: str = None):
    payload = {"type": "repair_step", "message": message}
    if detail:
        payload["detail"] = detail
    await send(ws, payload)


async def request_confirmation(ws: WebSocket, confirm_data: dict) -> bool:
    """
    Push a confirm_required message to the UI and wait for the user's response.
    Returns True if confirmed, False if cancelled.
    """
    import asyncio
    import uuid

    action_id = str(uuid.uuid4())
    event = asyncio.Event()
    _pending_confirmations[action_id] = {"event": event, "confirmed": False}

    await send(ws, {
        "type":      "confirm_required",
        "action_id": action_id,
        **confirm_data,
    })

    try:
        await asyncio.wait_for(event.wait(), timeout=120)
    except asyncio.TimeoutError:
        _pending_confirmations.pop(action_id, None)
        return False

    result = _pending_confirmations.pop(action_id, {}).get("confirmed", False)
    return result


def resolve_confirmation(action_id: str, confirmed: bool):
    if action_id in _pending_confirmations:
        _pending_confirmations[action_id]["confirmed"] = confirmed
        _pending_confirmations[action_id]["event"].set()

