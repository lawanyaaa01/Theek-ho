"""drug lists

Revision ID: 8b3f0c6a91d7
Revises: d4bb2185e26d
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "8b3f0c6a91d7"
down_revision = "d4bb2185e26d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "drug_names",
        sa.Column("name", sa.String(120), primary_key=True),
        sa.Column("ingredients", postgresql.ARRAY(sa.String(120)), nullable=False),
        sa.Column("has_clash_list", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "drug_pairs",
        sa.Column("first", sa.String(120), primary_key=True),
        sa.Column("second", sa.String(120), primary_key=True),
        sa.Column("severity", sa.String(20), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("drug_pairs")
    op.drop_table("drug_names")