from uuid import UUID

from infrastructure.mqtt.subscriber import config_topic, reading_topic_device_id

DEVICE_ID = "00000000-0000-0000-0000-000000000003"


def test_reading_topic_gives_device_id():
    assert reading_topic_device_id(f"greenhouse/devices/{DEVICE_ID}/reading") == UUID(DEVICE_ID)


def test_other_topics_are_dropped():
    assert reading_topic_device_id(f"greenhouse/devices/{DEVICE_ID}/config") is None
    assert reading_topic_device_id("greenhouse/devices/not-a-uuid/reading") is None
    assert reading_topic_device_id("other/topic") is None


def test_config_topic_shape():
    assert config_topic(UUID(DEVICE_ID)) == f"greenhouse/devices/{DEVICE_ID}/config"
