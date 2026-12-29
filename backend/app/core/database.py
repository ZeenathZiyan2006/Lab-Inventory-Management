from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings, DEFAULT_SQLITE_URL
import logging

logger = logging.getLogger(__name__)

# Normalize relative SQLite URL if provided in .env and configure fallback
database_url = settings.DATABASE_URL
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg2://", 1)

def _build_sqlite_connect_args():
    return {"check_same_thread": False, "timeout": 30}

connect_args = _build_sqlite_connect_args() if database_url.startswith("sqlite") else {}

try:
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True
    )
    # Test connection
    with engine.connect() as conn:
        pass
    logger.info(f"Database connected successfully with {database_url.split('://')[0]}")
except Exception as e:
    logger.warning(f"Could not connect to {database_url}: {e}. Falling back to SQLite file storage.")
    engine = create_engine(
        DEFAULT_SQLITE_URL,
        connect_args=_build_sqlite_connect_args(),
        pool_pre_ping=True
    )

@event.listens_for(engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record):
    if engine.dialect.name == "sqlite":
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA synchronous=NORMAL")
        except Exception as pragma_err:
            logger.debug(f"SQLite pragma note: {pragma_err}")
        finally:
            cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
