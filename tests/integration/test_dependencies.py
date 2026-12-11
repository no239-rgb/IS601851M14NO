import pytest
from uuid import uuid4
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user, get_current_active_user
from app.main import app
from app.models.calculation import Calculation
from app.models.user import User
from app.schemas.user import UserResponse


def token_for(user_id) -> str:
    """A real access token, signed the same way the login endpoint signs it."""
    return User.create_access_token({"sub": str(user_id)})


# get_current_user with a valid token returns the user stored in the database
def test_get_current_user_valid_token_existing_user(db_session, test_user):
    user_response = get_current_user(token=token_for(test_user.id), db=db_session)

    assert isinstance(user_response, UserResponse)
    assert user_response.id == test_user.id
    assert user_response.username == test_user.username
    assert user_response.email == test_user.email
    assert user_response.first_name == test_user.first_name
    assert user_response.last_name == test_user.last_name
    assert user_response.is_active == test_user.is_active


# get_current_user with an invalid token -> 401
def test_get_current_user_invalid_token(db_session):
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token="invalidtoken", db=db_session)

    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert exc_info.value.detail == "Could not validate credentials"


# get_current_user with a valid token for a user that does not exist (e.g. deleted) -> 401
def test_get_current_user_deleted_user(db_session):
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token_for(uuid4()), db=db_session)

    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert exc_info.value.detail == "Could not validate credentials"


# get_current_active_user with an active user
def test_get_current_active_user_active(db_session, test_user):
    current_user = get_current_user(token=token_for(test_user.id), db=db_session)
    active_user = get_current_active_user(current_user=current_user)

    assert isinstance(active_user, UserResponse)
    assert active_user.is_active is True


# get_current_active_user with a user deactivated in the database -> 400
def test_get_current_active_user_inactive(db_session, test_user):
    test_user.is_active = False
    db_session.commit()

    current_user = get_current_user(token=token_for(test_user.id), db=db_session)

    with pytest.raises(HTTPException) as exc_info:
        get_current_active_user(current_user=current_user)

    assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
    assert exc_info.value.detail == "Inactive user"


# Through the API: a token stops working once the user is deactivated or deleted
def test_api_token_rejected_after_deactivation_or_deletion(db_session, test_user):
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {token_for(test_user.id)}"}
    body = {"type": "addition", "inputs": [1, 2]}

    assert client.post("/calculations", json=body, headers=headers).status_code == 201

    test_user.is_active = False
    db_session.commit()
    response = client.post("/calculations", json=body, headers=headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "Inactive user"

    db_session.query(Calculation).filter(Calculation.user_id == test_user.id).delete()
    db_session.delete(test_user)
    db_session.commit()
    response = client.post("/calculations", json=body, headers=headers)
    assert response.status_code == 401
