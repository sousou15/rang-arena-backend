from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from app.core.config import get_settings
from tests.helpers import account, character, path


def result(first, second, *, winner=0, status="completed", mode="private"):
    return {
        "id": str(uuid4()),
        "mode": mode,
        "status": status,
        "map_id": "grand_theatre",
        "started_at": "2026-01-01T10:00:00Z",
        "ended_at": "2026-01-01T10:10:00Z",
        "turns": 10,
        "winner_team": winner,
        "participants": [
            {
                "character_id": first,
                "team": 0,
                "damage_dealt": 300,
                "damage_taken": 200,
                "healing_done": 10,
                "shields_given": 20,
            },
            ({"character_id": second} if second else {"bot_class": "lieur"})
            | {"team": 1, "damage_dealt": 200, "damage_taken": 300},
        ],
    }


def server_headers():
    return {"X-Server-Key": get_settings().server_api_key.get_secret_value()}


def test_results_stats_history(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test")
    other = account(http, inbox, "c@rang.test")
    c1 = character(http, a)
    c2 = character(http, b, "OtherHero")
    data = result(c1["id"], c2["id"])
    url = path("/internal/matches")
    assert http.post(url, headers=a, json=data).status_code == 403
    response = http.post(url, headers=server_headers(), json=data)
    assert response.status_code == 201, response.text
    retry = http.post(url, headers=server_headers(), json=data)
    assert retry.status_code == 200 and retry.json()["created"] is False
    assert http.post(url, headers=server_headers(), json=data | {"turns": 99}).status_code == 409
    for payload in [
        result(c1["id"], c2["id"], winner=1),
        result(c1["id"], c2["id"], winner=None),
        result(c1["id"], c2["id"], winner=None, status="cancelled"),
        result(c1["id"], None, mode="training"),
    ]:
        r = http.post(url, headers=server_headers(), json=payload)
        assert r.status_code == 201, r.text
    totals = http.get(path("/statistics/me"), headers=a).json()
    assert totals == {
        "games": 3,
        "wins": 1,
        "losses": 1,
        "draws": 1,
        "win_rate": 33.33,
        "damage_dealt": 900,
        "damage_taken": 600,
        "healing_done": 30,
        "shields_given": 60,
    }
    assert http.get(path(f"/statistics/characters/{c1['id']}"), headers=a).json() == totals
    history = http.get(path("/matches"), headers=a, params={"limit": 2})
    assert history.json()["total"] == 5 and len(history.json()["matches"]) == 2
    assert http.get(path("/matches"), headers=a, params={"mode": "private"}).json()["total"] == 4
    details = http.get(path(f"/matches/{data['id']}"), headers=a).json()
    assert details["duration_seconds"] == 600 and details["team_size"] == 1
    assert details["participants"][0]["name"] == "TestHero"
    assert details["own_character_id"] == c1["id"]
    assert all(m["own_character_id"] == c1["id"] for m in history.json()["matches"])
    detail_b = http.get(path(f"/matches/{data['id']}"), headers=b).json()
    assert detail_b["own_character_id"] == c2["id"]
    assert http.get(path(f"/matches/{data['id']}"), headers=other).status_code == 404
    assert http.get(path(f"/statistics/characters/{c1['id']}"), headers=other).status_code == 404
    assert (
        http.delete(
            path(f"/characters/{c1['id']}"), headers=a, params={"confirm": "true"}
        ).status_code
        == 204
    )
    character(http, other, "TestHero")
    assert http.get(path("/statistics/me"), headers=a).json() == totals
    assert http.get(path(f"/matches/{data['id']}"), headers=a).json() == details


def test_invalid_result_atomic_and_parallel_idempotency(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test")
    c1 = character(http, a)
    c2 = character(http, b, "OtherHero")
    own = character(http, a, "SecondHero")
    url = path("/internal/matches")
    payload = result(c1["id"], str(uuid4()))
    assert http.post(url, headers=server_headers(), json=payload).status_code == 422
    payload["participants"][1]["character_id"] = own["id"]
    assert http.post(url, headers=server_headers(), json=payload).status_code == 422
    payload["participants"][1]["character_id"] = c2["id"]
    invalid = payload | {"ended_at": "2025-01-01T10:00:00Z"}
    assert http.post(url, headers=server_headers(), json=invalid).status_code == 422

    def send(_):
        return http.post(url, headers=server_headers(), json=payload).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, range(2))) == [200, 201]
    assert http.get(path("/statistics/me"), headers=a).json()["games"] == 1


def test_5v5(client):
    http, inbox = client
    chars, headers = [], []
    for i in range(10):
        token = account(http, inbox, f"p{i}@rang.test", f"Player{i}")
        headers.append(token)
        chars.append(character(http, token, f"Arena-{i}"))
    payload = result(chars[0]["id"], chars[1]["id"])
    payload["participants"] = [
        {"character_id": c["id"], "team": i // 5, "damage_dealt": 100} for i, c in enumerate(chars)
    ]
    assert (
        http.post(path("/internal/matches"), headers=server_headers(), json=payload).status_code
        == 201
    )
    for i, h in enumerate(headers):
        totals = http.get(path("/statistics/me"), headers=h).json()
        assert totals["games"] == 1 and totals["wins"] == int(i < 5)


def test_class_statistics(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test")
    other = account(http, inbox, "c@rang.test")
    fire = character(http, a)
    healer = character(http, a, "Soigneuse", class_id="lieur")
    rival = character(http, b, "OtherHero", class_id="siphon")
    url = path("/internal/matches")
    assert http.get(path("/statistics/me/classes"), headers=a).json() == []
    for payload in [
        result(fire["id"], rival["id"]),
        result(fire["id"], rival["id"], winner=1),
        result(healer["id"], rival["id"]),
        result(healer["id"], rival["id"], winner=None, status="cancelled"),
        result(healer["id"], None, mode="training"),
    ]:
        r = http.post(url, headers=server_headers(), json=payload)
        assert r.status_code == 201, r.text
    expected = [
        {
            "class_id": "flambeur",
            "games": 2,
            "wins": 1,
            "losses": 1,
            "draws": 0,
            "win_rate": 50.0,
            "damage_dealt": 600,
            "damage_taken": 400,
            "healing_done": 20,
            "shields_given": 40,
        },
        {
            "class_id": "lieur",
            "games": 1,
            "wins": 1,
            "losses": 0,
            "draws": 0,
            "win_rate": 100.0,
            "damage_dealt": 300,
            "damage_taken": 200,
            "healing_done": 10,
            "shields_given": 20,
        },
    ]
    assert http.get(path("/statistics/me/classes"), headers=a).json() == expected
    rows_b = http.get(path("/statistics/me/classes"), headers=b).json()
    assert [(r["class_id"], r["games"], r["wins"]) for r in rows_b] == [("siphon", 3, 1)]
    assert http.get(path("/statistics/me/classes"), headers=other).json() == []
    assert http.get(path("/statistics/me/classes")).status_code == 401
    assert (
        http.delete(
            path(f"/characters/{fire['id']}"), headers=a, params={"confirm": "true"}
        ).status_code
        == 204
    )
    assert http.get(path("/statistics/me/classes"), headers=a).json() == expected
    totals = http.get(path("/statistics/me"), headers=a).json()
    assert totals["games"] == sum(r["games"] for r in expected)
