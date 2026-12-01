"""Record approved handoff attempts before contacting the mail transport."""

import sqlalchemy as sa
from alembic import op

revision = "0007_submissions"
down_revision = "0006_drafting"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "submissions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "complaint_id", sa.Uuid(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("approval", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_submissions_complaint_id", "submissions", ["complaint_id"])


def downgrade():
    op.drop_table("submissions")
