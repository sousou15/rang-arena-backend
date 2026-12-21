import logging
from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.accounts.models import Account
from app.characters.models import Character
from app.core.config import get_settings
from app.core.security import digest, new_token
from app.core.time import utcnow
from app.game.models import GameTicket
from app.game.schemas import GameServer, TicketIdentity, TicketIssued

LOG = logging.getLogger(__name__)


def issue_ticket(db: Session, account: Account) -> TicketIssued:
    # The account row is locked by CurrentAccount: older unused tickets are voided
    # so only the latest request can open a game connection.
    now = utcnow()
    db.execute(
        update(GameTicket)
        .where(GameTicket.account_id == account.id, GameTicket.used_at.is_(None))
        .values(used_at=now)
    )
    config = get_settings()
    ticket = new_token()
    db.add(
        GameTicket(
            digest=digest(ticket),
            account_id=account.id,
            created_at=now,
            expires_at=now + timedelta(seconds=config.game_ticket_seconds),
        )
    )
    db.commit()
    return TicketIssued(
        ticket=ticket,
        expires_in=config.game_ticket_seconds,
        server=GameServer(host=config.game_server_host, port=config.game_server_port),
    )


def redeem_ticket(db: Session, ticket: str) -> TicketIdentity:
    now = utcnow()
    # A single UPDATE makes redemption atomic: a replayed ticket matches no row.
    account_id = db.scalar(
        update(GameTicket)
        .where(
            GameTicket.digest == digest(ticket),
            GameTicket.used_at.is_(None),
            GameTicket.expires_at > now,
        )
        .values(used_at=now)
        .returning(GameTicket.account_id)
    )
    account = db.get(Account, account_id) if account_id else None
    if account is None or account.verified_at is None:
        db.rollback()
        raise HTTPException(401, "Invalid or expired game ticket")
    db.commit()
    LOG.info("Game ticket redeemed for account %s", account.id)
    return TicketIdentity(
        account_id=account.id,
        username=account.username,
        display_name=f"{account.username}#{account.discriminator:04d}",
    )


def character_snapshot(db: Session, character_id: UUID, account_id: UUID) -> Character:
    character = db.scalar(
        select(Character).where(
            Character.id == character_id,
            Character.account_id == account_id,
            Character.deleted_at.is_(None),
        )
    )
    if character is None:
        raise HTTPException(404, "Character not found")
    return character
