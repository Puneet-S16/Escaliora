"""Store privately confirmed NCH options and manually entered docket."""

import sqlalchemy as sa
from alembic import op

revision = "0008_nch_kits"
down_revision = "0007_submissions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "nch_kits",
        sa.Column(
            "complaint_id", sa.Uuid(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("confirmed_version", sa.String(64), nullable=False),
        sa.Column("docket", sa.String(120)),
    )


def downgrade():
    op.drop_table("nch_kits")
