"""Stage 3 reviews and email fields

Revision ID: 2a3b4c5d6e7f
Revises: 1f2b3c4d5e6f
Create Date: 2026-03-28 18:10:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = '2a3b4c5d6e7f'
down_revision = '1f2b3c4d5e6f'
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
        if not _has_column('user', 'email'):
            batch_op.add_column(sa.Column('email', sa.String(length=255), nullable=True))
            batch_op.create_unique_constraint('uq_user_email', ['email'])

    with op.batch_alter_table('order', schema=None) as batch_op:
        if not _has_column('order', 'email'):
            batch_op.add_column(sa.Column('email', sa.String(length=255), nullable=True))

    if not _has_table('product_review'):
        op.create_table(
            'product_review',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('product_id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('rating', sa.Integer(), nullable=False),
            sa.Column('title', sa.String(length=200), nullable=True),
            sa.Column('body', sa.Text(), nullable=True),
            sa.Column('is_approved', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['product_id'], ['product.id']),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('product_id', 'user_id', name='uq_product_review_product_user'),
        )
        op.create_index(op.f('ix_product_review_product_id'), 'product_review', ['product_id'], unique=False)
        op.create_index(op.f('ix_product_review_user_id'), 'product_review', ['user_id'], unique=False)


def downgrade():
    if _has_table('product_review'):
        op.drop_index(op.f('ix_product_review_user_id'), table_name='product_review')
        op.drop_index(op.f('ix_product_review_product_id'), table_name='product_review')
        op.drop_table('product_review')

    with op.batch_alter_table('order', schema=None) as batch_op:
        if _has_column('order', 'email'):
            batch_op.drop_column('email')

    with op.batch_alter_table('user', schema=None) as batch_op:
        if _has_column('user', 'email'):
            try:
                batch_op.drop_constraint('uq_user_email', type_='unique')
            except Exception:
                pass
            batch_op.drop_column('email')
