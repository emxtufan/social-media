"""Preserve the draft destination before a social account is connected."""
from alembic import op
import sqlalchemy as sa

revision = "32c740ab5327"
down_revision = "a935850330a8"


def upgrade():
    op.add_column("social_accounts", sa.Column("instagram_subject", sa.String(64), nullable=True))
    for table in ("posts","automations"):
        op.add_column(table, sa.Column("platform", sa.String(20), nullable=False, server_default="linkedin"))


def downgrade():
    op.drop_column("social_accounts","instagram_subject")
    for table in ("automations","posts"):
        op.drop_column(table,"platform")
