"""visit reminders

Revision ID: 5c1d7e20ab93
Revises: 29a09062f0d4
"""

import sqlalchemy as sa
from alembic import op

revision = "5c1d7e20ab93"
down_revision = "29a09062f0d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "visits",
        sa.Column(
            "reminders_checked_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.alter_column("visits", "reminders_checked_at", server_default=None)
    op.drop_column("visits", "reminded_at")


def downgrade() -> None:
    op.add_column("visits", sa.Column("reminded_at", sa.DateTime(timezone=True), nullable=True))
    op.drop_column("visits", "reminders_checked_at")
