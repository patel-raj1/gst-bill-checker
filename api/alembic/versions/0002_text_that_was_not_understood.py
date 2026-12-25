"""text that was not understood"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('bill', sa.Column('unread', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False))
    op.add_column('bill_line', sa.Column('unread', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False))


def downgrade() -> None:
    op.drop_column('bill_line', 'unread')
    op.drop_column('bill', 'unread')
