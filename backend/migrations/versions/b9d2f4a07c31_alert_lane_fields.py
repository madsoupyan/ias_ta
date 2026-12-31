"""alert lane fields

Revision ID: b9d2f4a07c31
Revises: 7f3a1d9c2b64
Create Date: 2026-12-08 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b9d2f4a07c31'
down_revision = '7f3a1d9c2b64'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('road_violation_alerts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('lane_index', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('lane_name', sa.String(length=120), nullable=True))


def downgrade():
    with op.batch_alter_table('road_violation_alerts', schema=None) as batch_op:
        batch_op.drop_column('lane_name')
        batch_op.drop_column('lane_index')
