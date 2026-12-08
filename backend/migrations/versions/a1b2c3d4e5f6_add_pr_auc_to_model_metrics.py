"""add pr_auc to model_metrics

Revision ID: a1b2c3d4e5f6
Revises: 6e8f50e22059
Create Date: 2026-12-08 21:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "6e8f50e22059"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("model_metrics", sa.Column("pr_auc", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("model_metrics", "pr_auc")
