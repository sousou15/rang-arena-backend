from concurrent.futures import ThreadPoolExecutor

from app.characters.catalogue import default_spells
from tests.helpers import account, character, path


def test_character_crud_and_ownership(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test")
    c = character(http, a, colors={"color_1": "#aaEEff"})
    assert c["colors"]["color_1"] == "#AAEEFF" and len(c["colors"]) == 5
    assert c["spells"] == default_spells("flambeur")
    url = path(f"/characters/{c['id']}")
    assert http.get(url, headers=b).status_code == 404
    assert http.patch(url, headers=b, json={"colors": {"color_1": "#F00FAA"}}).status_code == 404
    assert http.delete(url, headers=b, params={"confirm": "true"}).status_code == 404
    assert (
        http.post(
            path("/characters"), headers=b, json={"name": "testhero", "class_id": "lieur"}
        ).status_code
        == 409
    )
    reordered = list(reversed(c["spells"]))
    assert http.patch(url, headers=a, json={"spells": reordered}).status_code == 422
    # Fixed Godot order: class spells unchanged, the four commons may be swapped or replaced.
    spells = [*c["spells"][:6], "bandage", "tir", "pas", "rondache"]
    updated = http.patch(url, headers=a, json={"spells": spells, "colors": {"color_2": "#FFAAFF"}})
    assert updated.status_code == 200 and updated.json()["spells"] == spells
    assert updated.json()["colors"]["color_1"] == "#AAEEFF"
    assert http.post(url + "/select", headers=a).status_code == 200
    assert http.get(path("/characters"), headers=a).json()["last_character_id"] == c["id"]
    assert http.delete(url, headers=a).status_code == 400
    assert http.delete(url, headers=a, params={"confirm": "true"}).status_code == 204
    assert http.get(url, headers=a).status_code == 404
    assert http.get(path("/characters"), headers=a).json()["characters"] == []
    character(http, b, name="TestHero")


def test_catalogue_and_validation(client):
    http, inbox = client
    a = account(http, inbox)
    catalog = http.get(path("/characters/catalogue")).json()
    assert len(catalog["classes"]) == 5 and len(catalog["common_spells"]) == 6
    for cls in catalog["classes"]:
        char = character(http, a, f"Hero-{cls['id']}", cls["id"])
        assert len(char["spells"]) == 10
    for invalid in (
        {"name": "x", "class_id": "lieur"},
        {"name": "HeroBad", "class_id": "not-a-class"},
        {"name": "HeroBad", "class_id": "lieur", "colors": {"unknown": "#FFFFFF"}},
        {"name": "HeroBad", "class_id": "lieur", "colors": {"color_1": "blue"}},
        {"name": "HeroBad", "class_id": "lieur", "spells": default_spells("flambeur")},
        {"name": "HeroBad", "class_id": "lieur", "spells": ["eclat"] * 10},
    ):
        assert http.post(path("/characters"), headers=a, json=invalid).status_code == 422
    c = character(http, a, "Allowed")
    assert (
        http.patch(path(f"/characters/{c['id']}"), headers=a, json={"name": "NewName"}).status_code
        == 422
    )
    assert (
        http.get(path("/characters/name-available"), headers=a, params={"name": "ALLOWED"}).json()[
            "available"
        ]
        is False
    )


def test_character_limit_concurrent(client):
    http, inbox = client
    headers = account(http, inbox)
    for i in range(9):
        character(http, headers, name=f"Hero-{i}")

    def create(i):
        return http.post(
            path("/characters"),
            headers=headers,
            json={
                "name": f"Next-{i}",
                "class_id": "lieur",
            },
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(create, range(2))) == [201, 409]
    assert len(http.get(path("/characters"), headers=headers).json()["characters"]) == 10
