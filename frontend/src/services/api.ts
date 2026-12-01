export type HealthResponse = {
  status: string
  db: "ok" | "fail"
}

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"


async function getApiError(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const data = await response.json()

    if (typeof data.detail === "string") {
      return data.detail
    }
  } catch {

  }

  return fallback
}


// =========================
// Health
// =========================

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`)

  if (!response.ok) {
    throw new Error("Failed to fetch health status")
  }

  return response.json()
}


// =========================
// Sensors
// =========================

export type SensorDto = {
  id: string
  device_type: string
  display_name: string | null
  default_config: Record<string, unknown>
}

export async function fetchSensors(): Promise<SensorDto[]> {
  const response = await fetch(`${API_BASE_URL}/api/sensors`)

  if (!response.ok) {
    throw new Error("Failed to fetch sensors")
  }

  return response.json()
}

export async function createSensor(
  type: string,
  displayName?: string,
): Promise<SensorDto> {
  const response = await fetch(`${API_BASE_URL}/api/sensors`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      type,
      display_name: displayName ?? null,
    }),
  })

  if (!response.ok) {
    throw new Error("Failed to create sensor")
  }

  return response.json()
}


// =========================
// Devices
// =========================

export type DeviceFamily = "simulation" | "edge"

export interface DeviceDto {
  id: string
  device_type: string
  role: string
  device_family: DeviceFamily
  display_name: string | null
  default_config: Record<string, unknown>
  state: string | null
  allowed_commands: string[]
}


type DeviceFilters = {
  family?: DeviceFamily
  role?: string
}

export async function fetchDevices(
  filters: DeviceFilters = {},
): Promise<DeviceDto[]> {
  const params = new URLSearchParams()

  if (filters.family) {
    params.set("family", filters.family)
  }

  if (filters.role) {
    params.set("role", filters.role)
  }

  const query = params.toString()

  const url = query
    ? `${API_BASE_URL}/api/devices?${query}`
    : `${API_BASE_URL}/api/devices`

  const response = await fetch(url)

  if (!response.ok) {
    throw new Error("Failed to fetch devices")
  }

  return response.json()
}

export async function provisionDeviceFamily(
  family: DeviceFamily,
): Promise<DeviceDto[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/devices/provision?family=${encodeURIComponent(family)}`,
    {
      method: "POST",
    },
  )

  if (!response.ok) {
    throw new Error("Failed to provision device family")
  }

  return response.json()
}


// =========================
// Locations / Zones
// =========================

export interface LocationDto {
  id: string
  name: string
}

export interface ZoneDto {
  id: string
  location_id: string
  name: string
  moisture_threshold_low: number
  moisture_threshold_high: number
  schedule: Record<string, unknown>
}

export interface LocationConfigDto {
  location: LocationDto
  zones: ZoneDto[]
}

export interface ZoneRequest {
  name: string
  moisture_threshold_low: number
  moisture_threshold_high: number
  schedule?: Record<string, unknown>
}

export interface CreateLocationConfigRequest {
  location_name: string
  zones: ZoneRequest[]
}


// GET /api/locations
export async function fetchLocations(): Promise<LocationDto[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations`,
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to load locations",
      ),
    )
  }

  return response.json()
}


// POST /api/locations/config
export async function createLocationConfig(
  request: CreateLocationConfigRequest,
): Promise<LocationConfigDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/config`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to create location",
      ),
    )
  }

  return response.json()
}


// GET /api/locations/{location_id}/config
export async function fetchLocationConfig(
  locationId: string,
): Promise<LocationConfigDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/config`,
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to load location configuration",
      ),
    )
  }

  return response.json()
}


// DELETE /api/locations/{location_id}
export async function deleteLocation(
  locationId: string,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}`,
    {
      method: "DELETE",
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to delete location",
      ),
    )
  }
}


// POST /api/locations/{location_id}/zones
export async function addZone(
  locationId: string,
  request: ZoneRequest,
): Promise<ZoneDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/zones`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to add zone",
      ),
    )
  }

  return response.json()
}


// PATCH /api/locations/{location_id}/zones/{zone_id}
export async function updateZone(
  locationId: string,
  zoneId: string,
  request: ZoneRequest,
): Promise<ZoneDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/zones/${zoneId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to update zone",
      ),
    )
  }

  return response.json()
}


// DELETE /api/locations/{location_id}/zones/{zone_id}
export async function deleteZone(
  locationId: string,
  zoneId: string,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/zones/${zoneId}`,
    {
      method: "DELETE",
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to delete zone",
      ),
    )
  }
}


// =========================
// Zone device assignment
// =========================

// PATCH /api/devices/{id}/zone
export async function assignDeviceToZone(
  deviceId: string,
  zoneId: string | null,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/devices/${deviceId}/zone`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        zone_id: zoneId,
      }),
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to assign device",
      ),
    )
  }
}


// GET /api/locations/{location_id}/zones/{zone_id}/devices
export async function fetchZoneDevices(
  locationId: string,
  zoneId: string,
): Promise<DeviceDto[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/zones/${zoneId}/devices`,
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to load zone devices",
      ),
    )
  }

  return response.json()
}

// =========================
// Sensor readings / sampling
// =========================

export interface ReadingDto {
  device_id: string
  value: number
  unit: string
  source: "simulation" | "mqtt" | "vendor" | "http"
  recorded_at: string
}


export interface SamplingSettings {
  sampling_interval_seconds: number
  tracking_enabled: boolean
}


