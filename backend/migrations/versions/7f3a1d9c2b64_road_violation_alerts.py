"""road violation alerts

Revision ID: 7f3a1d9c2b64
Revises: 95c537eb62bb
Create Date: 2026-12-08 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7f3a1d9c2b64'
down_revision = '95c537eb62bb'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'road_violation_alerts',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False),
        sa.Column('camera_id', sa.Integer(), nullable=True),
        sa.Column('event_time', sa.DateTime(), nullable=True),
        sa.Column('event_type', sa.String(length=64), nullable=True),
        sa.Column('violation_type', sa.String(length=120), nullable=True),
        sa.Column('plate', sa.String(length=64), nullable=True),
        sa.Column('raw_payload', sa.Text(), nullable=True),
        sa.Column('resolved', sa.Boolean(), nullable=False),
        sa.Column('resolved_by', sa.String(length=64), nullable=True),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.Column('received_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('road_violation_alerts', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_road_violation_alerts_camera_id'), ['camera_id'], unique=False
        )
        batch_op.create_index(
            batch_op.f('ix_road_violation_alerts_plate'), ['plate'], unique=False
        )
        batch_op.create_index(
            batch_op.f('ix_road_violation_alerts_resolved'), ['resolved'], unique=False
        )
        batch_op.create_index(
            'ix_road_violation_alerts_received_at', ['received_at'], unique=False
        )
        batch_op.create_index(
            'ix_road_violation_alerts_resolved_id', ['resolved', 'id'], unique=False
        )


def downgrade():
    with op.batch_alter_table('road_violation_alerts', schema=None) as batch_op:
        batch_op.drop_index('ix_road_violation_alerts_resolved_id')
        batch_op.drop_index('ix_road_violation_alerts_received_at')
        batch_op.drop_index(batch_op.f('ix_road_violation_alerts_resolved'))
        batch_op.drop_index(batch_op.f('ix_road_violation_alerts_plate'))
        batch_op.drop_index(batch_op.f('ix_road_violation_alerts_camera_id'))

    op.drop_table('road_violation_alerts')
