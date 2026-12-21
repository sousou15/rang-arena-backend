from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentAccount
from app.characters.catalogue import (
    CATALOGUE_VERSION,
    CLASSES,
    COLOR_SLOTS,
    COMMON_SPELLS,
    default_colors,
)
from app.characters.schemas import (
    CharacterCreate,
    CharacterList,
    CharacterRead,
    CharacterUpdate,
)
from app.characters.service import (
    create_character,
    delete_character,
    list_characters,
    name_available,
    owned_character,
    update_character,
)
from app.core.config import get_settings
from app.core.time import utcnow
from app.core.validation import Name
from app.database.session import DB

router = APIRouter(prefix="/characters", tags=["Characters"])


@router.get("/catalogue")
def catalogue():
    return {
        "catalogue_version": CATALOGUE_VERSION,
        "spell_order": "class spells in catalogue order, then four common spells",
        "classes": [{"id": key, "spells": values} for key, values in CLASSES.items()],
        "common_spells": COMMON_SPELLS,
        "required_common_spells": 4,
        "color_slots": COLOR_SLOTS,
        "default_colors": default_colors(),
        "max_characters": get_settings().max_characters,
    }


@router.get("/name-available")
def availability(name: Name, db: DB, account: CurrentAccount):
    return {"name": name, "available": name_available(db, name)}


@router.get("", response_model=CharacterList)
def listing(db: DB, account: CurrentAccount):
    characters = list_characters(db, account.id)
    used = [c for c in characters if c.last_used_at is not None]
    last = max(used, key=lambda c: c.last_used_at).id if used else None
    return CharacterList(
        characters=characters, last_character_id=last, limit=get_settings().max_characters
    )


@router.post("", response_model=CharacterRead, status_code=201)
def create(data: CharacterCreate, db: DB, account: CurrentAccount):
    return create_character(db, account.id, data)


@router.get("/{character_id}", response_model=CharacterRead)
def read(character_id: UUID, db: DB, account: CurrentAccount):
    return owned_character(db, account.id, character_id)


@router.patch("/{character_id}", response_model=CharacterRead)
def modify(character_id: UUID, data: CharacterUpdate, db: DB, account: CurrentAccount):
    return update_character(db, owned_character(db, account.id, character_id), data)


@router.post("/{character_id}/select", response_model=CharacterRead)
def select_character(character_id: UUID, db: DB, account: CurrentAccount):
    character = owned_character(db, account.id, character_id)
    character.last_used_at = utcnow()
    db.commit()
    return character


@router.delete("/{character_id}", status_code=204)
def remove(character_id: UUID, db: DB, account: CurrentAccount, confirm: bool = Query(False)):
    delete_character(db, owned_character(db, account.id, character_id), confirm)
    return Response(status_code=204)
