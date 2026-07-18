"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-07-03

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _timestamp_cols():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")

    disaster_type_enum = postgresql.ENUM(
        "flood", "cyclone", "drought", "heatwave", name="disaster_type_enum"
    )
    risk_level_enum = postgresql.ENUM("low", "moderate", "high", "severe", name="risk_level_enum")
    alert_status_enum = postgresql.ENUM("active", "resolved", "expired", name="alert_status_enum")
    simulation_status_enum = postgresql.ENUM(
        "queued", "running", "completed", "failed", name="simulation_status_enum"
    )
    report_type_enum = postgresql.ENUM(
        "district_summary", "disaster_risk", "climate_trend", "custom", name="report_type_enum"
    )
    report_status_enum = postgresql.ENUM(
        "pending", "generating", "ready", "failed", name="report_status_enum"
    )
    message_role_enum = postgresql.ENUM("user", "assistant", "system", name="message_role_enum")
    notification_type_enum = postgresql.ENUM(
        "alert", "simulation", "report", "system", name="notification_type_enum"
    )
    log_level_enum = postgresql.ENUM(
        "debug", "info", "warning", "error", "critical", name="log_level_enum"
    )

    bind = op.get_bind()
    for enum_type in (
        disaster_type_enum,
        risk_level_enum,
        alert_status_enum,
        simulation_status_enum,
        report_type_enum,
        report_status_enum,
        message_role_enum,
        notification_type_enum,
        log_level_enum,
    ):
        enum_type.create(bind, checkfirst=True)

    # ---- users (mirrors Supabase auth.users) ----
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("role", sa.String(50), nullable=False, server_default="authenticated"),
        *_timestamp_cols(),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # ---- districts ----
    op.create_table(
        "districts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("state", sa.String(150), nullable=False),
        sa.Column("code", sa.String(20), nullable=False, unique=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("population", sa.Integer(), nullable=True),
        sa.Column("area_sq_km", sa.Float(), nullable=True),
        sa.Column("geojson_url", sa.String(500), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_districts_name", "districts", ["name"])
    op.create_index("ix_districts_state", "districts", ["state"])
    op.create_index("ix_districts_code", "districts", ["code"])
    op.create_index("ix_districts_state_name", "districts", ["state", "name"])

    # ---- profiles ----
    op.create_table(
        "profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("organization", sa.String(255), nullable=True),
        sa.Column(
            "preferred_district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id"),
            nullable=True,
        ),
        sa.Column("notification_preferences", sa.String(1000), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_profiles_user_id", "profiles", ["user_id"])

    # ---- climate_data ----
    op.create_table(
        "climate_data",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("temperature_avg_c", sa.Float(), nullable=True),
        sa.Column("temperature_min_c", sa.Float(), nullable=True),
        sa.Column("temperature_max_c", sa.Float(), nullable=True),
        sa.Column("humidity_pct", sa.Float(), nullable=True),
        sa.Column("precipitation_mm", sa.Float(), nullable=True),
        sa.Column("wind_speed_ms", sa.Float(), nullable=True),
        sa.Column("solar_radiation_kwh_m2", sa.Float(), nullable=True),
        sa.Column("air_quality_index", sa.Float(), nullable=True),
        sa.Column("source", sa.String(50), nullable=False, server_default="NASA_POWER"),
        *_timestamp_cols(),
    )
    op.create_index("ix_climate_data_district_id", "climate_data", ["district_id"])
    op.create_index(
        "ix_climate_district_date", "climate_data", ["district_id", "record_date"], unique=True
    )

    # ---- satellite_data ----
    op.create_table(
        "satellite_data",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("capture_date", sa.Date(), nullable=False),
        sa.Column("layer_type", sa.String(100), nullable=False),
        sa.Column("image_url", sa.String(1000), nullable=False),
        sa.Column("thumbnail_url", sa.String(1000), nullable=True),
        sa.Column("bounding_box", sa.String(200), nullable=True),
        sa.Column("resolution_m", sa.Float(), nullable=True),
        sa.Column("provider", sa.String(50), nullable=False, server_default="NASA_GIBS"),
        sa.Column("cloud_cover_pct", sa.Float(), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_satellite_data_district_id", "satellite_data", ["district_id"])
    op.create_index("ix_satellite_data_capture_date", "satellite_data", ["capture_date"])
    op.create_index(
        "ix_satellite_district_date", "satellite_data", ["district_id", "capture_date"]
    )

    # ---- forecast_data ----
    op.create_table(
        "forecast_data",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("disaster_type", disaster_type_enum, nullable=False),
        sa.Column("forecast_date", sa.Date(), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("risk_level", risk_level_enum, nullable=False),
        sa.Column("probability_pct", sa.Float(), nullable=True),
        sa.Column("confidence_pct", sa.Float(), nullable=True),
        sa.Column("model_version", sa.String(50), nullable=False, server_default="v1.0"),
        sa.Column("contributing_factors", sa.String(1000), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_forecast_data_district_id", "forecast_data", ["district_id"])
    op.create_index("ix_forecast_data_disaster_type", "forecast_data", ["disaster_type"])
    op.create_index(
        "ix_forecast_district_type_date",
        "forecast_data",
        ["district_id", "disaster_type", "forecast_date"],
    )

    # ---- alerts ----
    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("disaster_type", disaster_type_enum, nullable=False),
        sa.Column("severity", risk_level_enum, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", alert_status_enum, nullable=False, server_default="active"),
        sa.Column("source", sa.String(50), nullable=False, server_default="system"),
        sa.Column("is_broadcast", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_timestamp_cols(),
    )
    op.create_index("ix_alerts_district_id", "alerts", ["district_id"])
    op.create_index("ix_alerts_status", "alerts", ["status"])
    op.create_index("ix_alerts_district_status", "alerts", ["district_id", "status"])

    # ---- simulations ----
    op.create_table(
        "simulations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("disaster_type", disaster_type_enum, nullable=False),
        sa.Column("parameters", sa.Text(), nullable=False),
        sa.Column("status", simulation_status_enum, nullable=False, server_default="queued"),
        sa.Column("progress_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("result", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_simulations_user_id", "simulations", ["user_id"])
    op.create_index("ix_simulations_district_id", "simulations", ["district_id"])
    op.create_index("ix_simulations_status", "simulations", ["status"])

    # ---- reports ----
    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("report_type", report_type_enum, nullable=False, server_default="custom"),
        sa.Column("status", report_status_enum, nullable=False, server_default="pending"),
        sa.Column("parameters", sa.Text(), nullable=True),
        sa.Column("file_url", sa.String(1000), nullable=True),
        sa.Column("file_format", sa.String(10), nullable=False, server_default="pdf"),
        sa.Column("error_message", sa.Text(), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_reports_user_id", "reports", ["user_id"])
    op.create_index("ix_reports_status", "reports", ["status"])

    # ---- chat_history ----
    op.create_table(
        "chat_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", message_role_enum, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "context_district_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("districts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        *_timestamp_cols(),
    )
    op.create_index("ix_chat_history_user_id", "chat_history", ["user_id"])
    op.create_index("ix_chat_history_session_id", "chat_history", ["session_id"])

    # ---- notifications ----
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("type", notification_type_enum, nullable=False, server_default="system"),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("related_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("related_entity_type", sa.String(50), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])

    # ---- system_logs ----
    op.create_table(
        "system_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("level", log_level_enum, nullable=False),
        sa.Column("source", sa.String(100), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        *_timestamp_cols(),
    )
    op.create_index("ix_system_logs_level", "system_logs", ["level"])
    op.create_index("ix_system_logs_source", "system_logs", ["source"])


def downgrade() -> None:
    op.drop_table("system_logs")
    op.drop_table("notifications")
    op.drop_table("chat_history")
    op.drop_table("reports")
    op.drop_table("simulations")
    op.drop_table("alerts")
    op.drop_table("forecast_data")
    op.drop_table("satellite_data")
    op.drop_table("climate_data")
    op.drop_table("profiles")
    op.drop_table("districts")
    op.drop_table("users")

    bind = op.get_bind()
    for enum_name in (
        "disaster_type_enum",
        "risk_level_enum",
        "alert_status_enum",
        "simulation_status_enum",
        "report_type_enum",
        "report_status_enum",
        "message_role_enum",
        "notification_type_enum",
        "log_level_enum",
    ):
        postgresql.ENUM(name=enum_name).drop(bind, checkfirst=True)
