import logging
import secrets
from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.accounts.models import Account
from app.auth.models import AuthSession, EmailToken
from app.auth.schemas import Login, Registration, TokenPair
from app.core.config import get_settings
from app.core.security import digest, hash_password, new_token, unauthorized, valid_password
from app.core.time import utcnow

LOG = logging.getLogger(__name__)


def locked_account(db: Session, account_id: UUID) -> Account | None:
    # FOR NO KEY UPDATE: serialises operations on one account (it conflicts with itself)
    # without blocking foreign keys from other accounts' rows (friendships), which
    # FOR UPDATE would turn into deadlocks when two players add each other.
    return db.scalar(
        select(Account)
        .where(Account.id == account_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )


def by_email(db: Session, email: str, *, lock: bool = False) -> Account | None:
    stmt = select(Account).where(Account.email == email)
    return db.scalar(stmt.with_for_update(key_share=True) if lock else stmt)


def revoke_sessions(db: Session, account_id: UUID) -> None:
    db.execute(delete(AuthSession).where(AuthSession.account_id == account_id))


def invalidate_tokens(db: Session, account_id: UUID, purpose: str | None = None) -> None:
    stmt = update(EmailToken).where(
        EmailToken.account_id == account_id, EmailToken.used_at.is_(None)
    )
    if purpose:
        stmt = stmt.where(EmailToken.purpose == purpose)
    db.execute(stmt.values(used_at=utcnow()))


def issue_email_token(
    db: Session, account: Account, purpose: str, target_email: str | None = None
) -> str:
    invalidate_tokens(db, account.id, purpose)
    config = get_settings()
    expires = (
        timedelta(hours=config.activation_hours)
        if purpose != "reset"
        else timedelta(minutes=config.reset_minutes)
    )
    token = new_token()
    db.add(
        EmailToken(
            digest=digest(token),
            account_id=account.id,
            purpose=purpose,
            target_email=target_email,
            expires_at=utcnow() + expires,
        )
    )
    return token


def register(db: Session, data: Registration) -> str | None:
    if by_email(db, data.email):
        return None
    password_hash = hash_password(data.password)
    for _ in range(50):
        stmt = (
            insert(Account)
            .values(
                email=data.email,
                username=data.username,
                username_key=data.username.casefold(),
                discriminator=secrets.randbelow(10000),
                password_hash=password_hash,
            )
            .on_conflict_do_nothing()
            .returning(Account.id)
        )
        account_id = db.scalar(stmt)
        if account_id:
            account = db.get(Account, account_id)
            token = issue_email_token(db, account, "verify")
            db.commit()
            LOG.info("Account registered: %s", account_id)
            return token
        if by_email(db, data.email):
            return None
    raise HTTPException(409, "No available discriminator. Choose another username")


def _make_pair(session: AuthSession, now) -> TokenPair:
    access, refresh = new_token(), new_token()
    session.access_digest = digest(access)
    session.refresh_digest = digest(refresh)
    session.access_expires_at = min(
        now + timedelta(minutes=get_settings().access_minutes), session.expires_at
    )
    return TokenPair(
        access_token=access,
        refresh_token=refresh,
        expires_in=max(0, int((session.access_expires_at - now).total_seconds())),
        refresh_expires_in=max(0, int((session.expires_at - now).total_seconds())),
    )


def login(db: Session, data: Login) -> TokenPair:
    account = by_email(db, data.email, lock=True)
    if not valid_password(data.password, account.password_hash if account else None):
        LOG.info("Login rejected")
        raise unauthorized("Invalid email or password")
    if account.verified_at is None:
        raise HTTPException(403, "Email not verified")
    now = utcnow()
    revoke_sessions(db, account.id)
    expires = (
        timedelta(days=get_settings().refresh_days)
        if data.remember_me
        else timedelta(hours=get_settings().short_session_hours)
    )
    session = AuthSession(account_id=account.id, expires_at=now + expires)
    result = _make_pair(session, now)
    db.add(session)
    account.last_login_at = now
    db.commit()
    LOG.info("Login accepted; session replaced for account %s", account.id)
    return result


def authenticate(db: Session, token: str, *, refresh: bool = False):
    column = AuthSession.refresh_digest if refresh else AuthSession.access_digest
    hashed = digest(token)
    account_id = db.scalar(select(AuthSession.account_id).where(column == hashed))
    if account_id is None:
        raise unauthorized()
    # All login/refresh/revoke and authenticated mutations take the account lock first.
    account = locked_account(db, account_id)
    session = db.scalar(select(AuthSession).where(column == hashed))
    now = utcnow()
    if (
        account is None
        or account.verified_at is None
        or session is None
        or session.expires_at <= now
        or (not refresh and session.access_expires_at <= now)
    ):
        raise unauthorized()
    return account, session


def refresh_session(db: Session, token: str) -> TokenPair:
    _, session = authenticate(db, token, refresh=True)
    result = _make_pair(session, utcnow())
    db.commit()
    return result


def email_token_account(db: Session, token: str, purpose: str):
    hashed = digest(token)
    owner = db.scalar(select(EmailToken.account_id).where(EmailToken.digest == hashed))
    if owner is None:
        raise HTTPException(400, "Invalid or expired email link")
    account = locked_account(db, owner)
    row = db.get(EmailToken, hashed, populate_existing=True)
    if (
        account is None
        or row is None
        or row.purpose != purpose
        or row.used_at is not None
        or row.expires_at <= utcnow()
    ):
        raise HTTPException(400, "Invalid or expired email link")
    return account, row


def verify_email(db: Session, token: str) -> None:
    account, row = email_token_account(db, token, "verify")
    account.verified_at = utcnow()
    row.used_at = utcnow()
    db.commit()
    LOG.info("Email verified for account %s", account.id)


def reset_password(db: Session, token: str, password: str) -> None:
    account, row = email_token_account(db, token, "reset")
    account.password_hash = hash_password(password)
    row.used_at = utcnow()
    invalidate_tokens(db, account.id)
    revoke_sessions(db, account.id)
    db.commit()
    LOG.info("Password reset; sessions revoked for account %s", account.id)


def confirm_email_change(db: Session, token: str) -> None:
    account, row = email_token_account(db, token, "change_email")
    account.email = row.target_email
    account.verified_at = utcnow()
    revoke_sessions(db, account.id)
    invalidate_tokens(db, account.id)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Email unavailable") from exc
