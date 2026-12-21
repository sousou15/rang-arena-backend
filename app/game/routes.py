from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.auth.dependencies import CurrentAccount
from app.auth.rate_limit import limit
from app.core.security import require_server_key
from app.database.session import DB
from app.game.schemas import CharacterSnapshot, TicketIdentity, TicketIssued, TicketRedeem
from app.game.service import character_snapshot, issue_ticket, redeem_ticket

router = APIRouter(prefix="/game", tags=["Game"])
internal = APIRouter(
    prefix="/internal", tags=["Game server"], dependencies=[Depends(require_server_key)]
)


@router.post("/tickets", response_model=TicketIssued, status_code=201)
def ticket(request: Request, db: DB, account: CurrentAccount):
    limit(request, "game-ticket", str(account.id), quota=120)
    return issue_ticket(db, account)


@internal.post("/game/tickets/redeem", response_model=TicketIdentity)
def redeem(data: TicketRedeem, db: DB):
    return redeem_ticket(db, data.ticket)


@internal.get("/characters/{character_id}", response_model=CharacterSnapshot)
def snapshot(character_id: UUID, account_id: UUID, db: DB):
    return character_snapshot(db, character_id, account_id)
