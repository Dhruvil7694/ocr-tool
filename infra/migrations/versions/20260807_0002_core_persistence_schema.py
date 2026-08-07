"""core persistence schema

Revision ID: 20260807_0002
Revises: 20260806_0001
Create Date: 2026-08-07
"""

from collections.abc import Sequence

from alembic import op

from docscope_api.infrastructure.database.schema_snapshots.p03_core import metadata

revision: str = "20260807_0002"
down_revision: str | None = "20260806_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    metadata.create_all(bind=op.get_bind(), checkfirst=False)


def downgrade() -> None:
    metadata.drop_all(bind=op.get_bind(), checkfirst=False)
