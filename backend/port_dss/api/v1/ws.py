"""
port_dss.api.v1.ws
──────────────────
WebSocket endpoint and connection manager.

Architecture:
  - ConnectionManager holds all active WS connections (in-memory per process).
  - The event bus (core/events.py) calls broadcast() whenever a domain event fires.
  - For multi-replica deployments, the Redis subscriber (started at app lifespan)
    relays cross-process events to local connections.

Client message format:
  { "event": "schedule.optimized" | "truck.queue_updated" | ..., "payload": {...} }
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import structlog

from port_dss.core.events import subscribe, Events
from port_dss.core.redis import get_redis, Channels

log = structlog.get_logger(__name__)

router = APIRouter()


class ConnectionManager:
    """Thread-safe WebSocket connection registry."""

    def __init__(self):
        # client_id → list of active WebSocket connections
        self._connections: dict[str, list[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, client_id: str) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.setdefault(client_id, []).append(websocket)
        log.info("ws_connected", client_id=client_id, total=self.total_connections)

    async def disconnect(self, websocket: WebSocket, client_id: str) -> None:
        async with self._lock:
            conns = self._connections.get(client_id, [])
            if websocket in conns:
                conns.remove(websocket)
            if not conns:
                self._connections.pop(client_id, None)
        log.info("ws_disconnected", client_id=client_id, total=self.total_connections)

    async def broadcast(self, event: str, payload: Any) -> None:
        """Send a message to every connected client."""
        message = json.dumps({"event": event, "payload": payload}, default=str)
        dead: list[tuple[str, WebSocket]] = []

        for client_id, sockets in list(self._connections.items()):
            for ws in sockets:
                try:
                    await ws.send_text(message)
                except Exception:
                    dead.append((client_id, ws))

        # Clean up dead connections
        for client_id, ws in dead:
            await self.disconnect(ws, client_id)

    async def send_personal(self, client_id: str, event: str, payload: Any) -> None:
        """Send to a specific client only."""
        message = json.dumps({"event": event, "payload": payload}, default=str)
        for ws in list(self._connections.get(client_id, [])):
            try:
                await ws.send_text(message)
            except Exception:
                await self.disconnect(ws, client_id)

    @property
    def total_connections(self) -> int:
        return sum(len(v) for v in self._connections.values())


# Singleton manager shared across the app
manager = ConnectionManager()


# ── Register event bus handlers ───────────────────────────────────────────────

async def _on_schedule_optimized(payload: dict) -> None:
    await manager.broadcast(Events.SCHEDULE_OPTIMIZED, payload)

async def _on_berth_allocated(payload: dict) -> None:
    await manager.broadcast(Events.BERTH_ALLOCATED, payload)

async def _on_berth_conflict(payload: dict) -> None:
    await manager.broadcast(Events.BERTH_CONFLICT, payload)

async def _on_truck_queue_updated(payload: dict) -> None:
    await manager.broadcast(Events.TRUCK_QUEUE_UPDATED, payload)

async def _on_crane_status(payload: dict) -> None:
    await manager.broadcast(Events.CRANE_STATUS_CHANGED, payload)

async def _on_kpi(payload: dict) -> None:
    await manager.broadcast(Events.KPI_SNAPSHOT, payload)

async def _on_alert(payload: dict) -> None:
    await manager.broadcast(Events.ALERT_RAISED, payload)


def register_event_handlers() -> None:
    """Call once at startup to wire event bus → WebSocket broadcast."""
    subscribe(Events.SCHEDULE_OPTIMIZED,  _on_schedule_optimized)
    subscribe(Events.BERTH_ALLOCATED,     _on_berth_allocated)
    subscribe(Events.BERTH_CONFLICT,      _on_berth_conflict)
    subscribe(Events.TRUCK_QUEUE_UPDATED, _on_truck_queue_updated)
    subscribe(Events.CRANE_STATUS_CHANGED,_on_crane_status)
    subscribe(Events.KPI_SNAPSHOT,        _on_kpi)
    subscribe(Events.ALERT_RAISED,        _on_alert)


# ── Redis cross-process relay ─────────────────────────────────────────────────

async def start_redis_relay() -> None:
    """
    Background task: subscribe to all Redis pub/sub channels and relay messages
    to local WebSocket clients.  Runs for the lifetime of the process.
    """
    r = await get_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe(
        Channels.SCHEDULE_UPDATE,
        Channels.BERTH_CONFLICT,
        Channels.TRUCK_GATE_EVENT,
        Channels.CRANE_STATUS,
        Channels.ALERT,
    )
    log.info("redis_relay_started")

    async for message in pubsub.listen():
        if message["type"] != "message":
            continue
        try:
            data    = json.loads(message["data"])
            event   = data.pop("event", "unknown")
            await manager.broadcast(event, data)
        except Exception as exc:
            log.warning("redis_relay_error", error=str(exc))


# ── WebSocket route ───────────────────────────────────────────────────────────

@router.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    """
    Connect to the live event stream.

    Clients identify themselves with a client_id (e.g. browser session UUID).
    All domain events are pushed as JSON:
      { "event": "schedule.optimized", "payload": { ... } }

    The client can also send a ping to keep the connection alive:
      → { "type": "ping" }
      ← { "type": "pong" }
    """
    await manager.connect(websocket, client_id)
    try:
        # Send initial connection acknowledgement
        await websocket.send_json({
            "event": "connection.established",
            "payload": {
                "client_id": client_id,
                "message":   "Connected to Port DSS live event stream",
            },
        })

        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        await manager.disconnect(websocket, client_id)
