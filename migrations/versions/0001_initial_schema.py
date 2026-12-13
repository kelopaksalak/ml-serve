"""Initial ml_models schema, before framework tracking.

Idempotent: a database created by ``db.create_all()`` already has the table,
so the upgrade records the revision and leaves the schema alone.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())

    if "ml_models" in inspector.get_table_names():
        return

    op.create_table(
        "ml_models",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text()),
        sa.Column("model_type", sa.String(100)),
        sa.Column("features", sa.Text()),
        sa.Column("model_path", sa.String(255)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("ml_models")
