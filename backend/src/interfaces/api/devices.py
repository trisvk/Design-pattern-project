import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from application.devices.dto import (
    AssignZoneRequestDto,
    DeviceDto,
)
from application.devices.family_service import (
    ActuatorNotFoundError,
    DeviceFamilyService,
)
from application.alerts.subscribers import build_event_bus
from application.devices.mappers import devices_to_dtos
from application.locations.zone_assignment_service import (
    ZoneAssignmentService,
)
from application.readings.dto import ReadingDto
from application.readings.service import ReadingIngest
from domain.actuators.state import IllegalTransitionError
from infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from infrastructure.db import get_db
from infrastructure.mqtt.subscriber import get_active_gateway
from infrastructure.persistence.actuator_state_repository import (
    ActuatorStateRepository,
)
from infrastructure.persistence.device_repository import DeviceRepository
from infrastructure.persistence.location_repository import LocationRepository
from infrastructure.persistence.reading_repository import ReadingRepository


router = APIRouter(
    prefix="/api/devices",
    tags=["devices"],
)


class SamplingRequest(BaseModel):
    sampling_interval_seconds: int
    tracking_enabled: bool


class SamplingResponse(BaseModel):
    sampling_interval_seconds: int
    tracking_enabled: bool


logger = logging.getLogger(__name__)


class DeviceReadingRequest(BaseModel):
    value: float
    unit: str


class TransitionRequest(BaseModel):
    target: str


class TransitionResponse(BaseModel):
    state: str
    allowed_commands: list[str]


@router.get("", response_model=list[DeviceDto])
def list_devices(
    family: str | None = Query(default=None),
    role: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[DeviceDto]:
    service = DeviceFamilyService(
        DeviceRepository(db),
        ActuatorStateRepository(db),
    )

    return service.list_device_dtos(
        device_family=family,
        role=role,
    )


@router.post(
    "/provision",
    response_model=list[DeviceDto],
    status_code=status.HTTP_201_CREATED,
)
def provision_devices(
    family: str = Query(...),
    db: Session = Depends(get_db),
) -> list[DeviceDto]:
    state_repo = ActuatorStateRepository(db)

    service = DeviceFamilyService(
        DeviceRepository(db),
        state_repo,
    )

    try:
        devices = service.provision_family(family)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    actuator_ids = [
        device.id
        for device in devices
        if device.role == "actuator" and device.id is not None
    ]

    states = state_repo.get_states(actuator_ids)

    return devices_to_dtos(devices, states)


@router.patch(
    "/{id}/zone",
    status_code=status.HTTP_204_NO_CONTENT,
)
def assign_device_zone(
    id: UUID,
    request: AssignZoneRequestDto,
    db: Session = Depends(get_db),
):
    service = ZoneAssignmentService(
        DeviceRepository(db),
        LocationRepository(db),
    )

    success = service.assign(id, request.zone_id)

    if not success:
        raise HTTPException(
            status_code=404,
            detail="Device or zone not found",
        )

    return None


@router.patch(
    "/{device_id}/sampling",
    response_model=SamplingResponse,
)
def update_sampling(
    device_id: UUID,
    body: SamplingRequest,
    db: Session = Depends(get_db),
) -> SamplingResponse:
    if body.sampling_interval_seconds < 5:
        raise HTTPException(
            status_code=400,
            detail="Sampling interval must be at least 5 seconds",
        )

    repo = DeviceRepository(db)

    device = repo.update_sampling(
        device_id,
        body.sampling_interval_seconds,
        body.tracking_enabled,
    )

    if device is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found",
        )

    # protocol=mqtt: also publish a retained config message, only when a broker is configured.
    # protocol=http: the device reads GET /sampling itself, so nothing is pushed.
    gateway = get_active_gateway()
    if gateway is not None and device.default_config.get("protocol") == "mqtt":
        gateway.publish_config(
            device.id,
            device.sampling_interval_seconds,
            device.tracking_enabled,
        )

    return SamplingResponse(
        sampling_interval_seconds=device.sampling_interval_seconds,
        tracking_enabled=device.tracking_enabled,
    )


@router.post(
    "/{device_id}/transition",
    response_model=TransitionResponse,
)
def transition_device(
    device_id: UUID,
    body: TransitionRequest,
    db: Session = Depends(get_db),
) -> TransitionResponse:
    service = DeviceFamilyService(
        DeviceRepository(db),
        ActuatorStateRepository(db),
        event_bus=build_event_bus(db),
    )

    try:
        result = service.transition_actuator(
            device_id,
            body.target,
        )

    except ActuatorNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except IllegalTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return TransitionResponse(**result)


@router.get(
    "/{device_id}/sampling",
    response_model=SamplingResponse,
    summary="Device HTTP: get sampling config",
    description="An ESP32-style device reads how often to sample and whether "
                "tracking is on. The backend never polls the device.",
)
def get_sampling(
    device_id: UUID,
    db: Session = Depends(get_db),
) -> SamplingResponse:
    row = DeviceRepository(db).get_device_row(device_id)

    if row is None:
        raise HTTPException(status_code=404, detail="Device not found")

    return SamplingResponse(
        sampling_interval_seconds=row.sampling_interval_seconds,
        tracking_enabled=row.tracking_enabled,
    )


@router.post(
    "/{device_id}/readings",
    response_model=ReadingDto,
    status_code=status.HTTP_201_CREATED,
    summary="Device HTTP: post one reading",
    description="Body { value, unit } → Phase 5 translator (source 'http') → "
                "ReadingIngest. Ingest publishes reading.created only when "
                "tracking is on. Unknown device: logged and dropped (404).",
)
def post_device_reading(
    device_id: UUID,
    body: DeviceReadingRequest,
    db: Session = Depends(get_db),
) -> ReadingDto:
    devices = DeviceRepository(db)
    row = devices.get_device_row(device_id)

    if row is None or row.role != "sensor":
        logger.warning("Dropped device reading for unknown sensor %s", device_id)
        raise HTTPException(status_code=404, detail="Device not found")

    device = devices._row_to_device(row)

    # Same translator as MQTT, only the source differs
    reading = MqttSensorAdapter().translate(
        device,
        body.model_dump(),
        source="http",
    )

    ingest = ReadingIngest(devices, ReadingRepository(db), build_event_bus(db))
    return ingest.record(device_id, reading)
