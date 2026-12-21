from urllib.parse import parse_qs, urlparse

ROOT = "/api/v1"
PASSWORD = "RangTest123!"


def path(route):
    return ROOT + route


def token_from(inbox, index=-1):
    body = inbox.messages[index].get_body(preferencelist=("plain",)).get_content()
    link = next(line for line in body.splitlines() if line.startswith("http"))
    return parse_qs(urlparse(link).query)["token"][0]


def register(http, inbox, email="a@rang.test", username="Youssef", verify=True):
    response = http.post(
        path("/auth/register"),
        json={
            "email": email,
            "username": username,
            "password": PASSWORD,
        },
    )
    assert response.status_code == 202, response.text
    if verify:
        response = http.post(path("/auth/verify-email"), json={"token": token_from(inbox)})
        assert response.status_code == 200, response.text


def login(http, email="a@rang.test", password=PASSWORD, **kwargs):
    response = http.post(
        path("/auth/login"),
        json={
            "email": email,
            "password": password,
            **kwargs,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def account(http, inbox, email="a@rang.test", username="Youssef"):
    register(http, inbox, email, username)
    return bearer(login(http, email))


def character(http, headers, name="TestHero", class_id="flambeur", **kwargs):
    response = http.post(
        path("/characters"),
        headers=headers,
        json={
            "name": name,
            "class_id": class_id,
            **kwargs,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
