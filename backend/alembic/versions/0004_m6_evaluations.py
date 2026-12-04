"""Add evaluation_runs, evaluation_case_results, human_reviews, review_adjudications for M6

Revision ID: 0004_m6_evaluations
Revises: 0003_m5_investigations
Create Date: 2026-12-03 16:30:00
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0004_m6_evaluations"
down_revision: Union[str, Sequence[str], None] = "0003_m5_investigations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("llm_model", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("metric_version", sa.String(length=32), nullable=False),
        sa.Column("total_cases", sa.Integer(), nullable=False),
        sa.Column("auto_pass_count", sa.Integer(), nullable=False),
        sa.Column("blocking_failure_count", sa.Integer(), nullable=False),
        sa.Column("release_gate_status", sa.String(length=24), nullable=False),
        sa.Column("proves_summary", sa.Text(), nullable=False),
        sa.Column("does_not_prove_summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evaluation_runs_created_at", "evaluation_runs", ["created_at"], unique=False)

    op.create_table(
        "evaluation_case_results",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_run_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=16), nullable=False),
        sa.Column("investigation_run_id", sa.String(length=36), nullable=True),
        sa.Column("auto_numeric_match", sa.Boolean(), nullable=False),
        sa.Column("auto_evidence_valid", sa.Boolean(), nullable=False),
        sa.Column("auto_refusal_correct", sa.Boolean(), nullable=False),
        sa.Column("severity_flag", sa.String(length=24), nullable=False),
        sa.Column("error_category", sa.String(length=64), nullable=True),
        sa.Column("auto_notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_runs.id"]),
        sa.ForeignKeyConstraint(["investigation_run_id"], ["investigation_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_evaluation_case_results_evaluation_run_id",
        "evaluation_case_results",
        ["evaluation_run_id"],
        unique=False,
    )

    op.create_table(
        "human_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_case_result_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_role", sa.String(length=24), nullable=False),
        sa.Column("reviewer_name", sa.String(length=64), nullable=False),
        sa.Column("verdict", sa.String(length=24), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "reviewer_role IN ('domain_reviewer', 'product_reviewer')",
            name="ck_human_review_role",
        ),
        sa.ForeignKeyConstraint(["evaluation_case_result_id"], ["evaluation_case_results.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "evaluation_case_result_id",
            "reviewer_role",
            name="uq_human_review_case_role",
        ),
    )
    op.create_index(
        "ix_human_reviews_evaluation_case_result_id",
        "human_reviews",
        ["evaluation_case_result_id"],
        unique=False,
    )

    op.create_table(
        "review_adjudications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_case_result_id", sa.String(length=36), nullable=False),
        sa.Column("has_disagreement", sa.Boolean(), nullable=False),
        sa.Column("domain_verdict", sa.String(length=24), nullable=False),
        sa.Column("product_verdict", sa.String(length=24), nullable=False),
        sa.Column("final_verdict", sa.String(length=24), nullable=False),
        sa.Column("adjudicator", sa.String(length=64), nullable=False),
        sa.Column("adjudication_reason", sa.Text(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evaluation_case_result_id"], ["evaluation_case_results.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("evaluation_case_result_id"),
    )


def downgrade() -> None:
    op.drop_table("review_adjudications")
    op.drop_index("ix_human_reviews_evaluation_case_result_id", table_name="human_reviews")
    op.drop_table("human_reviews")
    op.drop_index("ix_evaluation_case_results_evaluation_run_id", table_name="evaluation_case_results")
    op.drop_table("evaluation_case_results")
    op.drop_index("ix_evaluation_runs_created_at", table_name="evaluation_runs")
    op.drop_table("evaluation_runs")
