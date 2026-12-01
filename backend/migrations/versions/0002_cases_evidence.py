"""Add owned complaints, deadlines, timeline, and evidence storage."""

import sqlalchemy as sa
from alembic import op

revision = "0002_cases_evidence"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def complaint_key(*, primary_key: bool = False):
    return sa.Column(
        "complaint_id",
        sa.Uuid(),
        sa.ForeignKey("complaints.id", ondelete="CASCADE"),
        primary_key=primary_key,
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "complaints",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("complaint_date", sa.Date()),
        sa.Column("company_reference", sa.String(120)),
        sa.Column("purchase_state", sa.String(120)),
        sa.Column("purchase_district", sa.String(120)),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_complaints_owner_id", "complaints", ["owner_id"])
    op.create_table(
        "providers", complaint_key(primary_key=True), sa.Column("name", sa.String(200), nullable=False)
    )
    op.create_table(
        "transactions",
        complaint_key(primary_key=True),
        sa.Column("product_name", sa.String(200)),
        sa.Column("purchase_date", sa.Date()),
        sa.Column("amount_paid", sa.Numeric(14, 2)),
        sa.Column("reference", sa.String(120)),
        sa.Column("seller_contact", sa.String(254)),
        sa.CheckConstraint("amount_paid >= 0", name="non_negative_paid_amount"),
    )
    op.create_table(
        "deadlines",
        complaint_key(primary_key=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
    )
    op.create_index("ix_deadlines_due_at", "deadlines", ["due_at"])
    op.create_table(
        "timeline_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        complaint_key(),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_timeline_events_complaint_id", "timeline_events", ["complaint_id"])
    op.create_table(
        "stored_files",
        sa.Column("key", sa.Uuid(), primary_key=True),
        sa.Column("state", sa.String(12), nullable=False),
        sa.Column("claim_until", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("state in ('reserved', 'live', 'discard')", name="valid_file_state"),
    )
    op.create_index("ix_stored_files_state", "stored_files", ["state"])
    op.create_table(
        "evidence",
        sa.Column("id", sa.Uuid(), primary_key=True),
        complaint_key(),
        sa.Column("storage_key", sa.Uuid(), sa.ForeignKey("stored_files.key"), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(90), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("preview_pages", sa.Integer(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("size_bytes > 0", name="positive_evidence_size"),
        sa.CheckConstraint("preview_pages > 0", name="positive_preview_pages"),
    )
    op.create_index("ix_evidence_complaint_id", "evidence", ["complaint_id"])


def downgrade() -> None:
    for table in (
        "evidence",
        "stored_files",
        "timeline_events",
        "deadlines",
        "transactions",
        "providers",
        "complaints",
    ):
        op.drop_table(table)
