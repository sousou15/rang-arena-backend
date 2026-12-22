from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.accounts.models import Account
from app.characters.models import Character
from app.core.time import utcnow
from app.friends.models import Friendship

PENDING = "pending"
ACCEPTED = "accepted"


def ordered(a: UUID, b: UUID) -> tuple[UUID, UUID]:
    return (a, b) if a < b else (b, a)


def find_by_tag(db: Session, tag: str) -> Account | None:
    name, _, number = tag.rpartition("#")
    return db.scalar(
        select(Account).where(
            Account.username_key == name.strip().casefold(),
            Account.discriminator == int(number),
            Account.verified_at.is_not(None),
        )
    )


def _pair(db: Session, a: UUID, b: UUID) -> Friendship | None:
    low, high = ordered(a, b)
    return db.scalar(
        select(Friendship)
        .where(Friendship.account_low == low, Friendship.account_high == high)
        .with_for_update()
    )


def send_request(db: Session, me: Account, tag: str) -> tuple[Account, str, bool]:
    """Returns (other account, status, created). A request in both directions
    becomes a friendship; repeating a request changes nothing."""
    other = find_by_tag(db, tag)
    if other is None:
        raise HTTPException(404, "Player not found")
    if other.id == me.id:
        raise HTTPException(422, "You cannot add yourself")
    low, high = ordered(me.id, other.id)
    # ON CONFLICT: two players adding each other at the same moment share one row.
    created = db.scalar(
        insert(Friendship)
        .values(
            account_low=low,
            account_high=high,
            requester_id=me.id,
            status=PENDING,
            created_at=utcnow(),
        )
        .on_conflict_do_nothing(index_elements=["account_low", "account_high"])
        .returning(Friendship.id)
    )
    friendship = _pair(db, me.id, other.id)
    if created is None:
        if friendship.status == ACCEPTED:
            raise HTTPException(409, "Already friends")
        if friendship.requester_id != me.id:
            friendship.status = ACCEPTED
            friendship.responded_at = utcnow()
    db.commit()
    return other, friendship.status, created is not None


def _incoming(db: Session, me: Account, other_id: UUID) -> Friendship:
    friendship = _pair(db, me.id, other_id)
    if friendship is None or friendship.status != PENDING or friendship.requester_id == me.id:
        raise HTTPException(404, "Friend request not found")
    return friendship


def accept(db: Session, me: Account, other_id: UUID) -> Account:
    friendship = _incoming(db, me, other_id)
    friendship.status = ACCEPTED
    friendship.responded_at = utcnow()
    db.commit()
    return db.get(Account, other_id)


def decline(db: Session, me: Account, other_id: UUID) -> None:
    db.delete(_incoming(db, me, other_id))
    db.commit()


def remove(db: Session, me: Account, other_id: UUID) -> None:
    """Removes a friend or cancels one's own pending request."""
    low, high = ordered(me.id, other_id)
    removed = db.execute(
        delete(Friendship).where(
            Friendship.account_low == low,
            Friendship.account_high == high,
            or_(Friendship.status == ACCEPTED, Friendship.requester_id == me.id),
        )
    ).rowcount
    if not removed:
        raise HTTPException(404, "Friend not found")
    db.commit()


def overview(db: Session, me: Account) -> dict:
    rows = db.execute(
        select(Friendship, Account)
        .join(
            Account,
            or_(
                (Friendship.account_low == me.id) & (Account.id == Friendship.account_high),
                (Friendship.account_high == me.id) & (Account.id == Friendship.account_low),
            ),
        )
        .order_by(Account.username_key, Account.discriminator)
    ).all()
    accepted = [account.id for friendship, account in rows if friendship.status == ACCEPTED]
    classes = _last_classes(db, accepted)
    result = {"friends": [], "incoming": [], "outgoing": []}
    for friendship, account in rows:
        name = account.public_name
        if friendship.status == ACCEPTED:
            result["friends"].append(
                {
                    "account_id": account.id,
                    "display_name": name,
                    "class_id": classes.get(account.id),
                    "since": friendship.responded_at or friendship.created_at,
                }
            )
        else:
            entry = {
                "account_id": account.id,
                "display_name": name,
                "created_at": friendship.created_at,
            }
            result["outgoing" if friendship.requester_id == me.id else "incoming"].append(entry)
    return result


def _last_classes(db: Session, account_ids: list[UUID]) -> dict[UUID, str]:
    """Class of each account's most recently used (or created) living character."""
    if not account_ids:
        return {}
    characters = db.scalars(
        select(Character).where(
            Character.account_id.in_(account_ids), Character.deleted_at.is_(None)
        )
    ).all()
    best: dict[UUID, Character] = {}
    for c in characters:
        key = (c.last_used_at or c.created_at, c.created_at)
        current = best.get(c.account_id)
        if current is None or key > (
            current.last_used_at or current.created_at,
            current.created_at,
        ):
            best[c.account_id] = c
    return {account_id: c.class_id for account_id, c in best.items()}


def friend_ids(db: Session, account_id: UUID) -> list[UUID]:
    rows = db.scalars(
        select(Friendship).where(
            Friendship.status == ACCEPTED,
            or_(Friendship.account_low == account_id, Friendship.account_high == account_id),
        )
    ).all()
    return [row.other(account_id) for row in rows]
