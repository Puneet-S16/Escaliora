"""Make official sources reviewable on first startup without an embedding download."""

from alembic import op
from sqlalchemy import text

from app.manual_sources import CATALOG_ID, install_catalog

revision = "0010_manual_catalog"
down_revision = "0009_packages"
branch_labels = None
depends_on = None


def upgrade():
    install_catalog(op.get_bind())


def downgrade():
    op.get_bind().execute(text("DELETE FROM source_corpora WHERE digest=:id"), {"id": CATALOG_ID})
