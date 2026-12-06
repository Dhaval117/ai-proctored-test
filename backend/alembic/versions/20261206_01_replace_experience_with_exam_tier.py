"""replace experience years with exam tier

Revision ID: 20261206_01
Revises: d502ea450bb8
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261206_01"
down_revision: Union[str, None] = "d502ea450bb8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("exam_sessions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "exam_tier",
                sa.String(length=20),
                nullable=False,
                server_default="INTERMEDIATE",
            )
        )
        batch_op.drop_column("experience_years")


def downgrade() -> None:
    with op.batch_alter_table("exam_sessions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "experience_years",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        batch_op.drop_column("exam_tier")
