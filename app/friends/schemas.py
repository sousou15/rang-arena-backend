from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.auth.schemas import InputModel

# Public tag shown in game: "Youssef#0042".
FriendTag = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=25, pattern=r"^.+#\d{4}$"),
]


class FriendRequestInput(InputModel):
    tag: FriendTag


class FriendRequestResult(BaseModel):
    account_id: UUID
    display_name: str
    status: str


class FriendRead(BaseModel):
    account_id: UUID
    display_name: str
    # Class of the friend's most recently used character, for the portrait.
    class_id: str | None
    since: datetime


class FriendRequestRead(BaseModel):
    account_id: UUID
    display_name: str
    created_at: datetime


class FriendsOverview(BaseModel):
    friends: list[FriendRead]
    incoming: list[FriendRequestRead]
    outgoing: list[FriendRequestRead]


class FriendIds(BaseModel):
    friends: list[UUID]
