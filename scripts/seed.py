"""Idempotent local fixtures. Never enabled in production."""

from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts.models import Account
from app.characters.catalogue import CLASSES, default_colors, default_spells
from app.characters.models import Character
from app.core.config import get_settings
from app.core.security import hash_password
from app.core.time import utcnow
from app.database.session import get_engine
from app.matches.models import Match
from app.matches.schemas import MatchInput
from app.matches.service import record_match

PASSWORD = "RangTest123!"


def run() -> None:
    if get_settings().environment != "development":
        raise SystemExit("Seed is only enabled in development")
    print("Creating 10 verified local accounts")
    characters = []
    with Session(get_engine(), expire_on_commit=False) as db:
        for i in range(1, 11):
            email = f"joueur{i}@rang.test"
            account = db.scalar(select(Account).where(Account.email == email))
            if account is None:
                account = Account(
                    email=email,
                    username=f"Joueur{i}",
                    username_key=f"joueur{i}",
                    discriminator=500,
                    password_hash=hash_password(PASSWORD),
                    verified_at=utcnow(),
                )
                db.add(account)
                db.flush()
            # Do not reset real changes or resurrect removed test characters.
            cid = uuid5(NAMESPACE_URL, f"rang-arena-v05-seed-character-{i}")
            character = db.get(Character, cid)
            if character is None:
                class_id = list(CLASSES)[(i - 1) % 5]
                character = Character(
                    id=cid,
                    account_id=account.id,
                    name=f"TestArena-{i}",
                    name_key=f"testarena-{i}",
                    class_id=class_id,
                    colors=default_colors() | {"color_1": f"#{(i * 170123) % 0xFFFFFF:06X}"},
                    spells=default_spells(class_id),
                )
                db.add(character)
            characters.append(character)
        db.commit()
        start = datetime(2025, 1, 1, 12, tzinfo=UTC)
        for index in range(3):
            mid = uuid5(NAMESPACE_URL, f"rang-arena-v05-seed-match-{index}")
            if db.get(Match, mid):
                continue
            participants = [
                {
                    "character_id": c.id,
                    "team": i // 5,
                    "damage_dealt": (i + 1) * 400 + index * 100,
                    "damage_taken": (10 - i) * 500,
                    "healing_done": 100 * i,
                    "shields_given": 50 * i,
                }
                for i, c in enumerate(characters)
            ]
            record_match(
                db,
                MatchInput(
                    id=mid,
                    mode="private",
                    status="completed",
                    map_id="grand_theatre",
                    started_at=start + timedelta(hours=index),
                    ended_at=start + timedelta(hours=index, minutes=8),
                    turns=12,
                    winner_team=index % 2,
                    participants=participants,
                ),
            )
    print("Seed ready. For unchanged test accounts: joueur1@rang.test ... joueur10@rang.test")
    print(f"Development-only password: {PASSWORD}")


if __name__ == "__main__":
    run()
