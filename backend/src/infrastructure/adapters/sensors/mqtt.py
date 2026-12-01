from datetime import datetime, timezone

from domain.devices.entity import Device
from domain.sensors.reading import Reading


class MqttSensorAdapter:
    """Phase 5 translator: device payload dict → normalized Reading.

    Used by the MQTT subscriber (source "mqtt") and by device HTTP
    (source "http"). The default keeps existing callers and tests valid.
    """

    def translate(
        self,
        device: Device,
        payload: dict,
        source: str = "mqtt",
    ) -> Reading:
        return Reading(
            device_id=device.id,
            value=float(payload["value"]),
            unit=str(payload["unit"]),
            source=source,
            recorded_at=datetime.now(timezone.utc),
        )
