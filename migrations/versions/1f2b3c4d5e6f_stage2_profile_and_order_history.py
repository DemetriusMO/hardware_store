"""Stage 2 profile and order history

Revision ID: 1f2b3c4d5e6f
Revises: d8356e10037b
Create Date: 2026-03-28 15:05:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = '1f2b3c4d5e6f'
down_revision = 'd8356e10037b'
branch_labels = None
depends_on = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    inspector = inspect(bind)
    return column_name in {column['name'] for column in inspector.get_columns(table_name)}


def _has_table(table_name: str) -> bool:
    bind = op.get_bind()
    inspector = inspect(bind)
    return table_name in inspector.get_table_names()


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        if not _has_column('user', 'full_name'):
            batch_op.add_column(sa.Column('full_name', sa.String(length=200), nullable=True))
        if not _has_column('user', 'phone'):
            batch_op.add_column(sa.Column('phone', sa.String(length=50), nullable=True))
        if not _has_column('user', 'default_address'):
            batch_op.add_column(sa.Column('default_address', sa.Text(), nullable=True))

    if not _has_table('order_status_history'):
        op.create_table(
            'order_status_history',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('order_id', sa.Integer(), nullable=False),
            sa.Column('old_status', sa.String(length=32), nullable=True),
            sa.Column('new_status', sa.String(length=32), nullable=False),
            sa.Column('comment', sa.Text(), nullable=True),
            sa.Column('changed_by_user_id', sa.Integer(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['changed_by_user_id'], ['user.id']),
            sa.ForeignKeyConstraint(['order_id'], ['order.id']),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_order_status_history_order_id'), 'order_status_history', ['order_id'], unique=False)


def downgrade():
    if _has_table('order_status_history'):
        op.drop_index(op.f('ix_order_status_history_order_id'), table_name='order_status_history')
        op.drop_table('order_status_history')

    with op.batch_alter_table('user', schema=None) as batch_op:
        if _has_column('user', 'default_address'):
            batch_op.drop_column('default_address')
        if _has_column('user', 'phone'):
            batch_op.drop_column('phone')
        if _has_column('user', 'full_name'):
            batch_op.drop_column('full_name')
