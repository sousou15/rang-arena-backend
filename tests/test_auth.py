from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.accounts.models import Account
from app.auth.models import AuthSession, EmailToken
from app.core.security import digest
from app.core.time import utcnow
from app.database.session import get_engine
from tests.helpers import PASSWORD, account, bearer, login, path, register, token_from


def test_registration_activation_swagger_smtp(client):
    http, inbox = client
    assert http.get("/health").json()["status"] == "ok"
    assert http.get("/docs").status_code == 200
    assert path("/auth/login") in http.get("/openapi.json").json()["paths"]
    register(http, inbox, verify=False)
    assert len(inbox.messages) == 1
    assert "Activez" in inbox.messages[0]["Subject"]
    assert inbox.messages[0].get_body(preferencelist=("html",)) is not None
    token = token_from(inbox)
    response = http.post(path("/auth/login"), json={"email": "A@rang.test", "password": PASSWORD})
    assert response.status_code == 403
    view = http.get(path("/auth/email-action"), params={"token": token, "action": "verify"})
    assert view.status_code == 200 and "Confirmer" in view.text
    # Merely visiting the link does not activate the account.
    assert (
        http.post(
            path("/auth/login"), json={"email": "a@rang.test", "password": PASSWORD}
        ).status_code
        == 403
    )
    response = http.post(
        path("/auth/email-action/confirm"), data={"token": token, "action": "verify"}
    )
    assert response.status_code == 200
    assert http.post(path("/auth/verify-email"), json={"token": token}).status_code == 400
    tokens = login(http, remember_me=True)
    me = http.get(path("/accounts/me"), headers=bearer(tokens)).json()
    assert me["email"] == "a@rang.test" and me["public_name"].startswith("Youssef#")
    assert "password_hash" not in me
    with Session(get_engine()) as db:
        user = db.scalar(select(Account))
        assert user.password_hash.startswith("$argon2id$")
        assert db.get(EmailToken, digest(token)).used_at is not None
        session = db.scalar(select(AuthSession))
        assert session.access_digest == digest(tokens["access_token"])


def test_second_login_refresh_logout(client):
    http, inbox = client
    old = account(http, inbox)
    new = login(http)
    assert http.get(path("/accounts/me"), headers=old).status_code == 401
    rotated = http.post(path("/auth/refresh"), json={"refresh_token": new["refresh_token"]}).json()
    assert http.get(path("/accounts/me"), headers=bearer(new)).status_code == 401
    assert (
        http.post(path("/auth/refresh"), json={"refresh_token": new["refresh_token"]}).status_code
        == 401
    )
    assert http.get(path("/accounts/me"), headers=bearer(rotated)).status_code == 200
    assert http.post(path("/auth/logout"), headers=bearer(rotated)).status_code == 204
    assert http.get(path("/accounts/me"), headers=bearer(rotated)).status_code == 401


def test_concurrent_login_and_refresh(client):
    http, inbox = client
    register(http, inbox)
    with ThreadPoolExecutor(max_workers=2) as pool:
        sessions = list(pool.map(lambda _: login(http), range(2)))
    statuses = [http.get(path("/accounts/me"), headers=bearer(s)).status_code for s in sessions]
    assert sorted(statuses) == [200, 401]
    active = sessions[statuses.index(200)]

    def rotate(_):
        return http.post(
            path("/auth/refresh"), json={"refresh_token": active["refresh_token"]}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(rotate, range(2))) == [200, 401]


def test_resend_invalidates_old_token_and_expiration(client):
    http, inbox = client
    register(http, inbox, verify=False)
    old = token_from(inbox)
    assert (
        http.post(path("/auth/resend-verification"), json={"email": "a@rang.test"}).status_code
        == 202
    )
    fresh = token_from(inbox)
    assert old != fresh
    assert http.post(path("/auth/verify-email"), json={"token": old}).status_code == 400
    with Session(get_engine()) as db, db.begin():
        db.execute(
            update(EmailToken)
            .where(EmailToken.digest == digest(fresh))
            .values(expires_at=utcnow() - timedelta(seconds=1))
        )
    assert http.post(path("/auth/verify-email"), json={"token": fresh}).status_code == 400


