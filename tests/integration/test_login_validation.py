"""
Tests for bug #17: a wrong username or password gets 401 "Invalid username or
password" whatever its length, like /auth/token. Registration's length rules used to
give 422 at login (revealing the rules), and a wrong password longer than bcrypt's
72 bytes gave 500.
"""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.jwt import get_password_hash, verify_password
from app.main import app

PASSWORD = "Passw0rd!"
INVALID = {"detail": "Invalid username or password"}


@pytest.fixture
def account(db_session) -> dict:
    name = f"lv{uuid4().hex[:8]}"
    # A long email (over the old 50-character login limit)
    email = f"{'long' * 10}.{name}@example.com"
    response = TestClient(app).post("/auth/register", json={
        "username": name, "email": email, "password": PASSWORD,
        "confirm_password": PASSWORD, "first_name": "Log", "last_name": "In",
    })
    assert response.status_code == 201, response.text
    return {"username": name, "email": email}


@pytest.mark.parametrize("password", [
    "abc",               # shorter than registration's 8
    "Wrong0rd!",         # ordinary wrong password
    "Aa1!" + "x" * 69,   # 73 characters: over bcrypt's 72 bytes
    "Aa1!" + "x" * 124,  # 128 characters: the largest allowed
], ids=["short", "ordinary", "73-chars", "128-chars"])
@pytest.mark.parametrize("endpoint", ["json", "form"])
def test_wrong_password_of_any_length_is_401(account, password, endpoint):
    client = TestClient(app, raise_server_exceptions=False)
    if endpoint == "json":
        response = client.post("/auth/login",
                               json={"username": account["username"], "password": password})
    else:
        response = client.post("/auth/token",
                               data={"username": account["username"], "password": password})
    assert response.status_code == 401
    assert response.json() == INVALID


@pytest.mark.parametrize("username", ["ab", "x" * 51], ids=["short", "51-chars"])
def test_unknown_username_of_any_length_is_401(db_session, username):
    response = TestClient(app).post("/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 401
    assert response.json() == INVALID


def test_login_with_long_email(account):
    assert len(account["email"]) > 50
    response = TestClient(app).post("/auth/login",
                                    json={"username": account["email"], "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["username"] == account["username"]


@pytest.mark.parametrize("body", [
    {"username": "", "password": PASSWORD},
    {"username": "someone", "password": ""},
    {"username": "someone"},
    {"password": PASSWORD},
    {"username": "someone", "password": "x" * 129},
], ids=["empty-username", "empty-password", "no-password", "no-username", "oversized"])
def test_malformed_login_is_422_without_password_rules(db_session, body):
    response = TestClient(app).post("/auth/login", json=body)
    assert response.status_code == 422
    assert "at least 8 characters" not in response.text  # the registration rule


def test_verify_password_rejects_overlong_password_instead_of_raising():
    hashed = get_password_hash(PASSWORD)
    assert verify_password(PASSWORD, hashed) is True
    assert verify_password("x" * 73, hashed) is False
    assert verify_password("x" * 5000, hashed) is False
