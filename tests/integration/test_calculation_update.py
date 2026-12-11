from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User


def auth_headers(user) -> dict:
    return {"Authorization": f"Bearer {User.create_access_token({'sub': str(user.id)})}"}


def create_division(client, headers, inputs):
    response = client.post("/calculations", json={"type": "division", "inputs": inputs}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


# Updating a division so a divisor is zero -> 400 with a clear message, data unchanged
def test_update_division_by_zero_returns_400_and_keeps_data(test_user):
    client = TestClient(app)
    headers = auth_headers(test_user)
    calc = create_division(client, headers, [100, 4])

    response = client.put(f"/calculations/{calc['id']}", json={"inputs": [10, 0]}, headers=headers)
    assert response.status_code == 400
    assert "divide by zero" in response.json()["detail"].lower()

    stored = client.get(f"/calculations/{calc['id']}", headers=headers).json()
    assert stored["inputs"] == [100, 4]
    assert stored["result"] == 25


# A valid update still recalculates the result
def test_update_division_valid_inputs(test_user):
    client = TestClient(app)
    headers = auth_headers(test_user)
    calc = create_division(client, headers, [100, 4])

    response = client.put(f"/calculations/{calc['id']}", json={"inputs": [9, 3]}, headers=headers)
    assert response.status_code == 200
    assert response.json()["inputs"] == [9, 3]
    assert response.json()["result"] == 3
