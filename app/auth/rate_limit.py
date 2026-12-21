from datetime import timedelta

from fastapi import HTTPException, Request
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth.models import RateLimit
from app.core.security import digest
from app.core.time import utcnow
from app.database.session import get_engine


def limit(request: Request, action: str, identity: str = "", *, quota: int = 10) -> None:
    # Separate committed transaction so failed authentication still consumes a quota.
    now = utcnow()
    window = now.replace(minute=0, second=0, microsecond=0)
    ip = request.client.host if request.client else "unknown"
    keys = [(f"{action}:ip:{ip}", quota * 5)]
    if identity:
        keys.append((f"{action}:identity:{identity}", quota))
    blocked = False
    with Session(get_engine()) as db, db.begin():
        for key, maximum in keys:
            stmt = insert(RateLimit).values(key=digest(key), window_start=window, count=1)
            stmt = stmt.on_conflict_do_update(
                index_elements=[RateLimit.key, RateLimit.window_start],
                set_={"count": RateLimit.count + 1},
            ).returning(RateLimit.count)
            blocked |= db.scalar(stmt) > maximum
    if blocked:
        seconds = int((window + timedelta(hours=1) - now).total_seconds()) + 1
        raise HTTPException(429, "Too many attempts", headers={"Retry-After": str(seconds)})
