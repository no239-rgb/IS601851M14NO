from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.user import UserResponse
from app.models.revoked_token import RevokedToken
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> UserResponse:
    """
    Dependency to get the current user from the JWT token.

    The token only carries the user's id (`sub`), so the user is loaded from the
    database on every request. A token for a user that no longer exists is rejected
    with 401, and get_current_active_user sees the user's real is_active flag.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    claims = User.access_token_claims(token)
    if claims is None:
        raise credentials_exception
    # A token that was logged out (POST /auth/logout) no longer works
    if RevokedToken.is_revoked(db, claims["jti"]):
        raise credentials_exception

    user = db.query(User).filter(User.id == claims["user_id"]).first()
    if user is None:
        raise credentials_exception

    return UserResponse.model_validate(user)

def get_current_active_user(
    current_user: UserResponse = Depends(get_current_user)
) -> UserResponse:
    """
    Dependency to ensure that the current user is active.
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return current_user
