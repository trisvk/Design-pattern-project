from sqlalchemy.orm import Session

from domain.events.bus import EventBus
from domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)
from application.realtime.connection_manager import manager
from application.realtime.ws_subscriber import DashboardSubscriber
from infrastructure.persistence.alert_repository import AlertRepository
from infrastructure.persistence.location_repository import LocationRepository


class ThresholdSubscriber:
    """Rule: a moisture reading below the zone's low threshold → ThresholdCrossed."""

    def __init__(self, bus: EventBus, zone_lookup):
        self._bus = bus
        self._zones = zone_lookup

    def on_reading(self, event: ReadingCreated) -> None:
        if event.unit != "vwc" or event.zone_id is None:
            return   # not a moisture reading, or device has no zone → no threshold

        zone = self._zones.get_zone_by_id(event.zone_id)
        if zone is None:
            return

        low = float(zone.moisture_threshold_low)
        if event.value < low:
            self._bus.publish(
                ThresholdCrossed(
                    device_id=event.device_id,
                    location_id=event.location_id,
                    zone_id=event.zone_id,
                    moisture=event.value,
                    threshold=low,
                )
            )


class AlertPersistenceSubscriber:
    """Saves an alerts row for important events, then announces it."""

    def __init__(self, alert_repo, bus: EventBus | None = None):
        self._repo = alert_repo
        self._bus = bus

    def on_threshold(self, event: ThresholdCrossed) -> None:
        row = self._repo.add(
            device_id=event.device_id,
            location_id=event.location_id,
            zone_id=event.zone_id,
            severity="warning",
            message=f"Moisture {event.moisture:.2f} below zone low {event.threshold:.2f}",
            event_type=event.event_type,
        )
        self._announce(row)

    def on_command_failed(self, event: CommandFailed) -> None:
        row = self._repo.add(
            device_id=event.device_id,
            location_id=event.location_id,
            zone_id=event.zone_id,
            severity="warning",
            message=f"Command {event.command_type} failed: {event.error_message}",
            event_type=event.event_type,
        )
        self._announce(row)

    def on_state_changed(self, event: ActuatorStateChanged) -> None:
        if event.new_state != "error":
            return   # only entering "error" is worth an alert

        row = self._repo.add(
            device_id=event.device_id,
            location_id=event.location_id,
            zone_id=event.zone_id,
            severity="critical",
            message="Actuator entered error",
            event_type="state.changed",
        )
        self._announce(row)

    def _announce(self, row) -> None:
        """Publish AlertCreated after the insert, so the dashboard socket hears it."""
        if self._bus is None:
            return
        self._bus.publish(
            AlertCreated(
                id=row.id,
                device_id=row.device_id,
                location_id=row.location_id,
                zone_id=row.zone_id,
                severity=row.severity,
                message=row.message,
                alert_type=row.event_type,
                created_at=row.created_at,
            )
        )


def build_event_bus(db: Session) -> EventBus:
    """Composition root: one bus per request, with all subscribers attached."""
    bus = EventBus()

    thresholds = ThresholdSubscriber(bus, LocationRepository(db))
    alerts = AlertPersistenceSubscriber(AlertRepository(db), bus)
    dashboard = DashboardSubscriber(manager)          # Phase 12

    # Phase 11: rules + persistence
    bus.subscribe(ReadingCreated, thresholds.on_reading)
    bus.subscribe(ThresholdCrossed, alerts.on_threshold)
    bus.subscribe(CommandFailed, alerts.on_command_failed)
    bus.subscribe(ActuatorStateChanged, alerts.on_state_changed)

    # Phase 12: forward to the dashboard WebSocket
    bus.subscribe(ReadingCreated, dashboard.forward)
    bus.subscribe(AlertCreated, dashboard.forward)
    bus.subscribe(ActuatorStateChanged, dashboard.forward)

    return bus
