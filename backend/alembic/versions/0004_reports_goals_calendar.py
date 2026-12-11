"""Persist weekly reports, goals and planned sessions."""

import sqlalchemy as sa
from alembic import op

revision = "0004_reports_goals_calendar"
down_revision = "0003_ai_configuration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("target_value", sa.Float(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.String(length=40), nullable=False),
    )
    op.create_table(
        "planned_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("planned_date", sa.Date(), nullable=False),
        sa.Column("sport", sa.String(length=16), nullable=False),
        sa.Column("session_type", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("notes", sa.String(length=1000)),
        sa.Column("created_at", sa.String(length=40), nullable=False),
    )
    op.create_index("ix_planned_sessions_planned_date", "planned_sessions", ["planned_date"])
    op.create_table(
        "weekly_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("week_start", sa.Date(), nullable=False, unique=True),
        sa.Column("report_data", sa.JSON(), nullable=False),
        sa.Column("generated_at", sa.String(length=40), nullable=False),
    )
    op.create_index("ix_weekly_reports_week_start", "weekly_reports", ["week_start"])


def downgrade() -> None:
    op.drop_index("ix_weekly_reports_week_start", table_name="weekly_reports")
    op.drop_table("weekly_reports")
    op.drop_index("ix_planned_sessions_planned_date", table_name="planned_sessions")
    op.drop_table("planned_sessions")
    op.drop_table("goals")
