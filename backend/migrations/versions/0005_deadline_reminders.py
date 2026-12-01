"""Durable reminder approvals and notifications."""

import sqlalchemy as sa
from alembic import op

revision = "0005_deadline_reminders"
down_revision = "0004_analysis_ocr_pages"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "deadlines",
        sa.Column("reminder_key", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
    )
    op.add_column("deadlines", sa.Column("approved_digest", sa.String(64)))
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "complaint_id", sa.Uuid(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("mail_state", sa.String(24), nullable=False),
        sa.Column("read", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_notifications_complaint_id", "notifications", ["complaint_id"])


def downgrade():
    op.drop_table("notifications")
    op.drop_column("deadlines", "approved_digest")
    op.drop_column("deadlines", "reminder_key")
