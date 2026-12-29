
import logging

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings, DEFAULT_SQLITE_URL

logger = logging.getLogger(__name__)

database_url = settings.DATABASE_URL

# Normalize PostgreSQL connection URLs.
if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://",
        "postgresql+psycopg2://",
        1,
    )
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg2://",
        1,
    )

is_sqlite = database_url.startswith("sqlite")

def _build_sqlite_connect_args():
    return {"check_same_thread": False, "timeout": 30}

connect_args = _build_sqlite_connect_args() if is_sqlite else {}

# Do not silently fall back to SQLite if PostgreSQL connection fails.
try:
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )

    with engine.connect():
        pass

    logger.info(
        "Database connection successful (%s).",
        engine.dialect.name,
    )

except Exception:
    logger.exception(
        "Database connection failed (%s). Application startup stopped.",
        "SQLite" if is_sqlite else "PostgreSQL",
    )
    raise

@event.listens_for(engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record):
    if engine.dialect.name == "sqlite":
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA synchronous=NORMAL")
        except Exception as pragma_err:
            logger.debug("SQLite pragma note: %s", pragma_err)
        finally:
            cursor.close()

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
