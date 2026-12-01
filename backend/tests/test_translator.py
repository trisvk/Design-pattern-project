from uuid import uuid4

from domain.devices.entity import Device
from infrastructure.adapters.sensors.mqtt import MqttSensorAdapter


def make_device():
    return Device(
        id=uuid4(),
        device_type="moisture_sensor",
        role="sensor",
        device_family="edge",
        display_name="Test sensor",
        default_config={"protocol": "http"},
    )


def test_translates_dict_with_default_mqtt_source():
    device = make_device()

    reading = MqttSensorAdapter().translate(device, {"value": "0.41", "unit": "vwc"})

    assert reading.device_id == device.id
    assert reading.value == 0.41          # string converted to float
    assert reading.unit == "vwc"
    assert reading.source == "mqtt"       # default keeps old behaviour


def test_device_http_uses_same_translator_with_http_source():
    device = make_device()

    reading = MqttSensorAdapter().translate(
        device, {"value": 0.3, "unit": "vwc"}, source="http"
    )

    assert reading.source == "http"
    assert reading.value == 0.3
