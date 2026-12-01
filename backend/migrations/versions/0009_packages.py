"""Keep one private reviewable archive per complaint and venue."""

import sqlalchemy as sa
from alembic import op

revision = "0009_packages"
down_revision = "0008_nch_kits"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "packages",
        sa.Column(
            "complaint_id", sa.Uuid(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("target", sa.String(16), primary_key=True),
        sa.Column("selection", sa.JSON(), nullable=False),
        sa.Column("basis", sa.String(64), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("archive", sa.LargeBinary(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("packages")
