import pytest
from unittest.mock import patch
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import Engine
from sqlalchemy.orm.session import Session
import importlib
import sys

DATABASE_MODULE = "app.database"
MOCK_URL = "postgresql://user:password@localhost:5432/test_db"


@pytest.fixture
def database(monkeypatch):
    """
    Import a fresh copy of app.database with DATABASE_URL mocked, and put the
    original module back when the test ends.

    app.database reads settings.DATABASE_URL when it is imported, so the mock goes
    on the shared settings object first. monkeypatch undoes every change at teardown:
    the setting, the sys.modules entry and the `app.database` package attribute.
    Without that, later tests would get this fresh copy, whose Base has none of the
    models' tables.
    """
    import app
    import app.core.config

    monkeypatch.setattr(app.core.config.settings, "DATABASE_URL", MOCK_URL)
    monkeypatch.delitem(sys.modules, DATABASE_MODULE)
    # Setting the attribute to its current value records it, so it is restored at teardown
    monkeypatch.setattr(app, "database", app.database)
    return importlib.import_module(DATABASE_MODULE)


def test_base_declaration(database):
    """Test that Base is an instance of declarative_base."""
    Base = database.Base
    assert isinstance(Base, database.declarative_base().__class__)


def test_get_engine_success(database):
    """Test that get_engine returns a valid engine built from the (mocked) DATABASE_URL."""
    engine = database.get_engine()
    assert isinstance(engine, Engine)
    assert engine.url.render_as_string(hide_password=False) == MOCK_URL


def test_get_engine_failure(database):
    """Test that get_engine raises an error if the engine cannot be created."""
    with patch.object(database, "create_engine", side_effect=SQLAlchemyError("Engine error")):
        with pytest.raises(SQLAlchemyError, match="Engine error"):
            database.get_engine()


def test_get_sessionmaker(database):
    """Test that get_sessionmaker returns a valid sessionmaker."""
    engine = database.get_engine()
    SessionLocal = database.get_sessionmaker(engine)
    assert isinstance(SessionLocal, sessionmaker)


def test_original_database_module_is_restored():
    """
    Runs after the tests above (pytest keeps file order): the module the app and the
    models use must be back in place, with the models' tables on its Base.
    """
    import app
    import app.models.user
    database = sys.modules[DATABASE_MODULE]
    assert app.database is database
    assert database.Base is app.models.user.Base
    assert {"users", "calculations"} <= set(database.Base.metadata.tables)
