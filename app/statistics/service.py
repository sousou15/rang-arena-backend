from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.matches.models import Match, MatchParticipant
from app.statistics.schemas import ClassStatistics, Statistics


def _counted(account_id: UUID) -> list:
    # Cancelled and training matches are retained in history but never counted.
    return [
        MatchParticipant.account_id == account_id,
        Match.mode == "private",
        Match.status == "completed",
    ]


def _totals() -> list:
    return [
        func.count().label("games"),
        func.count().filter(Match.winner_team == MatchParticipant.team).label("wins"),
        func.count().filter(Match.winner_team != MatchParticipant.team).label("losses"),
        func.count().filter(Match.winner_team.is_(None)).label("draws"),
        func.coalesce(func.sum(MatchParticipant.damage_dealt), 0).label("damage_dealt"),
        func.coalesce(func.sum(MatchParticipant.damage_taken), 0).label("damage_taken"),
        func.coalesce(func.sum(MatchParticipant.healing_done), 0).label("healing_done"),
        func.coalesce(func.sum(MatchParticipant.shields_given), 0).label("shields_given"),
    ]


def _win_rate(row) -> float:
    return round(100 * row["wins"] / row["games"], 2) if row["games"] else 0


def statistics(db: Session, account_id: UUID, character_id: UUID | None = None) -> Statistics:
    filters = _counted(account_id)
    if character_id:
        filters.append(MatchParticipant.character_id == character_id)
    row = (
        db.execute(select(*_totals()).select_from(MatchParticipant).join(Match).where(*filters))
        .mappings()
        .one()
    )
    return Statistics(**row, win_rate=_win_rate(row))


def class_statistics(db: Session, account_id: UUID) -> list[ClassStatistics]:
    # One row per class played, deleted characters included (the class is kept on the
    # participant row). Most played first, then by class id for a stable order.
    games = func.count()
    rows = (
        db.execute(
            select(MatchParticipant.class_id, *_totals())
            .select_from(MatchParticipant)
            .join(Match)
            .where(*_counted(account_id))
            .group_by(MatchParticipant.class_id)
            .order_by(games.desc(), MatchParticipant.class_id)
        )
        .mappings()
        .all()
    )
    return [ClassStatistics(**row, win_rate=_win_rate(row)) for row in rows]
