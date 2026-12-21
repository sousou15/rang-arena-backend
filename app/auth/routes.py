from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.auth.dependencies import CurrentAccount
from app.auth.rate_limit import limit
from app.auth.schemas import (
    EmailRequest,
    Login,
    Message,
    PasswordReset,
    Refresh,
    Registration,
    TokenPair,
    TokenRequest,
)
from app.auth.service import (
    by_email,
    confirm_email_change,
    issue_email_token,
    login,
    refresh_session,
    register,
    reset_password,
    revoke_sessions,
    verify_email,
)
from app.core.validation import Password, Token
from app.database.session import DB
from app.mail.service import TEMPLATES, send_action

router = APIRouter(prefix="/auth", tags=["Authentication"])
GENERIC = Message(message="If eligible, an email will be sent")
ACTION_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
    ),
}


@router.post("/register", response_model=Message, status_code=202)
def registration(data: Registration, request: Request, db: DB):
    limit(request, "register", data.email, quota=5)
    token = register(db, data)
    if token:
        send_action(data.email, "verify", token)
    return GENERIC


@router.post("/resend-verification", response_model=Message, status_code=202)
def resend(data: EmailRequest, request: Request, db: DB):
    limit(request, "resend", data.email, quota=5)
    account = by_email(db, data.email, lock=True)
    if account and account.verified_at is None:
        token = issue_email_token(db, account, "verify")
        db.commit()
        send_action(data.email, "verify", token)
    return GENERIC


@router.post("/verify-email", response_model=Message)
def verify(data: TokenRequest, request: Request, db: DB):
    limit(request, "email-action", quota=20)
    verify_email(db, data.token)
    return Message(message="Email verified")


@router.post("/login", response_model=TokenPair)
def sign_in(data: Login, request: Request, db: DB):
    limit(request, "login", data.email, quota=12)
    return login(db, data)


@router.post("/refresh", response_model=TokenPair)
def refresh(data: Refresh, request: Request, db: DB):
    limit(request, "refresh", quota=200)
    return refresh_session(db, data.refresh_token)


@router.post("/logout", status_code=204)
def logout(account: CurrentAccount, db: DB):
    revoke_sessions(db, account.id)
    db.commit()
    return Response(status_code=204)


@router.post("/forgot-password", response_model=Message, status_code=202)
def forgot(data: EmailRequest, request: Request, db: DB):
    limit(request, "forgot", data.email, quota=5)
    account = by_email(db, data.email, lock=True)
    if account and account.verified_at is not None:
        token = issue_email_token(db, account, "reset")
        db.commit()
        send_action(data.email, "reset", token)
    return GENERIC


@router.post("/reset-password", response_model=Message)
def reset(data: PasswordReset, request: Request, db: DB):
    limit(request, "email-action", quota=20)
    reset_password(db, data.token, data.new_password)
    return Message(message="Password reset. Sign in again")


@router.post("/confirm-email-change", response_model=Message)
def confirm_change(data: TokenRequest, request: Request, db: DB):
    limit(request, "email-action", quota=20)
    confirm_email_change(db, data.token)
    return Message(message="Email changed. Sign in again")


def action_page(title: str, **kwargs) -> HTMLResponse:
    return HTMLResponse(
        TEMPLATES.get_template("email_action.html").render(title=title, **kwargs),
        headers=ACTION_HEADERS,
        status_code=kwargs.get("status", 200),
    )


@router.get("/email-action", include_in_schema=False)
def email_action(
    action: Literal["verify", "reset", "change_email"],
    token: Annotated[Token, Query()],
):
    # GET renders a confirmation form; scanners cannot consume single-use tokens.
    titles = {
        "verify": "Activer mon compte",
        "reset": "Réinitialiser mon mot de passe",
        "change_email": "Confirmer ma nouvelle adresse",
    }
    return action_page(titles[action], token=token, action=action)


@router.post("/email-action/confirm", include_in_schema=False)
def email_action_confirm(
    request: Request,
    db: DB,
    action: Annotated[Literal["verify", "reset", "change_email"], Form()],
    token: Annotated[Token, Form()],
    new_password: Annotated[Password | None, Form()] = None,
):
    try:
        limit(request, "email-action", quota=20)
        if action == "verify":
            verify_email(db, token)
        elif action == "reset":
            if new_password is None:
                raise HTTPException(400, "Password required")
            reset_password(db, token, new_password)
        else:
            confirm_email_change(db, token)
    except HTTPException as exc:
        return action_page(
            "Impossible de confirmer",
            message="Lien invalide, expiré ou indisponible. Demandez un nouveau lien.",
            status=exc.status_code,
        )
    return action_page("Confirmation réussie", message="Vous pouvez retourner dans Rang Arena.")
