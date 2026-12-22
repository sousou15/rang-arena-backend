from concurrent.futures import ThreadPoolExecutor

from tests.helpers import account, character, path

SERVER = {"X-Server-Key": "rang-local-result-key-not-for-production-2026"}


def me(http, headers):
    return http.get(path("/accounts/me"), headers=headers).json()


def tag(http, headers):
    data = me(http, headers)
    return f"{data['username']}#{data['discriminator']:04d}"


def friends(http, headers):
    response = http.get(path("/friends"), headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def ask(http, headers, value):
    return http.post(path("/friends/requests"), headers=headers, json={"tag": value})


def test_request_accept_and_list(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Jaimito")
    character(http, b, "Jaim", "lumpen")
    sent = ask(http, a, tag(http, b))
    assert sent.status_code == 201 and sent.json()["status"] == "pending"
    # Repeating the request changes nothing: a single pending request per pair.
    assert ask(http, a, tag(http, b)).status_code == 200
    assert len(friends(http, b)["incoming"]) == 1
    assert friends(http, a)["outgoing"][0]["display_name"] == tag(http, b)
    assert http.get(path("/friends")).status_code == 401
    accepted = http.post(path(f"/friends/{me(http, a)['id']}/accept"), headers=b)
    assert accepted.status_code == 200 and accepted.json()["status"] == "accepted"
    listed = friends(http, a)["friends"]
    assert [f["display_name"] for f in listed] == [tag(http, b)]
    assert listed[0]["class_id"] == "lumpen"
    assert friends(http, b)["friends"][0]["class_id"] is None
    assert ask(http, a, tag(http, b)).status_code == 409


def test_unknown_self_and_case(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Jaimito")
    assert ask(http, a, "Personne#0001").status_code == 404
    assert ask(http, a, "pasdetag").status_code == 422
    assert ask(http, a, tag(http, a)).status_code == 422
    lower = tag(http, b).lower()
    assert ask(http, a, lower).status_code == 201


def test_decline_then_ask_again_immediately(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Jaimito")
    a_id = me(http, a)["id"]
    ask(http, a, tag(http, b))
    assert http.post(path(f"/friends/{a_id}/decline"), headers=b).status_code == 204
    assert friends(http, b)["incoming"] == []
    # No waiting period: either side can ask again right away.
    assert ask(http, a, tag(http, b)).status_code == 201
    assert http.post(path(f"/friends/{a_id}/decline"), headers=b).status_code == 204
    assert ask(http, b, tag(http, a)).status_code == 201
    # Only the receiver may accept or decline.
    b_id = me(http, b)["id"]
    assert http.post(path(f"/friends/{a_id}/accept"), headers=b).status_code == 404
    assert http.post(path(f"/friends/{b_id}/accept"), headers=a).status_code == 200


def test_mutual_request_becomes_friendship(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Jaimito")
    ask(http, a, tag(http, b))
    mutual = ask(http, b, tag(http, a))
    assert mutual.status_code == 200 and mutual.json()["status"] == "accepted"
    assert len(friends(http, a)["friends"]) == 1 and friends(http, a)["incoming"] == []


def test_simultaneous_requests_share_one_row(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Jaimito")
    ta, tb = tag(http, a), tag(http, b)
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda job: ask(http, *job).status_code, [(a, tb), (b, ta)]))
    assert sorted(codes) == [200, 201]
    assert len(friends(http, a)["friends"]) == 1


def test_remove_cancel_and_internal(client):
    http, inbox = client
    a = account(http, inbox)
    b = account(http, inbox, "b@rang.test", "Jaimito")
    c = account(http, inbox, "c@rang.test", "Cleo")
    a_id, b_id, c_id = me(http, a)["id"], me(http, b)["id"], me(http, c)["id"]
    ask(http, a, tag(http, b))
    http.post(path(f"/friends/{a_id}/accept"), headers=b)
    ask(http, a, tag(http, c))
    url = path(f"/internal/accounts/{a_id}/friends")
    assert http.get(url).status_code == 403
    assert http.get(url, headers=SERVER).json() == {"friends": [b_id]}
    # Cancel one's own pending request; the receiver cannot "remove" it.
    assert http.delete(path(f"/friends/{a_id}"), headers=c).status_code == 404
    assert http.delete(path(f"/friends/{c_id}"), headers=a).status_code == 204
    assert friends(http, c)["incoming"] == []
    assert http.delete(path(f"/friends/{a_id}"), headers=b).status_code == 204
    assert friends(http, a)["friends"] == []
    assert http.get(url, headers=SERVER).json() == {"friends": []}


def test_request_rate_limit(client):
    http, inbox = client
    a = account(http, inbox)
    codes = [ask(http, a, f"Personne#{i:04d}").status_code for i in range(31)]
    assert codes[:30] == [404] * 30 and codes[30] == 429
