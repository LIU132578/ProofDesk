"""Create M2 core domain tables and issue_evidences

Revision ID: 0001_m2_core_tables
Revises:
Create Date: 2026-12-03 14:00:00
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_m2_core_tables"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hardware_models",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("model_code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("protocol_stack", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_code"),
    )

    op.create_table(
        "customers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("customer_code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("tier", sa.String(length=24), nullable=False),
        sa.Column("region", sa.String(length=64), nullable=False),
        sa.Column("active_device_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("active_device_count >= 0", name="ck_customers_active_device_count_non_negative"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_code"),
    )

    op.create_table(
        "firmware_releases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("hardware_model_id", sa.String(length=36), nullable=False),
        sa.Column("release_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("changelog_summary", sa.Text(), nullable=False),
        sa.Column("deployed_device_count", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "deployed_device_count >= 0",
            name="ck_firmware_deployed_device_count_non_negative",
        ),
        sa.ForeignKeyConstraint(["hardware_model_id"], ["hardware_models.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version"),
    )

    op.create_table(
        "devices",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_sn", sa.String(length=64), nullable=False),
        sa.Column("customer_id", sa.String(length=36), nullable=False),
        sa.Column("hardware_model_id", sa.String(length=36), nullable=False),
        sa.Column("firmware_release_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("region", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["firmware_release_id"], ["firmware_releases.id"]),
        sa.ForeignKeyConstraint(["hardware_model_id"], ["hardware_models.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_sn"),
    )
    op.create_index("ix_devices_customer_id", "devices", ["customer_id"], unique=False)
    op.create_index("ix_devices_firmware_release_id", "devices", ["firmware_release_id"], unique=False)

    op.create_table(
        "issues",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("primary_symptom", sa.String(length=128), nullable=False),
        sa.Column("suspected_firmware_version", sa.String(length=32), nullable=True),
        sa.Column("hardware_model_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_status", sa.String(length=24), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hardware_model_id"], ["hardware_models.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "support_tickets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_no", sa.String(length=32), nullable=False),
        sa.Column("incident_key", sa.String(length=128), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("customer_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("issue_id", sa.String(length=32), nullable=False),
        sa.Column("firmware_release_id", sa.String(length=36), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("symptom_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["firmware_release_id"], ["firmware_releases.id"]),
        sa.ForeignKeyConstraint(["issue_id"], ["issues.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_no"),
    )
    op.create_index("ix_support_tickets_customer_id", "support_tickets", ["customer_id"], unique=False)
    op.create_index("ix_support_tickets_device_id", "support_tickets", ["device_id"], unique=False)
    op.create_index("ix_support_tickets_firmware_release_id", "support_tickets", ["firmware_release_id"], unique=False)
    op.create_index("ix_support_tickets_incident_key", "support_tickets", ["incident_key"], unique=False)
    op.create_index("ix_support_tickets_issue_id", "support_tickets", ["issue_id"], unique=False)
    op.create_index("ix_support_tickets_reported_at", "support_tickets", ["reported_at"], unique=False)

    op.create_table(
        "telemetry_aggregates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("customer_id", sa.String(length=36), nullable=False),
        sa.Column("firmware_release_id", sa.String(length=36), nullable=False),
        sa.Column("hardware_model_id", sa.String(length=36), nullable=False),
        sa.Column("disconnect_count", sa.Integer(), nullable=False),
        sa.Column("reconnect_attempts", sa.Integer(), nullable=False),
        sa.Column("reconnect_successes", sa.Integer(), nullable=False),
        sa.Column("uptime_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("avg_rssi_dbm", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.CheckConstraint("disconnect_count >= 0", name="ck_telemetry_disconnect_count_non_negative"),
        sa.CheckConstraint("reconnect_attempts >= 0", name="ck_telemetry_reconnect_attempts_non_negative"),
        sa.CheckConstraint("reconnect_successes >= 0", name="ck_telemetry_reconnect_successes_non_negative"),
        sa.CheckConstraint(
            "reconnect_successes <= reconnect_attempts",
            name="ck_telemetry_reconnect_successes_lte_attempts",
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["firmware_release_id"], ["firmware_releases.id"]),
        sa.ForeignKeyConstraint(["hardware_model_id"], ["hardware_models.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_telemetry_aggregates_customer_id", "telemetry_aggregates", ["customer_id"], unique=False)
    op.create_index("ix_telemetry_aggregates_device_id", "telemetry_aggregates", ["device_id"], unique=False)
    op.create_index(
        "ix_telemetry_aggregates_firmware_release_id",
        "telemetry_aggregates",
        ["firmware_release_id"],
        unique=False,
    )
    op.create_index("ix_telemetry_aggregates_week_start", "telemetry_aggregates", ["week_start"], unique=False)

    op.create_table(
        "issue_evidences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("issue_id", sa.String(length=32), nullable=False),
        sa.Column("evidence_type", sa.String(length=32), nullable=False),
        sa.Column("source_ref", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("strength", sa.String(length=16), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "metadata_json",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["issue_id"], ["issues.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_ref"),
    )
    op.create_index("ix_issue_evidences_issue_id", "issue_evidences", ["issue_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_issue_evidences_issue_id", table_name="issue_evidences")
    op.drop_table("issue_evidences")

    op.drop_index("ix_telemetry_aggregates_week_start", table_name="telemetry_aggregates")
    op.drop_index("ix_telemetry_aggregates_firmware_release_id", table_name="telemetry_aggregates")
    op.drop_index("ix_telemetry_aggregates_device_id", table_name="telemetry_aggregates")
    op.drop_index("ix_telemetry_aggregates_customer_id", table_name="telemetry_aggregates")
    op.drop_table("telemetry_aggregates")

    op.drop_index("ix_support_tickets_reported_at", table_name="support_tickets")
    op.drop_index("ix_support_tickets_issue_id", table_name="support_tickets")
    op.drop_index("ix_support_tickets_incident_key", table_name="support_tickets")
    op.drop_index("ix_support_tickets_firmware_release_id", table_name="support_tickets")
    op.drop_index("ix_support_tickets_device_id", table_name="support_tickets")
    op.drop_index("ix_support_tickets_customer_id", table_name="support_tickets")
    op.drop_table("support_tickets")

    op.drop_table("issues")

    op.drop_index("ix_devices_firmware_release_id", table_name="devices")
    op.drop_index("ix_devices_customer_id", table_name="devices")
    op.drop_table("devices")

    op.drop_table("firmware_releases")
    op.drop_table("customers")
    op.drop_table("hardware_models")
