"""condition ingredient rules

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa
import app.models.base

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('condition_ingredient_rules',
        sa.Column('condition_key', sa.String(length=40), nullable=False),
        sa.Column('condition_en', sa.String(length=120), nullable=False),
        sa.Column('condition_ar', sa.String(length=120), nullable=False),
        sa.Column('ingredient', sa.String(length=200), nullable=False),
        sa.Column('statement_en', sa.Text(), nullable=False),
        sa.Column('source_name', sa.String(length=200), nullable=False),
        sa.Column('source_url', sa.String(length=500), nullable=False),
        sa.Column('retrieved_on', sa.Date(), nullable=False),
        sa.Column('verification_status', sa.String(length=40), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', app.models.base.UTCDateTime(timezone=True), nullable=False),
        sa.Column('updated_at', app.models.base.UTCDateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('condition_key', 'ingredient', 'source_url', name='uq_cond_ing_src'))
    op.create_index('ix_condition_ingredient_rules_condition_key', 'condition_ingredient_rules', ['condition_key'])
    op.create_index('ix_condition_ingredient_rules_ingredient', 'condition_ingredient_rules', ['ingredient'])


def downgrade() -> None:
    op.drop_table('condition_ingredient_rules')
