from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.characters.catalogue import default_colors, default_spells, spells_valid
from app.characters.models import Character
from app.characters.schemas import CharacterCreate, CharacterUpdate
from app.core.config import get_settings
from app.core.time import utcnow


def owned_character(
    db: Session, account_id: UUID, character_id: UUID, *, include_deleted: bool = False
) -> Character:
    stmt = select(Character).where(Character.id == character_id, Character.account_id == account_id)
    if not include_deleted:
        stmt = stmt.where(Character.deleted_at.is_(None))
    character = db.scalar(stmt)
    if character is None:
        raise HTTPException(404, "Character not found")
    return character


def list_characters(db: Session, account_id: UUID) -> list[Character]:
    return list(
        db.scalars(
            select(Character)
            .where(Character.account_id == account_id, Character.deleted_at.is_(None))
            .order_by(Character.created_at, Character.id)
        )
    )


def name_available(db: Session, name: str) -> bool:
    return (
        db.scalar(
            select(Character.id).where(
                Character.name_key == name.casefold(), Character.deleted_at.is_(None)
            )
        )
        is None
    )


def create_character(db: Session, account_id: UUID, data: CharacterCreate) -> Character:
    # CurrentAccount has locked the owning account for this transaction.
    count = db.scalar(
        select(func.count())
        .select_from(Character)
        .where(Character.account_id == account_id, Character.deleted_at.is_(None))
    )
    if count >= get_settings().max_characters:
        raise HTTPException(409, "Character limit reached")
    spells = data.spells or default_spells(data.class_id)
    if not spells_valid(data.class_id, spells):
        raise HTTPException(422, "Select the six class spells and four distinct common spells")
    character = Character(
        account_id=account_id,
        name=data.name,
        name_key=data.name.casefold(),
        class_id=data.class_id,
        colors=default_colors() | (data.colors or {}),
        spells=spells,
    )
    db.add(character)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(409, "Character name unavailable") from exc
        raise
    return character


def update_character(db: Session, character: Character, data: CharacterUpdate) -> Character:
    if data.spells is not None:
        if not spells_valid(character.class_id, data.spells):
            raise HTTPException(422, "Select the six class spells and four distinct common spells")
        character.spells = data.spells
    if data.colors is not None:
        character.colors = character.colors | data.colors
    db.commit()
    return character


def delete_character(db: Session, character: Character, confirmed: bool) -> None:
    if not confirmed:
        raise HTTPException(400, "Deletion must be confirmed")
    character.deleted_at = utcnow()
    db.commit()
