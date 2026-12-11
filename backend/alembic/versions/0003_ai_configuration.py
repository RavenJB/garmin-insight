"""Add local AI provider configuration."""

import sqlalchemy as sa
from alembic import op

revision = "0003_ai_configuration"
down_revision = "0002_garmin_sync"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_configuration",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider", sa.String(length=16), nullable=False, server_default="none"),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column(
            "ollama_url",
            sa.String(length=256),
            nullable=False,
            server_default="http://127.0.0.1:11434",
        ),
    )


def downgrade() -> None:
    op.drop_table("ai_configuration")
