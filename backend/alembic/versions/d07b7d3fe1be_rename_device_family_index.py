"""rename device family index

Revision ID: d07b7d3fe1be
Revises: 552aa9ec2998
Create Date: 2026-09-23 11:23:16.855322

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd07b7d3fe1be'
down_revision: Union[str, Sequence[str], None] = '552aa9ec2998'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 552aa9ec2998 created "ix_device_family"; an older version of it
    # created "ix_devices_device_family". Drop whichever exists so this
    # works on both existing and fresh databases.
    op.execute("DROP INDEX IF EXISTS ix_device_family")
    op.execute("DROP INDEX IF EXISTS ix_devices_device_family")

    op.create_index(
        "ix_devices_family",
        "devices",
        ["device_family"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_devices_family", table_name="devices")
    # Restore the name that 552aa9ec2998.downgrade() expects to drop
    op.create_index(
        "ix_device_family",
        "devices",
        ["device_family"],
        unique=False,
    )
