"""Friendships and friend requests

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22 11:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "friendships",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_low", sa.Uuid(), nullable=False),
        sa.Column("account_high", sa.Uuid(), nullable=False),
        sa.Column("requester_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("account_low < account_high", name=op.f("ck_friendships_ordered_pair")),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted')", name=op.f("ck_friendships_status_valid")
        ),
        sa.CheckConstraint(
            "requester_id IN (account_low, account_high)",
            name=op.f("ck_friendships_requester_in_pair"),
        ),
        sa.ForeignKeyConstraint(
            ["account_high"],
            ["accounts.id"],
            name=op.f("fk_friendships_account_high_accounts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["account_low"],
            ["accounts.id"],
            name=op.f("fk_friendships_account_low_accounts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_friendships")),
        sa.UniqueConstraint(
            "account_low", "account_high", name=op.f("uq_friendships_account_low_account_high")
        ),
    )
    op.create_index(
        op.f("ix_friendships_account_high"), "friendships", ["account_high"], unique=False
    )
    op.create_index(
        op.f("ix_friendships_account_low"), "friendships", ["account_low"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_friendships_account_low"), table_name="friendships")
    op.drop_index(op.f("ix_friendships_account_high"), table_name="friendships")
    op.drop_table("friendships")
