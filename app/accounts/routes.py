from fastapi import APIRouter, HTTPException, Request

from app.accounts.schemas import AccountRead, EmailChange, PasswordChange
from app.auth.dependencies import CurrentAccount
from app.auth.rate_limit import limit
from app.auth.schemas import Message
from app.auth.service import by_email, invalidate_tokens, issue_email_token, revoke_sessions
from app.core.security import hash_password, valid_password
from app.database.session import DB
from app.mail.service import send_action

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("/me", response_model=AccountRead)
def me(account: CurrentAccount):
    return account


@router.post("/me/password", response_model=Message)
def change_password(data: PasswordChange, request: Request, account: CurrentAccount, db: DB):
    limit(request, "password-change", str(account.id), quota=5)
    if not valid_password(data.current_password, account.password_hash):
        raise HTTPException(403, "Incorrect password")
    account.password_hash = hash_password(data.new_password)
    revoke_sessions(db, account.id)
    invalidate_tokens(db, account.id)
    db.commit()
    return Message(message="Password changed. Sign in again")


@router.post("/me/email", response_model=Message, status_code=202)
def change_email(data: EmailChange, request: Request, account: CurrentAccount, db: DB):
    limit(request, "email-change", str(account.id), quota=5)
    if not valid_password(data.current_password, account.password_hash):
        raise HTTPException(403, "Incorrect password")
    if by_email(db, data.new_email):
        raise HTTPException(409, "Email unavailable")
    token = issue_email_token(db, account, "change_email", data.new_email)
    db.commit()
    send_action(data.new_email, "change_email", token)
    return Message(message="Confirm the new email address")