// POST /api/sensors/{id}/read
export async function readSensorNow(
  deviceId: string,
): Promise<ReadingDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/sensors/${deviceId}/read`,
    {
      method: "POST",
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to read sensor",
      ),
    )
  }

  return response.json()
}


// GET /api/sensors/{id}/readings?limit=1
export async function fetchSensorReadings(
  deviceId: string,
  limit = 1,
): Promise<ReadingDto[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/sensors/${deviceId}/readings?limit=${limit}`,
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to load sensor readings",
      ),
    )
  }

  return response.json()
}


// PATCH /api/devices/{id}/sampling
export async function updateSampling(
  deviceId: string,
  settings: SamplingSettings,
): Promise<SamplingSettings> {
  const response = await fetch(
    `${API_BASE_URL}/api/devices/${deviceId}/sampling`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(settings),
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to update sampling",
      ),
    )
  }

  return response.json()
}


// =========================
// Automation strategies
// =========================

export type StrategyKey =
  | "conservative"
  | "aggressive"

export interface AutomationStrategyResponse {
  location_id: string
  strategy_key: StrategyKey
}

export interface RecommendationDto {
  location_id: string
  strategy_key: StrategyKey
  action: string
  reason: string
}


// PUT /api/locations/{location_id}/automation
export async function saveAutomationStrategy(
  locationId: string,
  strategyKey: StrategyKey,
): Promise<AutomationStrategyResponse> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/automation`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        strategy_key: strategyKey,
      }),
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to save automation strategy",
      ),
    )
  }

  return response.json()
}


// POST /api/locations/{location_id}/automation/evaluate
export async function evaluateAutomation(
  locationId: string,
): Promise<RecommendationDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/automation/evaluate`,
    {
      method: "POST",
    },
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to evaluate automation strategy",
      ),
    )
  }

  return response.json()
}

export interface OverviewDeviceDto {
  id: string
  device_type: string
  role: string
  display_name: string | null
}

export interface OverviewReadingDto {
  device_id: string
  value: number
  unit: string
  recorded_at: string
  tracking_enabled: boolean
  sampling_interval_seconds: number
}

export interface OverviewZoneDto {
  id: string
  name: string
  moisture_threshold_low: number
  moisture_threshold_high: number
  devices: OverviewDeviceDto[]
  latest_readings: OverviewReadingDto[]
}

export interface LocationOverviewDto {
  location: LocationDto
  device_counts: {
    sensor: number
    actuator: number
  }
  zones: OverviewZoneDto[]
  strategy_key: string | null
  last_recommendation: {
    action: string
    reason: string
  } | null
}

export async function fetchLocationOverview(
  locationId: string,
): Promise<LocationOverviewDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/overview`,
  )

  if (!response.ok) {
    throw new Error(
      await getApiError(
        response,
        "Failed to load location overview",
      ),
    )
  }

  return response.json()
}

// =========================
// Actuator executions (Phase 9)
// =========================

export interface ExecutionDto {
  id: string
  device_id: string
  success: boolean
  policy_applied: string[]
  message: string | null
  created_at: string
}

export async function fetchExecutions(limit = 20): Promise<ExecutionDto[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/actuators/executions?limit=${limit}`,
  )
  if (!response.ok) {
    throw new Error(await getApiError(response, "Failed to fetch executions"))
  }
  return response.json()
}

export async function applyActuatorDemo(
  deviceId: string,
  command: string,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/actuators/${deviceId}/apply`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command, payload: {} }),
    },
  )
  if (!response.ok) {
    throw new Error(await getApiError(response, "Apply failed"))
  }
}

// =========================
// Commands (Phase 10)
// =========================

export type CommandStatus = "success" | "failed" | "rejected"

export interface CommandLogDto {
  id: string
  command_type: string
  device_id: string
  payload: Record<string, unknown>
  status: CommandStatus
  error_message: string | null
  created_at: string
}

export async function submitCommand(
  deviceId: string,
  commandType: string,
  payload: Record<string, unknown> = {},
): Promise<CommandLogDto> {
  const response = await fetch(`${API_BASE_URL}/api/commands`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command_type: commandType, device_id: deviceId, payload }),
  })

  // 409 (rejected) still returns a log row
  if (response.ok || response.status === 409) {
    return response.json()
  }
  throw new Error(await getApiError(response, "Command failed"))
}

export async function fetchCommandHistory(limit = 50): Promise<CommandLogDto[]> {
  const response = await fetch(`${API_BASE_URL}/api/commands?limit=${limit}`)
  if (!response.ok) {
    throw new Error(await getApiError(response, "Failed to fetch command history"))
  }
  return response.json()
}

// =========================
// Alerts (Phase 11)
// =========================

export interface AlertDto {
  id: string
  location_id: string | null
  zone_id: string | null
  device_id: string | null
  severity: "info" | "warning" | "critical"
  message: string
  event_type: string
  status: "active" | "resolved"
  created_at: string
  acknowledged_at: string | null
}

type AlertFilters = {
  status?: "active" | "resolved"
  locationId?: string
  zoneId?: string
  limit?: number
}

export async function fetchAlerts(filters: AlertFilters = {}): Promise<AlertDto[]> {
  const params = new URLSearchParams()
  if (filters.status) params.set("status", filters.status)
  if (filters.locationId) params.set("location_id", filters.locationId)
  if (filters.zoneId) params.set("zone_id", filters.zoneId)
  params.set("limit", String(filters.limit ?? 50))

  const response = await fetch(`${API_BASE_URL}/api/alerts?${params}`)
  if (!response.ok) {
    throw new Error(await getApiError(response, "Failed to fetch alerts"))
  }
  return response.json()
}