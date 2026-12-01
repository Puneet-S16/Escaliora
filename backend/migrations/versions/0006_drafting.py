"""Versioned source corpora, private corpus approvals and draft snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "0006_drafting"
down_revision = "0005_deadline_reminders"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE source_corpora (
            digest text PRIMARY KEY, manifest jsonb NOT NULL, indexed_at timestamptz NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE source_chunks (
            corpus text REFERENCES source_corpora(digest) ON DELETE CASCADE,
            citation text NOT NULL, metadata jsonb NOT NULL, passage text NOT NULL,
            embedding vector(384) NOT NULL, PRIMARY KEY (corpus, citation)
        )
    """)
    op.execute("""
        CREATE TABLE source_approvals (
            user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            corpus text NOT NULL REFERENCES source_corpora(digest), approved_at timestamptz NOT NULL
        )
    """)
    op.create_table(
        "draft_versions",
        sa.Column(
            "complaint_id", sa.Uuid(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    for table in ["draft_versions", "source_approvals", "source_chunks", "source_corpora"]:
        op.drop_table(table)
