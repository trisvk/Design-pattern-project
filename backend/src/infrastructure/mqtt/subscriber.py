import json
import logging
from typing import Callable
from urllib.parse import urlparse
from uuid import UUID

logger = logging.getLogger("uvicorn.error")

READING_TOPIC = "greenhouse/devices/+/reading"

ReadingHandler = Callable[[UUID, dict], None]


def reading_topic_device_id(topic: str) -> UUID | None:
    parts = topic.split("/")
    if len(parts) != 4 or parts[:2] != ["greenhouse", "devices"] or parts[3] != "reading":
        return None
    try:
        return UUID(parts[2])
    except ValueError:
        return None


def config_topic(device_id: UUID) -> str:
    return f"greenhouse/devices/{device_id}/config"


class MqttGateway:
    def __init__(self, broker_url: str, on_reading: ReadingHandler):
        url = urlparse(broker_url)
        self._host = url.hostname or "localhost"
        self._port = url.port or 1883
        self._on_reading = on_reading
        self._client = None

    def start(self) -> None:

        import paho.mqtt.client as mqtt

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_connect = self._handle_connect
        client.on_message = self._handle_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.connect_async(self._host, self._port)
        client.loop_start()           # network loop in its own thread
        self._client = client
        logger.info("MQTT subscriber connecting to %s:%s", self._host, self._port)

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None

    def publish_config(self, device_id: UUID, interval_seconds: int, tracking_enabled: bool) -> None:
        """Retained config so the device gets it even if it connects later."""
        if self._client is None:
            return
        message = json.dumps({
            "sampling_interval_seconds": interval_seconds,
            "tracking_enabled": tracking_enabled,
        })
        self._client.publish(config_topic(device_id), message, qos=1, retain=True)

    def _handle_connect(self, client, userdata, flags, reason_code, properties) -> None:
        client.subscribe(READING_TOPIC)
        logger.info("MQTT subscribed to %s (%s)", READING_TOPIC, reason_code)

    def _handle_message(self, client, userdata, message) -> None:
        device_id = reading_topic_device_id(message.topic)
        if device_id is None:
            logger.warning("Dropped MQTT message on unexpected topic %s", message.topic)
            return

        try:
            payload = json.loads(message.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            logger.warning("Dropped MQTT message with invalid JSON on %s", message.topic)
            return

        if not isinstance(payload, dict):
            logger.warning("Dropped MQTT message that is not a JSON object on %s", message.topic)
            return

        try:
            self._on_reading(device_id, payload)
        except Exception:
            logger.exception("Failed to ingest MQTT reading for %s", device_id)


_active_gateway: MqttGateway | None = None


def set_active_gateway(gateway: MqttGateway | None) -> None:
    global _active_gateway
    _active_gateway = gateway


def get_active_gateway() -> MqttGateway | None:
    return _active_gateway
