"""
API tests for GET /calculations (bug #14): the list is the user's own calculations,
newest first, in the same order every time.
"""
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User


def auth_headers(user) -> dict:
    return {"Authorization": f"Bearer {User.create_access_token({'sub': str(user.id)})}"}


def test_list_is_newest_first(test_user):
    client = TestClient(app)
    headers = auth_headers(test_user)
    created = [
        client.post("/calculations", headers=headers,
                    json={"type": "addition", "inputs": [n, 1]}).json()["id"]
        for n in range(5)
    ]

    listed = client.get("/calculations", headers=headers).json()

    assert [c["id"] for c in listed] == list(reversed(created))
    times = [c["created_at"] for c in listed]
    assert times == sorted(times, reverse=True)


def test_list_order_is_stable(test_user):
    client = TestClient(app)
    headers = auth_headers(test_user)
    for n in range(5):
        client.post("/calculations", headers=headers, json={"type": "multiplication", "inputs": [n, 2]})
    # Updating rows changes how Postgres stores them; the order must not change
    first = client.get("/calculations", headers=headers).json()
    for calc in first:
        client.put(f"/calculations/{calc['id']}", headers=headers, json={"inputs": [3, 3]})

    again = client.get("/calculations", headers=headers).json()
    assert [c["id"] for c in again] == [c["id"] for c in first]
