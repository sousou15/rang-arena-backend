from uuid import UUID

from fastapi import APIRouter

from app.auth.dependencies import CurrentAccount
from app.characters.service import owned_character
from app.database.session import DB
from app.statistics.schemas import ClassStatistics, Statistics
from app.statistics.service import class_statistics, statistics

router = APIRouter(prefix="/statistics", tags=["Statistics"])


@router.get("/me", response_model=Statistics)
def account_totals(account: CurrentAccount, db: DB):
    return statistics(db, account.id)


@router.get("/me/classes", response_model=list[ClassStatistics])
def account_class_totals(account: CurrentAccount, db: DB):
    return class_statistics(db, account.id)


@router.get("/characters/{character_id}", response_model=Statistics)
def character_totals(character_id: UUID, account: CurrentAccount, db: DB):
    owned_character(db, account.id, character_id, include_deleted=True)
    return statistics(db, account.id, character_id)