def test_password_reset_revokes_session(client):
    http, inbox = client
    headers = account(http, inbox)
    assert (
        http.post(path("/auth/forgot-password"), json={"email": "a@rang.test"}).status_code == 202
    )
    token = token_from(inbox)
    payload = {"token": token, "new_password": "NewSecretPassword123!"}
    assert http.post(path("/auth/reset-password"), json=payload).status_code == 200
    assert http.post(path("/auth/reset-password"), json=payload).status_code == 400
    assert http.get(path("/accounts/me"), headers=headers).status_code == 401
    assert (
        http.post(
            path("/auth/login"), json={"email": "a@rang.test", "password": PASSWORD}
        ).status_code
        == 401
    )
    login(http, password=payload["new_password"])


def test_change_email_and_password(client):
    http, inbox = client
    headers = account(http, inbox)
    response = http.post(
        path("/accounts/me/email"),
        headers=headers,
        json={
            "current_password": PASSWORD,
            "new_email": "new@rang.test",
        },
    )
    assert response.status_code == 202, response.text
    assert http.get(path("/accounts/me"), headers=headers).json()["email"] == "a@rang.test"
    assert (
        http.post(path("/auth/confirm-email-change"), json={"token": token_from(inbox)}).status_code
        == 200
    )
    assert http.get(path("/accounts/me"), headers=headers).status_code == 401
    headers = bearer(login(http, "new@rang.test"))
    result = http.post(
        path("/accounts/me/password"),
        headers=headers,
        json={
            "current_password": PASSWORD,
            "new_password": "AnotherPassword123!",
        },
    )
    assert result.status_code == 200, result.text
    assert http.get(path("/accounts/me"), headers=headers).status_code == 401
    login(http, "new@rang.test", "AnotherPassword123!")


def test_abuse_and_no_password_echo(client):
    http, inbox = client
    invalid = http.post(
        path("/auth/register"),
        json={
            "email": "a@rang.test",
            "username": "Youssef",
            "password": "short-pass",
        },
    )
    assert invalid.status_code == 422 and "short-pass" not in invalid.text
    for _ in range(12):
        assert (
            http.post(
                path("/auth/login"), json={"email": "missing@rang.test", "password": "wrong"}
            ).status_code
            == 401
        )
    limited = http.post(
        path("/auth/login"), json={"email": "missing@rang.test", "password": "wrong"}
    )
    assert limited.status_code == 429 and "Retry-After" in limited.headers
    register(http, inbox)
    response = http.post(
        path("/auth/register"),
        json={
            "email": "A@rang.test",
            "username": "OtherName",
            "password": "DifferentPassword123!",
        },
    )
    assert response.status_code == 202
    assert len(inbox.messages) == 1
    login(http)


def test_expired_access_and_refresh(client):
    http, inbox = client
    register(http, inbox)
    tokens = login(http)
    with Session(get_engine()) as db, db.begin():
        db.execute(update(AuthSession).values(access_expires_at=utcnow() - timedelta(seconds=1)))
    assert http.get(path("/accounts/me"), headers=bearer(tokens)).status_code == 401
    renewed = http.post(
        path("/auth/refresh"), json={"refresh_token": tokens["refresh_token"]}
    ).json()
    with Session(get_engine()) as db, db.begin():
        db.execute(update(AuthSession).values(expires_at=utcnow() - timedelta(seconds=1)))
    assert (
        http.post(
            path("/auth/refresh"), json={"refresh_token": renewed["refresh_token"]}
        ).status_code
        == 401
    )


def test_distinct_accounts_same_pseudonym(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "youssef")
    first = http.get(path("/accounts/me"), headers=a).json()
    second = http.get(path("/accounts/me"), headers=b).json()
    assert first["discriminator"] != second["discriminator"]
    assert first["id"] != second["id"]
