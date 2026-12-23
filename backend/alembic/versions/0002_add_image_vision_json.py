"""Add vision_json column to uploaded_images.

Revision ID: 0002_add_image_vision_json
Revises: 0001_initial_schema
Create Date: 2026-12-22 00:10:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_image_vision_json"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("uploaded_images") as batch_op:
        batch_op.add_column(
            sa.Column("vision_json", sa.JSON(), nullable=False, server_default="{}")
        )


def downgrade() -> None:
    with op.batch_alter_table("uploaded_images") as batch_op:
        batch_op.drop_column("vision_json")
