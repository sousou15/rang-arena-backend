from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.auth.dependencies import CurrentAccount
from app.auth.rate_limit import limit
from app.core.security import require_server_key
from app.database.session import DB
from app.friends import service
from app.friends.schemas import (
    FriendIds,
    FriendRequestInput,
    FriendRequestResult,
    FriendsOverview,
)

router = APIRouter(prefix="/friends", tags=["Friends"])
internal = APIRouter(
    prefix="/internal/accounts", tags=["Game server"], dependencies=[Depends(require_server_key)]
)


@router.get("", response_model=FriendsOverview)
def list_friends(db: DB, account: CurrentAccount):
    return service.overview(db, account)


@router.post("/requests", response_model=FriendRequestResult)
def send_request(
    data: FriendRequestInput, request: Request, response: Response, db: DB, account: CurrentAccount
):
    limit(request, "friend-request", str(account.id), quota=30)
    other, status, created = service.send_request(db, account, data.tag)
    response.status_code = 201 if created else 200
    return {"account_id": other.id, "display_name": other.public_name, "status": status}


@router.post("/{account_id}/accept", response_model=FriendRequestResult)
def accept(account_id: UUID, db: DB, account: CurrentAccount):
    other = service.accept(db, account, account_id)
    return {"account_id": other.id, "display_name": other.public_name, "status": "accepted"}


@router.post("/{account_id}/decline", status_code=204)
def decline(account_id: UUID, db: DB, account: CurrentAccount):
    service.decline(db, account, account_id)


@router.delete("/{account_id}", status_code=204)
def remove(account_id: UUID, db: DB, account: CurrentAccount):
    service.remove(db, account, account_id)


@internal.get("/{account_id}/friends", response_model=FriendIds)
def friends_of(account_id: UUID, db: DB):
    return {"friends": service.friend_ids(db, account_id)}
