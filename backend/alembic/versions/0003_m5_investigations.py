"""Add investigation_runs and investigation_steps tables for M5

Revision ID: 0003_m5_investigations
Revises: 0002_m4_actions_and_audit
Create Date: 2026-12-03 16:02:00
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_m5_investigations"
down_revision: Union[str, Sequence[str], None] = "0002_m4_actions_and_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type():
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "investigation_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("issue_id", sa.String(length=32), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("stop_reason", sa.String(length=128), nullable=False),
        sa.Column("step_count", sa.Integer(), nullable=False),
        sa.Column("facts_json", _json_type(), nullable=False),
        sa.Column("inference_json", _json_type(), nullable=False),
        sa.Column("recommendation_json", _json_type(), nullable=False),
        sa.Column("cited_evidence_ids", _json_type(), nullable=False),
        sa.Column("llm_provider", sa.String(length=32), nullable=False),
        sa.Column("llm_model", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("metric_version", sa.String(length=32), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("step_count >= 0 AND step_count <= 5", name="ck_investigation_step_count_0_5"),
        sa.ForeignKeyConstraint(["issue_id"], ["issues.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigation_runs_created_at", "investigation_runs", ["created_at"], unique=False)
    op.create_index("ix_investigation_runs_issue_id", "investigation_runs", ["issue_id"], unique=False)

    op.create_table(
        "investigation_steps",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("step_no", sa.Integer(), nullable=False),
        sa.Column("tool_name", sa.String(length=64), nullable=False),
        sa.Column("tool_input_json", _json_type(), nullable=False),
        sa.Column("tool_output_json", _json_type(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("step_no >= 1 AND step_no <= 5", name="ck_investigation_step_no_1_5"),
        sa.ForeignKeyConstraint(["run_id"], ["investigation_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigation_steps_run_id", "investigation_steps", ["run_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_investigation_steps_run_id", table_name="investigation_steps")
    op.drop_table("investigation_steps")

    op.drop_index("ix_investigation_runs_issue_id", table_name="investigation_runs")
    op.drop_index("ix_investigation_runs_created_at", table_name="investigation_runs")
    op.drop_table("investigation_runs")
