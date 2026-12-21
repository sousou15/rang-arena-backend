from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounts.models import Account
from app.auth.models import AuthSession, EmailToken, RateLimit
from app.characters.models import Character
from app.core.config import DEV_SERVER_KEY, Settings
from app.core.time import utcnow
from app.database.session import get_engine
from app.matches.models import Match
from scripts.cleanup import run as cleanup
from tests.helpers import account, character, login, path


def test_same_account_new_login_keeps_character(client):
    http, inbox = client
    headers = account(http, inbox)
    created = character(http, headers)
    from tests.helpers import bearer

    new = bearer(login(http))
    # Clear the connection pool to simulate a fresh API database connection.
    get_engine().dispose()
    result = http.get(path("/characters"), headers=new).json()
    assert result["characters"][0]["id"] == created["id"]


def test_cleanup_and_seed_production_guard(client, monkeypatch):
    http, inbox = client
    account(http, inbox)
    from datetime import timedelta

    with Session(get_engine()) as db, db.begin():
        session = db.scalar(select(AuthSession))
        session.expires_at = utcnow() - timedelta(days=1)
        token = db.scalar(select(EmailToken))
        token.expires_at = utcnow() - timedelta(days=1)
        db.add(RateLimit(key="0" * 64, window_start=utcnow() - timedelta(days=3), count=1))
    cleanup()
    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(AuthSession)) == 0
        assert db.scalar(select(func.count()).select_from(EmailToken)) == 0
        assert db.scalar(select(func.count()).select_from(Account)) == 1
        assert db.scalar(select(func.count()).select_from(Character)) == 0
        assert db.scalar(select(func.count()).select_from(Match)) == 0
    import pytest

    from scripts import seed

    with pytest.raises(SystemExit):
        seed.run()


def test_production_settings_reject_dev_secret():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(environment="production", server_api_key=DEV_SERVER_KEY)
