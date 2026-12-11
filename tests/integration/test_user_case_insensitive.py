"""
Tests for bug #19: usernames and emails that differ only in letter case are the same
account. Registering "JohnDoe" when "johndoe" exists is a duplicate, and login works
with any capitalisation. The username and email are stored as entered.
"""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User

PASSWORD = "Passw0rd!"


def new_user(**overrides) -> dict:
    name = f"Case{uuid4().hex[:8]}"
    data = {
        "username": name, "email": f"{name}@Example.com", "password": PASSWORD,
        "confirm_password": PASSWORD, "first_name": "Case", "last_name": "Test",
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize("change", ["username", "email"])
def test_register_rejects_duplicate_that_differs_only_in_case(db_session, change):
    client = TestClient(app)
    first = new_user()
    assert client.post("/auth/register", json=first).status_code == 201

    # Same username (or email) in different case; the other field is new
    second = new_user()
    second[change] = first[change].swapcase()
    if change == "email":
        second["email"] = first["email"].upper()

    response = client.post("/auth/register", json=second)
    assert response.status_code == 400
    assert response.json()["detail"] == "Username or email already exists"


@pytest.mark.parametrize("login_with", [
    lambda u: u["username"].lower(),
    lambda u: u["username"].upper(),
    lambda u: u["email"].lower(),
    lambda u: u["email"].upper(),
], ids=["username-lower", "username-upper", "email-lower", "email-upper"])
def test_login_ignores_case(db_session, login_with):
    client = TestClient(app)
    user = new_user()
    assert client.post("/auth/register", json=user).status_code == 201

    response = client.post("/auth/login", json={"username": login_with(user), "password": PASSWORD})
    assert response.status_code == 200
    # The stored username keeps the case it was registered with
    assert response.json()["username"] == user["username"]


def test_login_still_checks_the_password(db_session):
    client = TestClient(app)
    user = new_user()
    client.post("/auth/register", json=user)
    response = client.post("/auth/login",
                           json={"username": user["username"].upper(), "password": "Wrong0rd!"})
    assert response.status_code == 401


def test_model_register_keeps_entered_case(db_session):
    data = new_user()
    user = User.register(db_session, {k: v for k, v in data.items() if k != "confirm_password"})
    db_session.commit()
    assert user.username == data["username"]
    assert user.email == data["email"]
    with pytest.raises(ValueError, match="already exists"):
        User.register(db_session, {**{k: v for k, v in new_user().items() if k != "confirm_password"},
                                   "username": data["username"].lower()})
