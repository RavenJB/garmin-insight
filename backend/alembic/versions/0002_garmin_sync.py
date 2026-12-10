"""Persist Garmin activities, daily metrics and synchronization history."""

import sqlalchemy as sa
from alembic import op

revision = "0002_garmin_sync"
down_revision = "0001_local_preferences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("garmin_activity_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=256)),
        sa.Column("sport_type", sa.String(length=64)),
        sa.Column("sport_sub_type", sa.String(length=64)),
        sa.Column("started_at_utc", sa.String(length=40)),
        sa.Column("started_at_local", sa.String(length=40)),
        sa.Column("distance_m", sa.Float()),
        sa.Column("duration_s", sa.Float()),
        sa.Column("elapsed_duration_s", sa.Float()),
        sa.Column("elevation_gain_m", sa.Float()),
        sa.Column("average_speed_mps", sa.Float()),
        sa.Column("calories_kcal", sa.Float()),
        sa.Column("average_hr_bpm", sa.Float()),
        sa.Column("max_hr_bpm", sa.Float()),
        sa.Column("average_cadence", sa.Float()),
        sa.Column("average_power_w", sa.Float()),
        sa.Column("vo2_max", sa.Float()),
        sa.Column("aerobic_training_effect", sa.Float()),
        sa.Column("anaerobic_training_effect", sa.Float()),
        sa.Column("updated_at", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("garmin_activity_id"),
    )
    op.create_index("ix_activities_garmin_activity_id", "activities", ["garmin_activity_id"])

    op.create_table(
        "daily_metrics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("calendar_date", sa.Date(), nullable=False),
        sa.Column("steps", sa.Integer()),
        sa.Column("distance_m", sa.Float()),
        sa.Column("calories_total_kcal", sa.Float()),
        sa.Column("calories_active_kcal", sa.Float()),
        sa.Column("resting_hr_bpm", sa.Float()),
        sa.Column("stress_average", sa.Float()),
        sa.Column("body_battery_latest", sa.Float()),
        sa.Column("body_battery_charged", sa.Float()),
        sa.Column("body_battery_drained", sa.Float()),
        sa.Column("intensity_moderate_minutes", sa.Float()),
        sa.Column("intensity_vigorous_minutes", sa.Float()),
        sa.Column("sleep_duration_s", sa.Float()),
        sa.Column("sleep_deep_s", sa.Float()),
        sa.Column("sleep_light_s", sa.Float()),
        sa.Column("sleep_rem_s", sa.Float()),
        sa.Column("sleep_awake_s", sa.Float()),
        sa.Column("sleep_score", sa.Float()),
        sa.Column("sleep_avg_hr_bpm", sa.Float()),
        sa.Column("hrv_weekly_avg_ms", sa.Float()),
        sa.Column("hrv_last_night_avg_ms", sa.Float()),
        sa.Column("hrv_baseline_low_ms", sa.Float()),
        sa.Column("hrv_baseline_high_ms", sa.Float()),
        sa.Column("hrv_status", sa.String(length=40)),
        sa.Column("updated_at", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("calendar_date"),
    )
    op.create_index("ix_daily_metrics_calendar_date", "daily_metrics", ["calendar_date"])

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.String(length=40), nullable=False),
        sa.Column("finished_at", sa.String(length=40)),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("from_date", sa.Date(), nullable=False),
        sa.Column("to_date", sa.Date(), nullable=False),
        sa.Column("activities_synced", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metric_days_synced", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.String(length=240)),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sync_runs_started_at", "sync_runs", ["started_at"])
    op.create_index("ix_sync_runs_status", "sync_runs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_sync_runs_status", table_name="sync_runs")
    op.drop_index("ix_sync_runs_started_at", table_name="sync_runs")
    op.drop_table("sync_runs")
    op.drop_index("ix_daily_metrics_calendar_date", table_name="daily_metrics")
    op.drop_table("daily_metrics")
    op.drop_index("ix_activities_garmin_activity_id", table_name="activities")
    op.drop_table("activities")
