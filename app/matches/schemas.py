from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.auth.schemas import InputModel
from app.characters.schemas import ClassId

# Keep within PostgreSQL int32 and bound malformed requests.
Count = Annotated[int, Field(ge=0, le=2_000_000_000)]


class ParticipantInput(InputModel):
    character_id: UUID | None = None
    # Bot identity only for training. Humans are resolved from the database.
    bot_class: ClassId | None = None
    team: Literal[0, 1]
    damage_dealt: Count = 0
    damage_taken: Count = 0
    healing_done: Count = 0
    shields_given: Count = 0

    @model_validator(mode="after")
    def identify(self):
        if (self.character_id is None) == (self.bot_class is None):
            raise ValueError("Supply exactly one of character_id or bot_class")
        return self


class MatchInput(InputModel):
    id: UUID
    mode: Literal["private", "training"]
    status: Literal["completed", "cancelled"]
    map_id: Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r"^[a-z0-9_-]+$")]
    started_at: AwareDatetime
    ended_at: AwareDatetime
    turns: Count
    winner_team: Literal[0, 1] | None = None
    participants: Annotated[list[ParticipantInput], Field(min_length=2, max_length=10)]

    @model_validator(mode="after")
    def validate_match(self):
        if self.ended_at < self.started_at:
            raise ValueError("ended_at precedes started_at")
        if self.status == "cancelled" and self.winner_team is not None:
            raise ValueError("Cancelled matches have no winner")
        teams = [sum(p.team == team for p in self.participants) for team in (0, 1)]
        if teams[0] != teams[1] or not 1 <= teams[0] <= 5:
            raise ValueError("Teams must have equal size, from 1 to 5")
        humans = [p.character_id for p in self.participants if p.character_id]
        if len(humans) != len(set(humans)):
            raise ValueError("Duplicate characters")
        if self.mode == "private" and len(humans) != len(self.participants):
            raise ValueError("Bots are only allowed in training")
        if self.mode == "training" and (len(humans) != 1 or len(self.participants) != 2):
            raise ValueError("Training is a human versus one bot")
        return self


class ParticipantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    character_id: UUID | None
    name: str
    class_id: str
    team: int
    seat: int
    damage_dealt: int
    damage_taken: int
    healing_done: int
    shields_given: int


class MatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    mode: str
    status: str
    map_id: str
    team_size: int
    winner_team: int | None
    started_at: datetime
    ended_at: datetime
    duration_seconds: int
    turns: int
    participants: list[ParticipantRead]
    # Character of the requesting account in this match (account ids stay private).
    own_character_id: UUID | None = None


class MatchPage(BaseModel):
    total: int
    offset: int
    limit: int
    matches: list[MatchRead]


class MatchReceipt(BaseModel):
    id: UUID
    created: bool
