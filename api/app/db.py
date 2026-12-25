from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


# Hosts hand out postgres:// or postgresql:// addresses; SQLAlchemy needs to be told to use psycopg 3.
url = "postgresql+psycopg://" + settings.database_url.split("://", 1)[1]

# prepare_threshold=None keeps this working behind a connection pooler such as Neon's.
engine = create_engine(url, pool_pre_ping=True, pool_size=5, connect_args={"prepare_threshold": None})
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
