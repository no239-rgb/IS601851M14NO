from app.database import engine
from app.models.user import Base
import app.models.revoked_token  # noqa: F401  (registers the revoked_tokens table)

def init_db():
    Base.metadata.create_all(bind=engine)

def drop_db():
    Base.metadata.drop_all(bind=engine)

if __name__ == "__main__":
    init_db() # pragma: no cover