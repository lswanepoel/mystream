import os
from sqlmodel import SQLModel, create_engine, Session

os.makedirs("data", exist_ok=True)

engine = create_engine(
    "sqlite:///data/marketplace.db",
    connect_args={"check_same_thread": False},
)


def create_db_and_tables():
    import backend.models  # noqa: F401 — registers all tables via __init__.py
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
