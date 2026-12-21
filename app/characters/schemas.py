from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.auth.schemas import InputModel
from app.characters.catalogue import CLASSES, COLOR_SLOTS
from app.core.validation import HexColor, Name


def known_class(value: str) -> str:
    if value not in CLASSES:
        raise ValueError("Unknown class")
    return value


def valid_colors(value: dict[str, str]) -> dict[str, str]:
    if not value or not set(value).issubset(COLOR_SLOTS):
        raise ValueError("Use color_1 through color_5")
    return value


ClassId = Annotated[str, AfterValidator(known_class)]
Colors = Annotated[dict[str, HexColor], AfterValidator(valid_colors)]
Spells = Annotated[list[str], Field(min_length=10, max_length=10)]


class CharacterCreate(InputModel):
    name: Name
    class_id: ClassId
    colors: Colors | None = None
    spells: Spells | None = None


class CharacterUpdate(InputModel):
    colors: Colors | None = None
    spells: Spells | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if self.colors is None and self.spells is None:
            raise ValueError("Provide colors or spells")
        return self


class CharacterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    class_id: str
    colors: dict[str, str]
    spells: list[str]
    created_at: datetime
    last_used_at: datetime | None


class CharacterList(BaseModel):
    characters: list[CharacterRead]
    last_character_id: UUID | None
    limit: int
