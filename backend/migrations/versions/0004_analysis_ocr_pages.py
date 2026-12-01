"""Preserve both local OCR readings with the page and analysis that used them."""

import sqlalchemy as sa
from alembic import op

revision = "0004_analysis_ocr_pages"
down_revision = "0003_analysis_requests"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "analysis_ocr_pages",
        sa.Column(
            "request_id", sa.Uuid(), sa.ForeignKey("analysis_requests.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("evidence_id", sa.Uuid(), sa.ForeignKey("evidence.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("page", sa.Integer(), primary_key=True),
        sa.Column("raw_ocr", sa.Text(), nullable=False),
        sa.Column("processed_ocr", sa.Text(), nullable=False),
    )


def downgrade():
    op.drop_table("analysis_ocr_pages")
