"""Purge expired session credentials and old rate-limit windows."""

from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.auth.models import AuthSession, EmailToken, RateLimit
from app.core.time import utcnow
from app.database.session import get_engine


def run() -> None:
    now = utcnow()
    with Session(get_engine()) as db, db.begin():
        sessions = db.execute(delete(AuthSession).where(AuthSession.expires_at <= now)).rowcount
        tokens = db.execute(delete(EmailToken).where(EmailToken.expires_at <= now)).rowcount
        limits = db.execute(
            delete(RateLimit).where(RateLimit.window_start < now - timedelta(days=2))
        ).rowcount
    print(f"Removed {sessions} sessions, {tokens} expired email tokens, {limits} old limits")


if __name__ == "__main__":
    run()
