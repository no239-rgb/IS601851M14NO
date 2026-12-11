"""
API tests for results and inputs that aren't finite numbers (bug #9).

A result that overflows (e.g. 1e200 * 1e200) used to be saved as inf, and inf, -inf
and nan inputs (which Python's JSON parser makes from 1e400, Infinity and NaN) caused
500s. Now: an overflowing result is refused with 400, a non-finite input with a normal
422, nothing is saved, and the user's history keeps loading.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User

JSON = {"Content-Type": "application/json"}


def auth_headers(user) -> dict:
    return {"Authorization": f"Bearer {User.create_access_token({'sub': str(user.id)})}", **JSON}


@pytest.fixture
def client():
    return TestClient(app)


def history(client, headers) -> list:
    response = client.get("/calculations", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("calc_type, inputs", [
    ("multiplication", "[1e200, 1e200]"),
    ("division", "[1e300, 1e-300]"),
    ("addition", "[1.7e308, 1.7e308]"),
])
def test_create_with_overflowing_result_returns_400_and_saves_nothing(client, test_user, calc_type, inputs):
    headers = auth_headers(test_user)
    response = client.post("/calculations", headers=headers,
                           content=f'{{"type": "{calc_type}", "inputs": {inputs}}}')
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "The result is too large to calculate."
    assert history(client, headers) == []


def test_update_with_overflowing_result_returns_400_and_keeps_data(client, test_user):
    headers = auth_headers(test_user)
    calc = client.post("/calculations", headers=headers,
                       json={"type": "multiplication", "inputs": [2, 3]}).json()

    response = client.put(f"/calculations/{calc['id']}", headers=headers,
                          content='{"inputs": [1e200, 1e200]}')
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "The result is too large to calculate."

    stored = client.get(f"/calculations/{calc['id']}", headers=headers).json()
    assert stored["inputs"] == [2, 3]
    assert stored["result"] == 6
    assert len(history(client, headers)) == 1


@pytest.mark.parametrize("raw_value", ["1e400", "-1e400", "Infinity", "NaN"])
def test_create_with_non_finite_input_returns_422(client, test_user, raw_value):
    headers = auth_headers(test_user)
    response = client.post("/calculations", headers=headers,
                           content=f'{{"type": "addition", "inputs": [{raw_value}, 1]}}')
    assert response.status_code == 422, response.text
    message = response.json()["detail"][0]["msg"]
    assert "Inputs must be finite numbers" in message
    assert history(client, headers) == []


def test_update_with_non_finite_input_returns_422_and_keeps_data(client, test_user):
    headers = auth_headers(test_user)
    calc = client.post("/calculations", headers=headers,
                       json={"type": "addition", "inputs": [1, 2]}).json()

    response = client.put(f"/calculations/{calc['id']}", headers=headers,
                          content='{"inputs": [Infinity, 2]}')
    assert response.status_code == 422, response.text
    assert "Inputs must be finite numbers" in response.json()["detail"][0]["msg"]

    stored = client.get(f"/calculations/{calc['id']}", headers=headers).json()
    assert stored["inputs"] == [1, 2]
    assert stored["result"] == 3


def test_other_validation_errors_keep_the_default_format(client, test_user):
    """The JSON-safe 422 handler leaves ordinary validation errors unchanged."""
    headers = auth_headers(test_user)
    response = client.post("/calculations", headers=headers,
                           json={"type": "division", "inputs": [10, 0]})
    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert error["msg"] == "Value error, Cannot divide by zero"
    assert error["input"] == {"type": "division", "inputs": [10, 0]}
