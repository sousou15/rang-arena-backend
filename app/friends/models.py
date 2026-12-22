from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.database.base import Base


class Friendship(Base):
    """One row per pair of accounts: a pending request or an accepted friendship.

    The pair is stored ordered (account_low < account_high) so that A->B and B->A
    are the same row: there can never be two requests between the same players.
    A declined request or a removed friend deletes the row.
    """

    __tablename__ = "friendships"
    __table_args__ = (
        UniqueConstraint("account_low", "account_high"),
        CheckConstraint("account_low < account_high", name="ordered_pair"),
        CheckConstraint("status IN ('pending', 'accepted')", name="status_valid"),
        CheckConstraint("requester_id IN (account_low, account_high)", name="requester_in_pair"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    account_low: Mapped[UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    account_high: Mapped[UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    requester_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def other(self, account_id: UUID) -> UUID:
        return self.account_high if self.account_low == account_id else self.account_low
