"""Create alerts tables.

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alert_subscriptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bin", sa.String(length=10), nullable=False),
        sa.Column("channel", sa.String(length=10), nullable=False),
        sa.Column("contact", sa.String(length=255), nullable=False),
        sa.Column("lang", sa.String(length=2), nullable=False),
        sa.Column("unsubscribe_token", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("bin", "channel", "contact", name="uq_subscription"),
    )
    op.create_index("ix_alert_subscriptions_bin", "alert_subscriptions", ["bin"])

    op.create_table(
        "violation_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bin", sa.String(length=10), nullable=False),
        sa.Column("violation_id", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column(
            "captured_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_violation_snapshots_bin", "violation_snapshots", ["bin"])
    op.create_index("ix_violation_snapshots_violation_id", "violation_snapshots", ["violation_id"])

    op.create_table(
        "building_checks",
        sa.Column("bin", sa.String(length=10), primary_key=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("building_checks")
    op.drop_index("ix_violation_snapshots_violation_id", table_name="violation_snapshots")
    op.drop_index("ix_violation_snapshots_bin", table_name="violation_snapshots")
    op.drop_table("violation_snapshots")
    op.drop_index("ix_alert_subscriptions_bin", table_name="alert_subscriptions")
    op.drop_table("alert_subscriptions")
