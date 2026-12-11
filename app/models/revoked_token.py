# app/models/revoked_token.py
"""
Access tokens that were logged out (bug #25).

A JWT stays valid until it expires, so logging out in the browser used to leave a
copied token working for up to 30 minutes. POST /auth/logout now records the token's
unique id (its "jti" claim) here, and every authenticated request checks this table.
A row is only needed until the token would have expired anyway; expired rows are
removed on each logout.

A new table (not a new column) because create_all adds missing tables to an existing
database, so no migration is needed.
"""
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String

from app.database import Base


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti = Column(String(64), primary_key=True)        # the token's unique id
    expires_at = Column(DateTime, nullable=False)     # UTC; the row can go after this

    @classmethod
    def revoke(cls, db, jti: str, expires_at: datetime) -> None:
        """Record a token as logged out and remove rows for tokens that have expired."""
        db.query(cls).filter(cls.expires_at < _utcnow_naive()).delete()
        if db.get(cls, jti) is None:
            db.add(cls(jti=jti, expires_at=expires_at))

    @classmethod
    def is_revoked(cls, db, jti: str) -> bool:
        return db.get(cls, jti) is not None
