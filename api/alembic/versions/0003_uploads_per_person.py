"""uploads per person and day"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'person_usage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('person', sa.String(), nullable=False),
        sa.Column('uploads', sa.Integer(), server_default='0', nullable=False),
        sa.Column('retries', sa.Integer(), server_default='0', nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('day', 'person'),
    )
    op.drop_column('workspace', 'uploads')


def downgrade() -> None:
    op.add_column('workspace', sa.Column('uploads', sa.Integer(), server_default='0', nullable=False))
    op.drop_table('person_usage')
