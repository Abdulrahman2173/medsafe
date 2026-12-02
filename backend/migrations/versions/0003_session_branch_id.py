"""communication_sessions.branch_id

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _has_col() -> bool:
    insp = sa.inspect(op.get_bind())
    return any(c["name"] == "branch_id" for c in insp.get_columns("communication_sessions"))


def upgrade() -> None:
    # Idempotent: the live demo DB already received this column by hand.
    if _has_col():
        return
    with op.batch_alter_table("communication_sessions") as b:
        b.add_column(sa.Column("branch_id", sa.Uuid(), nullable=True))
        b.create_foreign_key("fk_comm_sessions_branch", "pharmacy_branches", ["branch_id"], ["id"])
        b.create_index("ix_communication_sessions_branch_id", ["branch_id"])


def downgrade() -> None:
    with op.batch_alter_table("communication_sessions") as b:
        b.drop_index("ix_communication_sessions_branch_id")
        b.drop_constraint("fk_comm_sessions_branch", type_="foreignkey")
        b.drop_column("branch_id")
