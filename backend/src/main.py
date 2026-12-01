import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from scalar_fastapi import get_scalar_api_reference

from infrastructure.settings import settings
from interfaces.api.devices import router as devices_router
from interfaces.api.health import router as health_router
from interfaces.api.sensors import router as sensors_router
from interfaces.api.locations import router as locations_router
from interfaces.api.automation import router as automation_router
from interfaces.api.overview import router as overview_router
from interfaces.api.actuators import router as actuators_router
from interfaces.api.commands import router as commands_router
from interfaces.api.alerts import router as alerts_router
from interfaces.api.ws import router as ws_router
from application.alerts.subscribers import build_event_bus
from application.readings.sampler import SimulationSampler
from application.readings.service import ReadingIngest
from application.realtime.connection_manager import manager
from infrastructure.db import SessionLocal
from infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from infrastructure.mqtt.subscriber import MqttGateway, set_active_gateway
from infrastructure.persistence.device_repository import DeviceRepository
from infrastructure.persistence.reading_repository import ReadingRepository

logger = logging.getLogger(__name__)

SAMPLER_TICK_SECONDS = 1  


def run_sampler_once() -> None:
    """One sampler pass with its own DB session and the same bus wiring as requests."""
    db = SessionLocal()
    try:
        devices = DeviceRepository(db)
        readings = ReadingRepository(db)
        ingest = ReadingIngest(devices, readings, build_event_bus(db))
        SimulationSampler(devices, readings, ingest).run_once(datetime.now(timezone.utc))
    finally:
        db.close()


async def sampler_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(run_sampler_once)
        except Exception:
            logger.exception("Sampler run failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=SAMPLER_TICK_SECONDS)
        except asyncio.TimeoutError:
            pass


def ingest_mqtt_reading(device_id: UUID, payload: dict) -> None:
    """Broker payload → Phase 5 translator (source mqtt) → ReadingIngest. Same path as device HTTP."""
    db = SessionLocal()
    try:
        devices = DeviceRepository(db)
        row = devices.get_device_row(device_id)

        if row is None or row.role != "sensor":
            logger.warning("Dropped MQTT reading for unknown sensor %s", device_id)
            return

        reading = MqttSensorAdapter().translate(
            devices._row_to_device(row),
            payload,
            source="mqtt",
        )
        ReadingIngest(devices, ReadingRepository(db), build_event_bus(db)).record(device_id, reading)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager.bind_loop(asyncio.get_running_loop())
    stop = asyncio.Event()
    task = asyncio.create_task(sampler_loop(stop))

    # Optional MQTT subscriber: only when a broker URL is set
    gateway: MqttGateway | None = None
    if settings.mqtt_broker_url:
        try:
            gateway = MqttGateway(settings.mqtt_broker_url, ingest_mqtt_reading)
            gateway.start()
            set_active_gateway(gateway)
        except Exception:
            logger.exception("MQTT subscriber not started; continuing without it")
            gateway = None

    yield

    stop.set()
    await task
    if gateway is not None:
        gateway.stop()
        set_active_gateway(None)

app = FastAPI(
    title="Smart Greenhouse API",
    version="0.1.0",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(sensors_router)
app.include_router(devices_router)
app.include_router(locations_router)
app.include_router(automation_router)
app.include_router(overview_router)
app.include_router(actuators_router)
app.include_router(commands_router)
app.include_router(alerts_router)
app.include_router(ws_router)

@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "Smart Greenhouse API",
        "api_reference": "/scalar",
        "openapi": "/openapi.json",
    }


@app.get("/scalar", include_in_schema=False)
async def scalar():
    return get_scalar_api_reference(
        openapi_url=app.openapi_url,
        title=app.title,
    )