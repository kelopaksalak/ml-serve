"""Add the framework column used for per-framework inference.

Idempotent: databases that already gained the column (from the old startup
patch or from ``db.create_all()``) are left untouched.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("ml_models")}

    if "framework" in columns:
        return

    op.add_column(
        "ml_models",
        sa.Column(
            "framework",
            sa.String(50),
            nullable=False,
            server_default="scikit-learn",
        ),
    )


def downgrade():
    op.drop_column("ml_models", "framework")
