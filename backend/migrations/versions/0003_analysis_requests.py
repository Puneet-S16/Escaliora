"""Track each exact analysis request and its single-use consent."""

import sqlalchemy as sa
from alembic import op

revision = "0003_analysis_requests"
down_revision = "0002_cases_evidence"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "analysis_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "complaint_id", sa.Uuid(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("destination", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_analysis_requests_complaint_id", "analysis_requests", ["complaint_id"])

    op.create_table(
        "extracted_facts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "request_id", sa.Uuid(), sa.ForeignKey("analysis_requests.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("evidence_id", sa.Uuid(), sa.ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field_name", sa.String(40), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("proposed", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("confirmed", sa.Text()),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_extracted_facts_request_id", "extracted_facts", ["request_id"])
    op.create_index("ix_extracted_facts_evidence_id", "extracted_facts", ["evidence_id"])


def downgrade():
    op.drop_table("extracted_facts")
    op.drop_table("analysis_requests")
