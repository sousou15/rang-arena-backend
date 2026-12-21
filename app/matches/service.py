import hashlib
import json
import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.characters.models import Character
from app.matches.models import Match, MatchParticipant
from app.matches.schemas import MatchInput

LOG = logging.getLogger(__name__)


def fingerprint(data: MatchInput) -> str:
    payload = data.model_dump(mode="json")
    # Normalize timezone representations of equal instants.
    payload["started_at"] = data.started_at.timestamp()
    payload["ended_at"] = data.ended_at.timestamp()
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def record_match(db: Session, data: MatchInput) -> bool:
    signature = fingerprint(data)
    # INSERT ON CONFLICT waits for a concurrent writer of this UUID.
    # No result is committed until all participants have been validated.
    created = db.scalar(
        insert(Match)
        .values(
            id=data.id,
            mode=data.mode,
            status=data.status,
            map_id=data.map_id,
            team_size=len(data.participants) // 2,
            winner_team=data.winner_team,
            started_at=data.started_at,
            ended_at=data.ended_at,
            turns=data.turns,
            payload_digest=signature,
        )
        .on_conflict_do_nothing(index_elements=[Match.id])
        .returning(Match.id)
    )
    if created is None:
        existing = db.get(Match, data.id)
        if existing.payload_digest != signature:
            raise HTTPException(409, "A different result already exists for this match ID")
        return False

    accounts = set()
    for seat, p in enumerate(data.participants):
        if p.character_id:
            character = db.get(Character, p.character_id)
            if character is None:
                raise HTTPException(422, "Unknown character in result")
            if character.account_id in accounts:
                raise HTTPException(422, "Only one character per account is allowed")
            accounts.add(character.account_id)
            name, class_id, account_id = character.name, character.class_id, character.account_id
        else:
            name, class_id, account_id = "Entraînement", p.bot_class, None
        db.add(
            MatchParticipant(
                match_id=data.id,
                character_id=p.character_id,
                account_id=account_id,
                seat=seat,
                name=name,
                class_id=class_id,
                team=p.team,
                damage_dealt=p.damage_dealt,
                damage_taken=p.damage_taken,
                healing_done=p.healing_done,
                shields_given=p.shields_given,
            )
        )
    db.commit()
    LOG.info("Recorded authoritative match %s (%s)", data.id, data.status)
    return True


def match_access(account_id: UUID, character_id: UUID | None = None):
    stmt = select(MatchParticipant.id).where(
        MatchParticipant.match_id == Match.id, MatchParticipant.account_id == account_id
    )
    if character_id:
        stmt = stmt.where(MatchParticipant.character_id == character_id)
    return exists(stmt)


def list_matches(
    db: Session,
    account_id: UUID,
    offset: int,
    limit: int,
    character_id: UUID | None = None,
    mode: str | None = None,
):
    conditions = [match_access(account_id, character_id)]
    if mode:
        conditions.append(Match.mode == mode)
    count = db.scalar(select(func.count()).select_from(Match).where(*conditions))
    matches = list(
        db.scalars(
            select(Match)
            .where(*conditions)
            .options(selectinload(Match.participants))
            .order_by(Match.ended_at.desc(), Match.id.desc())
            .offset(offset)
            .limit(limit)
        )
    )
    for match in matches:
        mark_own(match, account_id)
    return {"total": count, "offset": offset, "limit": limit, "matches": matches}


def mark_own(match: Match, account_id: UUID) -> Match:
    # Plain attribute read by MatchRead; never persisted.
    match.own_character_id = next(
        (p.character_id for p in match.participants if p.account_id == account_id), None
    )
    return match


def read_match(db: Session, account_id: UUID, match_id: UUID) -> Match:
    match = db.scalar(
        select(Match)
        .where(Match.id == match_id, match_access(account_id))
        .options(selectinload(Match.participants))
    )
    if match is None:
        raise HTTPException(404, "Match not found")
    return mark_own(match, account_id)
