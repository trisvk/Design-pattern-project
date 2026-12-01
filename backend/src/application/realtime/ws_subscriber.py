from dataclasses import asdict
from datetime import datetime
from uuid import UUID


def _jsonable(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def to_payload(event) -> dict:
    """Event dataclass → plain dict with UUIDs/datetimes as strings."""
    return {key: _jsonable(value) for key, value in asdict(event).items()}


class DashboardSubscriber:
    """Forwards bus events to every open dashboard socket. No business logic."""

    def __init__(self, manager):
        self._manager = manager

    def forward(self, event) -> None:
        self._manager.broadcast_threadsafe(
            {"type": event.event_type, "payload": to_payload(event)}
        )
