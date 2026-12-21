from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint("mode IN ('private', 'training')", name="mode_valid"),
        CheckConstraint("status IN ('completed', 'cancelled')", name="status_valid"),
        CheckConstraint(
            "(status = 'cancelled' AND winner_team IS NULL) OR "
            "(status = 'completed' AND (winner_team IS NULL OR winner_team IN (0, 1)))",
            name="winner_valid",
        ),
        CheckConstraint("ended_at >= started_at", name="chronology"),
        CheckConstraint("team_size BETWEEN 1 AND 5", name="team_size_valid"),
        CheckConstraint("turns >= 0", name="turns_nonnegative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    mode: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    map_id: Mapped[str] = mapped_column(String(80))
    team_size: Mapped[int]
    winner_team: Mapped[int | None]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    turns: Mapped[int]
    payload_digest: Mapped[str] = mapped_column(String(64))
    participants: Mapped[list["MatchParticipant"]] = relationship(
        back_populates="match", order_by="MatchParticipant.seat"
    )

    @property
    def duration_seconds(self) -> int:
        return int((self.ended_at - self.started_at).total_seconds())


class MatchParticipant(Base):
    __tablename__ = "match_participants"
    __table_args__ = (
        UniqueConstraint("match_id", "seat"),
        UniqueConstraint("match_id", "character_id"),
        UniqueConstraint("match_id", "account_id"),
        CheckConstraint("team IN (0, 1)", name="team_valid"),
        CheckConstraint(
            "(character_id IS NULL AND account_id IS NULL) OR "
            "(character_id IS NOT NULL AND account_id IS NOT NULL)",
            name="identity_valid",
        ),
        CheckConstraint(
            "damage_dealt >= 0 AND damage_taken >= 0 AND healing_done >= 0 AND shields_given >= 0",
            name="stats_nonnegative",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    match_id: Mapped[UUID] = mapped_column(ForeignKey("matches.id"), index=True)
    character_id: Mapped[UUID | None] = mapped_column(ForeignKey("characters.id"), index=True)
    account_id: Mapped[UUID | None] = mapped_column(ForeignKey("accounts.id"), index=True)
    seat: Mapped[int]
    name: Mapped[str] = mapped_column(String(24))
    class_id: Mapped[str] = mapped_column(String(40))
    team: Mapped[int]
    damage_dealt: Mapped[int]
    damage_taken: Mapped[int]
    healing_done: Mapped[int]
    shields_given: Mapped[int]
    match: Mapped[Match] = relationship(back_populates="participants")
