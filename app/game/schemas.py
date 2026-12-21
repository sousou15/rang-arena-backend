from uuid import UUID

from pydantic import BaseModel

from app.auth.schemas import InputModel
from app.core.validation import Token


class GameServer(BaseModel):
    host: str
    port: int


class TicketIssued(BaseModel):
    ticket: str
    expires_in: int
    server: GameServer


class TicketRedeem(InputModel):
    ticket: Token


class TicketIdentity(BaseModel):
    account_id: UUID
    username: str
    display_name: str


class CharacterSnapshot(BaseModel):
    """Authoritative character configuration read by the Godot server."""

    id: UUID
    account_id: UUID
    name: str
    class_id: str
    colors: dict[str, str]
    spells: list[str]
