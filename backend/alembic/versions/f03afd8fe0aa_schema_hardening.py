"""schema_hardening

Revision ID: f03afd8fe0aa
Revises: c94151e227c8
Create Date: 2026-11-25 12:35:52.462123

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f03afd8fe0aa'
down_revision: Union[str, Sequence[str], None] = 'c94151e227c8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Fixed ids so the seed is idempotent (running it twice does nothing new)
DEMO_LOCATION_ID = "00000000-0000-0000-0000-000000000001"
DEMO_ZONE_ID = "00000000-0000-0000-0000-000000000002"
DEMO_SENSOR_ID = "00000000-0000-0000-0000-000000000003"


def upgrade() -> None:
    """Upgrade schema."""

    # ---------- Indexes for live traffic ----------
    # Event feed filtered by location (newest first)
    op.create_index(
        "ix_alerts_location_created_at",
        "alerts",
        ["location_id", sa.text("created_at DESC")],
    )

    # Event feed filtered by zone
    op.create_index("ix_alerts_zone_id", "alerts", ["zone_id"])

    # History lookups per device
    op.create_index("ix_command_log_device_id", "command_log", ["device_id"])
    op.create_index(
        "ix_actuator_execution_log_device_id",
        "actuator_execution_log",
        ["device_id"],
    )

    # Devices listed per location
    op.create_index("ix_devices_location_id", "devices", ["location_id"])

    # ---------- Idempotent demo seed ----------
    # Demo location
    op.execute(f"""
        INSERT INTO locations (id, name)
        VALUES ('{DEMO_LOCATION_ID}', 'Demo greenhouse')
        ON CONFLICT (id) DO NOTHING
    """)

    # Demo zone (low threshold 0.30 → some simulated readings raise alerts)
    op.execute(f"""
        INSERT INTO zones (id, location_id, name,
                           moisture_threshold_low, moisture_threshold_high, schedule)
        VALUES ('{DEMO_ZONE_ID}', '{DEMO_LOCATION_ID}', 'Demo zone',
                0.30, 0.70, '{{}}'::jsonb)
        ON CONFLICT (id) DO NOTHING
    """)

    # Live simulation sensor: 5-second interval, tracking on, assigned to the zone
    op.execute(f"""
        INSERT INTO devices (id, device_type, role, device_family, display_name,
                             default_config, location_id, zone_id,
                             sampling_interval_seconds, tracking_enabled)
        VALUES ('{DEMO_SENSOR_ID}', 'moisture_sensor', 'sensor', 'simulation',
                'Demo moisture sensor (live)',
                '{{"protocol": "simulation"}}'::jsonb,
                '{DEMO_LOCATION_ID}', '{DEMO_ZONE_ID}',
                5, true)
        ON CONFLICT (id) DO NOTHING
    """)


def downgrade() -> None:
    """Downgrade schema."""

    # ---------- Remove seed (reverse order: device → zone → location) ----------
    op.execute(f"DELETE FROM devices WHERE id = '{DEMO_SENSOR_ID}'")
    op.execute(f"DELETE FROM zones WHERE id = '{DEMO_ZONE_ID}'")
    op.execute(f"DELETE FROM locations WHERE id = '{DEMO_LOCATION_ID}'")

    # ---------- Drop indexes ----------
    op.drop_index("ix_devices_location_id", table_name="devices")
    op.drop_index(
        "ix_actuator_execution_log_device_id",
        table_name="actuator_execution_log",
    )
    op.drop_index("ix_command_log_device_id", table_name="command_log")
    op.drop_index("ix_alerts_zone_id", table_name="alerts")
    op.drop_index("ix_alerts_location_created_at", table_name="alerts")