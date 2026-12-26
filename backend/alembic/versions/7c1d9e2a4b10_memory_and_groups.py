"""memory and group orders

Revision ID: 7c1d9e2a4b10
Revises: 98438e0dc451
Create Date: 2026-12-26 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7c1d9e2a4b10'
down_revision: Union[str, Sequence[str], None] = '98438e0dc451'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('user_memories',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('text', sa.String(length=160), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'text', name='uq_user_memories_user_text')
    )
    op.create_index(op.f('ix_user_memories_user_id'), 'user_memories', ['user_id'], unique=False)
    op.create_table('group_orders',
    sa.Column('code', sa.String(length=12), nullable=False),
    sa.Column('host_user_id', sa.Uuid(), nullable=False),
    sa.Column('restaurant_id', sa.String(length=8), nullable=True),
    sa.Column('closed', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['host_user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['restaurant_id'], ['restaurants.id'], ),
    sa.PrimaryKeyConstraint('code')
    )
    op.create_index(op.f('ix_group_orders_host_user_id'), 'group_orders', ['host_user_id'], unique=False)
    op.create_table('group_items',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('group_code', sa.String(length=12), nullable=False),
    sa.Column('guest_name', sa.String(length=30), nullable=False),
    sa.Column('dish_id', sa.String(length=8), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('quantity between 1 and 10', name='ck_group_items_qty'),
    sa.ForeignKeyConstraint(['dish_id'], ['dishes.id'], ),
    sa.ForeignKeyConstraint(['group_code'], ['group_orders.code'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_group_items_group_code'), 'group_items', ['group_code'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_group_items_group_code'), table_name='group_items')
    op.drop_table('group_items')
    op.drop_index(op.f('ix_group_orders_host_user_id'), table_name='group_orders')
    op.drop_table('group_orders')
    op.drop_index(op.f('ix_user_memories_user_id'), table_name='user_memories')
    op.drop_table('user_memories')
