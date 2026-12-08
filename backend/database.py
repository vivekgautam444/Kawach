"""Database setup for KAWACH.

Uses SQLAlchemy. SQLite for local development; set DATABASE_URL to a
PostgreSQL / Supabase connection string for production deployment.
Never store UPI PINs, OTPs, banking passwords or card CVVs.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Yield a SQLAlchemy session and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables defined in backend.models."""
    import backend.models  # noqa: F401  (registers models on Base.metadata)
    Base.metadata.create_all(bind=engine)
