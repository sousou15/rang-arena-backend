from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.matches.models import Match, MatchParticipant
from app.statistics.schemas import Statistics


def statistics(db: Session, account_id: UUID, character_id: UUID | None = None) -> Statistics:
    # Cancelled and training matches are retained in history but never counted.
    filters = [
        MatchParticipant.account_id == account_id,
        Match.mode == "private",
        Match.status == "completed",
    ]
    if character_id:
        filters.append(MatchParticipant.character_id == character_id)
    row = (
        db.execute(
            select(
                func.count().label("games"),
                func.count().filter(Match.winner_team == MatchParticipant.team).label("wins"),
                func.count().filter(Match.winner_team != MatchParticipant.team).label("losses"),
                func.count().filter(Match.winner_team.is_(None)).label("draws"),
                func.coalesce(func.sum(MatchParticipant.damage_dealt), 0).label("damage_dealt"),
                func.coalesce(func.sum(MatchParticipant.damage_taken), 0).label("damage_taken"),
                func.coalesce(func.sum(MatchParticipant.healing_done), 0).label("healing_done"),
                func.coalesce(func.sum(MatchParticipant.shields_given), 0).label("shields_given"),
            )
            .select_from(MatchParticipant)
            .join(Match)
            .where(*filters)
        )
        .mappings()
        .one()
    )
    return Statistics(
        **row, win_rate=round(100 * row["wins"] / row["games"], 2) if row["games"] else 0
    )
