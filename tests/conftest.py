import os
import socket
from email import policy
from email.parser import BytesParser
from uuid import uuid4

import pytest
from aiosmtpd.controller import Controller
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from alembic import command
from app.core.config import get_settings
from app.database.session import get_engine


class MailInbox:
    def __init__(self):
        self.messages = []

    async def handle_DATA(self, server, session, envelope):  # noqa: N802
        self.messages.append(BytesParser(policy=policy.default).parsebytes(envelope.content))
        return "250 OK"


@pytest.fixture(scope="session")
def pg_schema():
    original = get_settings()
    if original.environment == "production":
        pytest.exit("Refusing to run tests with production configuration")
    raw = os.environ.get("TEST_DATABASE_URL")
    url = make_url(raw or original.sqlalchemy_url)
    if not raw:
        url = url.set(database=f"{url.database}_test")
    if not url.database or not url.database.endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must point to a database ending in _test")
    if url.get_backend_name() != "postgresql":
        pytest.exit("Tests require PostgreSQL")
    schema = f"test_{uuid4().hex}"
    admin = create_engine(url)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped = url.update_query_dict({"options": f"-csearch_path={schema}"})

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    inbox = MailInbox()
    controller = Controller(inbox, hostname="127.0.0.1", port=port)
    controller.start()
    try:
        with pytest.MonkeyPatch.context() as monkey:
            monkey.setenv("ENVIRONMENT", "test")
            monkey.setenv("DATABASE_URL", scoped.render_as_string(hide_password=False))
            monkey.setenv("SMTP_HOST", "127.0.0.1")
            monkey.setenv("SMTP_PORT", str(port))
            monkey.setenv("SMTP_MODE", "plain")
            monkey.setenv("SMTP_USERNAME", "")
            monkey.setenv("SMTP_PASSWORD", "")
            monkey.setenv("PUBLIC_BASE_URL", "http://testserver")
            monkey.setenv("MAX_CHARACTERS", "10")
            monkey.setenv("ENABLE_DOCS", "true")
            get_settings.cache_clear()
            get_engine.cache_clear()
            cfg = Config("alembic.ini")
            command.upgrade(cfg, "head")
            command.check(cfg)
            # Verify reversible initial migration on an isolated empty test schema.
            command.downgrade(cfg, "base")
            command.upgrade(cfg, "head")
            from app.main import app

            yield app, inbox
            get_engine().dispose()
            get_engine.cache_clear()
            get_settings.cache_clear()
    finally:
        controller.stop()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def client(pg_schema):
    app, inbox = pg_schema
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "TRUNCATE match_participants, matches, game_tickets, friendships, characters, "
                "email_tokens, auth_sessions, rate_limits, accounts CASCADE"
            )
        )
    inbox.messages.clear()
    with TestClient(app) as http:
        yield http, inbox
