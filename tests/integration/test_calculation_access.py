"""
API tests for unauthorized access to the BREAD endpoints (Module 14 spec, negative
scenarios): without a valid token every endpoint answers 401, and one user cannot
read, edit or delete another user's calculation (404, as if it did not exist) or see it
in their list.
"""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

PASSWORD = "Passw0rd!"


def new_session(client: TestClient) -> dict:
    name = f"ac{uuid4().hex[:8]}"
    client.post("/auth/register", json={
        "username": name, "email": f"{name}@example.com", "password": PASSWORD,
        "confirm_password": PASSWORD, "first_name": "Acc", "last_name": "Ess",
    })
    token = client.post("/auth/login", json={"username": name, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def setup(db_session):
    client = TestClient(app)
    owner, other = new_session(client), new_session(client)
    calc = client.post("/calculations", headers=owner,
                       json={"type": "multiplication", "inputs": [3, 4]}).json()
    return client, owner, other, calc


def endpoints(calc_id: str) -> list:
    return [
        ("GET", "/calculations", None),
        ("POST", "/calculations", {"type": "addition", "inputs": [1, 2]}),
        ("GET", f"/calculations/{calc_id}", None),
        ("PUT", f"/calculations/{calc_id}", {"inputs": [9, 9]}),
        ("DELETE", f"/calculations/{calc_id}", None),
    ]


@pytest.mark.parametrize("auth", [
    None,
    {"Authorization": "Bearer not.a.token"},
    {"Authorization": "Basic dXNlcjpwYXNz"},
], ids=["no-token", "bad-token", "wrong-scheme"])
def test_every_endpoint_needs_a_valid_token(setup, auth):
    client, owner, _, calc = setup
    for method, url, body in endpoints(calc["id"]):
        response = client.request(method, url, json=body, headers=auth or {})
        assert response.status_code == 401, (method, url, response.status_code)
    # Nothing was changed, deleted or added
    after = client.get("/calculations", headers=owner).json()
    assert [(c["id"], c["inputs"]) for c in after] == [(calc["id"], [3, 4])]


def test_other_user_cannot_read_edit_or_delete(setup):
    client, owner, other, calc = setup
    url = f"/calculations/{calc['id']}"

    assert client.get(url, headers=other).status_code == 404
    assert client.put(url, headers=other, json={"inputs": [9, 9]}).status_code == 404
    assert client.delete(url, headers=other).status_code == 404

    saved = client.get(url, headers=owner)
    assert saved.status_code == 200
    assert saved.json()["inputs"] == [3, 4]
    assert saved.json()["result"] == 12


def test_other_user_does_not_see_it_in_their_list(setup):
    client, owner, other, calc = setup
    client.post("/calculations", headers=other, json={"type": "addition", "inputs": [5, 5]})
    theirs = client.get("/calculations", headers=other).json()
    assert calc["id"] not in [c["id"] for c in theirs]
    assert len(theirs) == 1
