"""Add nullable image_bytes column for stateless/serverless persistence."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_add_image_bytes"
down_revision: str | None = "0002_add_image_vision_json"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "uploaded_images",
        sa.Column("image_bytes", sa.LargeBinary(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("uploaded_images", "image_bytes")
