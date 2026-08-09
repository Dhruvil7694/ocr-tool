"""add required field validator type

Revision ID: 20260809_0003
Revises: 20260807_0002
Create Date: 2026-08-09
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260809_0003"
down_revision: str | None = "20260807_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


VALIDATOR_TYPES_P03 = (
    "regex",
    "date",
    "subtotal",
    "layout",
    "reading_order",
    "currency",
    "consistency",
    "duplicate",
    "integrity",
    "custom",
)

VALIDATOR_TYPES_P08 = ("required_field", *VALIDATOR_TYPES_P03)


def upgrade() -> None:
    op.drop_constraint(op.f("ck_validators_type_valid"), "validators", type_="check")
    op.create_check_constraint(
        op.f("ck_validators_type_valid"),
        "validators",
        _type_check(VALIDATOR_TYPES_P08),
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_validators_type_valid"), "validators", type_="check")
    op.create_check_constraint(
        op.f("ck_validators_type_valid"),
        "validators",
        _type_check(VALIDATOR_TYPES_P03),
    )


def _type_check(values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"type in ({quoted})"
