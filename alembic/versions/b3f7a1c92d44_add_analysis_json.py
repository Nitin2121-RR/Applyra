"""Add analysis_json to applications

Revision ID: b3f7a1c92d44
Revises: aa22adee2989
Create Date: 2026-11-30 10:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b3f7a1c92d44'
down_revision: Union[str, Sequence[str], None] = '64b1e1ed85bd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'applications',
        sa.Column('analysis_json', sa.JSON(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column('applications', 'analysis_json')
