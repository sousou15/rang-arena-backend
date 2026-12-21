from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.auth.dependencies import CurrentAccount
from app.characters.service import owned_character
from app.core.security import require_server_key
from app.database.session import DB
from app.matches.schemas import MatchInput, MatchPage, MatchRead, MatchReceipt
from app.matches.service import list_matches, read_match, record_match

router = APIRouter(prefix="/matches", tags=["Matches"])
internal = APIRouter(
    prefix="/internal/matches", tags=["Game server"], dependencies=[Depends(require_server_key)]
)


@internal.post(
    "", response_model=MatchReceipt, status_code=201, responses={200: {"model": MatchReceipt}}
)
def record(data: MatchInput, db: DB, response: Response):
    created = record_match(db, data)
    if not created:
        response.status_code = 200
    return MatchReceipt(id=data.id, created=created)


@router.get("", response_model=MatchPage)
def history(
    db: DB,
    account: CurrentAccount,
    character_id: UUID | None = None,
    mode: Literal["private", "training"] | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    if character_id:
        owned_character(db, account.id, character_id, include_deleted=True)
    return list_matches(db, account.id, offset, limit, character_id, mode)


@router.get("/{match_id}", response_model=MatchRead)
def detail(match_id: UUID, db: DB, account: CurrentAccount):
    return read_match(db, account.id, match_id)
