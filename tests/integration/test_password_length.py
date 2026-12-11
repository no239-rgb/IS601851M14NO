"""
Tests for bug #48: bcrypt hashes at most 72 bytes, and the installed version refuses
longer passwords. Registration used to allow 8-128 characters and then answer 400 with
bcrypt's own text ("truncate manually if necessary (e.g. my_password[:72])"). Now the
limit is 72 bytes, with a clear message; accented letters and emoji count 2-4 bytes.
"""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.models.user import User
from app.schemas.user import PasswordUpdate

# The exact text users see
PASSWORD_TOO_LONG = ("Password must be at most 72 characters "
                     "(accented letters and emoji count as more than one)")

AT_LIMIT = {
    "72-ascii": "Aa1!" + "x" * 68,
    "72-bytes-accented": "Aa1!" + "é" * 34,   # 38 characters
    "72-bytes-emoji": "Aa1!" + "😀" * 17,      # 21 characters
}
OVER_LIMIT = {
    "73-ascii": ("Aa1!" + "x" * 69, "at most 72 characters"),
    "128-ascii": ("Aa1!" + "x" * 124, "at most 72 characters"),
    "74-bytes-accented": ("Aa1!" + "é" * 35, PASSWORD_TOO_LONG),
    "76-bytes-emoji": ("Aa1!" + "😀" * 18, PASSWORD_TOO_LONG),
}


def registration(password: str) -> dict:
    name = f"pl{uuid4().hex[:8]}"
    return {"username": name, "email": f"{name}@example.com", "password": password,
            "confirm_password": password, "first_name": "Pass", "last_name": "Len"}


@pytest.mark.parametrize("password", AT_LIMIT.values(), ids=AT_LIMIT.keys())
def test_password_at_72_bytes_registers_and_logs_in(db_session, password):
    assert len(password.encode("utf-8")) == 72
    client = TestClient(app)
    data = registration(password)
    assert client.post("/auth/register", json=data).status_code == 201
    login = client.post("/auth/login", json={"username": data["username"], "password": password})
    assert login.status_code == 200


@pytest.mark.parametrize("password, message", OVER_LIMIT.values(), ids=OVER_LIMIT.keys())
def test_password_over_72_bytes_is_refused_clearly(db_session, password, message):
    response = TestClient(app).post("/auth/register", json=registration(password))
    assert response.status_code == 422
    assert message in response.text
    assert "truncate manually" not in response.text


def test_model_register_refuses_long_password_with_clear_message(db_session):
    data = registration("Aa1!" + "x" * 69)
    data.pop("confirm_password")
    with pytest.raises(ValueError) as exc_info:
        User.register(db_session, data)
    assert str(exc_info.value) == PASSWORD_TOO_LONG


@pytest.mark.parametrize("new_password", ["Aa1!" + "x" * 69, "Aa1!" + "é" * 35],
                         ids=["73-ascii", "74-bytes-accented"])
def test_password_update_refuses_long_new_password(new_password):
    with pytest.raises(ValidationError):
        PasswordUpdate(current_password="OldPass123!", new_password=new_password,
                       confirm_new_password=new_password)
