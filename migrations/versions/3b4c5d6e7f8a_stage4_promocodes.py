"""Stage 4 promocodes

Revision ID: 3b4c5d6e7f8a
Revises: 2a3b4c5d6e7f
Create Date: 2026-06-14 10:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = '3b4c5d6e7f8a'
down_revision = '2a3b4c5d6e7f'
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
    if not _has_table('promo_code'):
        op.create_table(
            'promo_code',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('code', sa.String(length=64), nullable=False),
            sa.Column('description', sa.String(length=255), nullable=True),
            sa.Column('discount_type', sa.String(length=16), nullable=False, server_default='percent'),
            sa.Column('discount_value', sa.Numeric(10, 2), nullable=False, server_default='0'),
            sa.Column('min_order_amount', sa.Numeric(10, 2), nullable=False, server_default='0'),
            sa.Column('usage_limit', sa.Integer(), nullable=True),
            sa.Column('used_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('starts_at', sa.DateTime(), nullable=True),
            sa.Column('ends_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('code'),
        )
        op.create_index(op.f('ix_promo_code_code'), 'promo_code', ['code'], unique=True)

    with op.batch_alter_table('order', schema=None) as batch_op:
        if not _has_column('order', 'promo_code'):
            batch_op.add_column(sa.Column('promo_code', sa.String(length=64), nullable=True))
        if not _has_column('order', 'discount_amount'):
            batch_op.add_column(sa.Column('discount_amount', sa.Numeric(10, 2), nullable=False, server_default='0'))


def downgrade():
    with op.batch_alter_table('order', schema=None) as batch_op:
        if _has_column('order', 'discount_amount'):
            batch_op.drop_column('discount_amount')
        if _has_column('order', 'promo_code'):
            batch_op.drop_column('promo_code')

    if _has_table('promo_code'):
        op.drop_index(op.f('ix_promo_code_code'), table_name='promo_code')
        op.drop_table('promo_code')
