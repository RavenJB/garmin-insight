"""Create local preferences storage."""

import sqlalchemy as sa
from alembic import op

revision = "0001_local_preferences"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("setup_complete", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sports", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("unit_system", sa.String(length=8), nullable=False, server_default="metric"),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Europe/Paris"),
        sa.Column("weekly_goal_km", sa.Float(), nullable=False, server_default="25"),
        sa.Column("language", sa.String(length=8), nullable=False, server_default="fr"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("preferences")
