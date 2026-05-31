"""
port_dss.core.events
────────────────────
Lightweight in-process event bus built on Python asyncio.
Domain services emit events; WebSocket hub and background tasks listen.

For cross-process fanout (multiple backend replicas), events are also
forwarded to Redis pub/sub channels (see core/redis.py).
"""
import asyncio
from collections import defaultdict
from typing import Any, Callable, Coroutine

from port_dss.core.redis import publish, Channels

# ── Type aliases ──────────────────────────────────────────────────────────────
Handler = Callable[[dict], Coroutine[Any, Any, None]]

# ── In-process subscriber registry ───────────────────────────────────────────
_subscribers: dict[str, list[Handler]] = defaultdict(list)


def subscribe(event_type: str, handler: Handler) -> None:
    """Register an async handler for a named event type."""
    _subscribers[event_type].append(handler)


def unsubscribe(event_type: str, handler: Handler) -> None:
    """Remove a previously registered handler."""
    _subscribers[event_type] = [
        h for h in _subscribers[event_type] if h is not handler
    ]


async def emit(event_type: str, payload: dict) -> None:
    """
    Emit an event to all in-process subscribers AND publish to Redis so
    other backend replicas receive it through the WebSocket broker.

    Events are fired concurrently; individual handler failures are logged
    but do not block other handlers.
    """
    full_payload = {"event": event_type, **payload}

    # In-process delivery
    tasks = [
        asyncio.create_task(_safe_call(handler, full_payload))
        for handler in _subscribers.get(event_type, [])
    ]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)

    # Cross-process delivery via Redis
    channel = _EVENT_CHANNEL_MAP.get(event_type, Channels.ALERT)
    await publish(channel, full_payload)


async def _safe_call(handler: Handler, payload: dict) -> None:
    """Call a handler and swallow exceptions to protect other subscribers."""
    try:
        await handler(payload)
    except Exception as exc:
        import structlog
        log = structlog.get_logger()
        log.warning("event_handler_failed", handler=handler.__name__, error=str(exc))


# ── Event type constants ──────────────────────────────────────────────────────
class Events:
    SCHEDULE_OPTIMIZED    = "schedule.optimized"
    BERTH_ALLOCATED       = "berth.allocated"
    BERTH_CONFLICT        = "berth.conflict"
    VESSEL_ARRIVED        = "vessel.arrived"
    VESSEL_DEPARTED       = "vessel.departed"
    TRUCK_GATE_IN         = "truck.gate_in"
    TRUCK_GATE_OUT        = "truck.gate_out"
    TRUCK_QUEUE_UPDATED   = "truck.queue_updated"
    CRANE_STATUS_CHANGED  = "crane.status_changed"
    CRANE_ASSIGNED        = "crane.assigned"
    KPI_SNAPSHOT          = "kpi.snapshot"
    ALERT_RAISED          = "alert.raised"


# Map internal event names → Redis channel names
_EVENT_CHANNEL_MAP: dict[str, str] = {
    Events.SCHEDULE_OPTIMIZED:   Channels.SCHEDULE_UPDATE,
    Events.BERTH_ALLOCATED:      Channels.SCHEDULE_UPDATE,
    Events.BERTH_CONFLICT:       Channels.BERTH_CONFLICT,
    Events.TRUCK_GATE_IN:        Channels.TRUCK_GATE_EVENT,
    Events.TRUCK_GATE_OUT:       Channels.TRUCK_GATE_EVENT,
    Events.TRUCK_QUEUE_UPDATED:  Channels.TRUCK_GATE_EVENT,
    Events.CRANE_STATUS_CHANGED: Channels.CRANE_STATUS,
    Events.CRANE_ASSIGNED:       Channels.CRANE_STATUS,
    Events.ALERT_RAISED:         Channels.ALERT,
}
