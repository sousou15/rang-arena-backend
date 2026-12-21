from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

from alembic.config import Config
from sqlalchemy import text, update
from sqlalchemy.orm import Session

from alembic import command
from app.characters.catalogue import CLASSES, default_spells
from app.core.config import get_settings
from app.core.time import utcnow
from app.database.session import get_engine
from app.game.models import GameTicket
from scripts import cleanup
from tests.helpers import account, character, path

SERVER = {"X-Server-Key": "rang-local-result-key-not-for-production-2026"}


def ticket(http, headers):
    response = http.post(path("/game/tickets"), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def redeem(http, value, headers=SERVER):
    return http.post(path("/internal/game/tickets/redeem"), headers=headers, json={"ticket": value})


def test_ticket_single_use_and_identity(client):
    http, inbox = client
    a = account(http, inbox)
    issued = ticket(http, a)
    assert issued["expires_in"] == get_settings().game_ticket_seconds
    assert issued["server"] == {"host": "127.0.0.1", "port": 7777}
    assert http.post(path("/game/tickets")).status_code == 401
    assert redeem(http, issued["ticket"], {}).status_code == 403
    assert redeem(http, issued["ticket"], {"X-Server-Key": "x" * 40}).status_code == 403
    identity = redeem(http, issued["ticket"])
    assert identity.status_code == 200, identity.text
    me = http.get(path("/accounts/me"), headers=a).json()
    assert identity.json()["account_id"] == me["id"]
    assert identity.json()["display_name"].startswith("Youssef#")
    assert "email" not in identity.json()
    assert redeem(http, issued["ticket"]).status_code == 401
    assert redeem(http, "z" * 43).status_code == 401


def test_ticket_expiry_and_replacement(client):
    http, inbox = client
    a = account(http, inbox)
    first = ticket(http, a)["ticket"]
    second = ticket(http, a)["ticket"]
    assert redeem(http, first).status_code == 401
    with Session(get_engine()) as db, db.begin():
        db.execute(update(GameTicket).values(expires_at=utcnow() - timedelta(seconds=1)))
    assert redeem(http, second).status_code == 401
    cleanup.run()
    with get_engine().connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM game_tickets")) == 0


def test_ticket_parallel_redemption(client):
    http, inbox = client
    value = ticket(http, account(http, inbox))["ticket"]
    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(lambda _: redeem(http, value).status_code, range(8)))
    assert codes == [200] + [401] * 7


def test_logout_and_other_accounts(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Brann")
    ta, tb = ticket(http, a)["ticket"], ticket(http, b)["ticket"]
    assert redeem(http, tb).json()["display_name"].startswith("Brann#")
    assert redeem(http, ta).json()["display_name"].startswith("Youssef#")
    # A ticket outlives nothing: once logged out, no new ticket can be requested.
    assert http.post(path("/auth/logout"), headers=a).status_code == 204
    assert http.post(path("/game/tickets"), headers=a).status_code == 401


def test_internal_character_snapshot(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Brann")
    owner = http.get(path("/accounts/me"), headers=a).json()["id"]
    other = http.get(path("/accounts/me"), headers=b).json()["id"]
    c = character(http, a, "Ezzy", "lieur", colors={"color_1": "#A72F48"})
    url = path(f"/internal/characters/{c['id']}")
    assert http.get(url, params={"account_id": owner}).status_code == 403
    snap = http.get(url, headers=SERVER, params={"account_id": owner})
    assert snap.status_code == 200, snap.text
    assert snap.json()["spells"] == default_spells("lieur")
    assert snap.json()["colors"]["color_1"] == "#A72F48" and snap.json()["name"] == "Ezzy"
    assert http.get(url, headers=SERVER, params={"account_id": other}).status_code == 404
    missing = path(f"/internal/characters/{uuid4()}")
    assert http.get(missing, headers=SERVER, params={"account_id": owner}).status_code == 404
    http.delete(path(f"/characters/{c['id']}"), headers=a, params={"confirm": "true"})
    assert http.get(url, headers=SERVER, params={"account_id": owner}).status_code == 404


def test_catalogue_version_and_spell_order(client):
    http, inbox = client
    catalogue = http.get(path("/characters/catalogue")).json()
    assert catalogue["catalogue_version"] == "0.4"
    a = account(http, inbox)
    shuffled = [*default_spells("farba")[6:], *default_spells("farba")[:6]]
    response = http.post(
        path("/characters"),
        headers=a,
        json={"name": "Wrong", "class_id": "farba", "spells": shuffled},
    )
    assert response.status_code == 422


def test_migration_reorders_existing_spells(client):
    http, _ = client
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "0001")
    with get_engine().begin() as conn:
        account_id = uuid4()
        conn.execute(
            text(
                "INSERT INTO accounts (id, email, username, username_key, discriminator, "
                "password_hash, created_at) "
                "VALUES (:id, 'm@rang.test', 'Mig', 'mig', 1, 'x', now())"
            ),
            {"id": account_id},
        )
        legacy = ["bandage", *reversed(CLASSES["siphon"]), "tir", "pas", "vigilance"]
        conn.execute(
            text(
                "INSERT INTO characters (id, account_id, name, name_key, class_id, colors, spells, "
                "created_at) VALUES (:id, :acc, 'Legacy', 'legacy', 'siphon', '{}', "
                "CAST(:spells AS JSONB), now())"
            ),
            {"id": uuid4(), "acc": account_id, "spells": str(legacy).replace("'", '"')},
        )
    command.upgrade(cfg, "head")
    with get_engine().connect() as conn:
        spells = conn.scalar(text("SELECT spells FROM characters WHERE name = 'Legacy'"))
    assert spells == [*CLASSES["siphon"], "bandage", "tir", "pas", "vigilance"]
