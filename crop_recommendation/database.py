import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

import pathlib

_ROOT_ENV = pathlib.Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ROOT_ENV, override=False)
load_dotenv(override=False)  # also try CWD as fallback

DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("MAIN_DATABASE_URL")
SOURCE_DATABASE_URL = os.getenv("SOURCE_DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL or MAIN_DATABASE_URL must be set.")
if not SOURCE_DATABASE_URL:
    raise RuntimeError("SOURCE_DATABASE_URL must be set to a PostgreSQL connection string.")
if not SOURCE_DATABASE_URL.startswith("postgresql"):
    raise RuntimeError("SOURCE_DATABASE_URL must use a PostgreSQL SQLAlchemy URL.")


def _engine_options(url: str) -> dict:
    options = {
        "future": True,
        "pool_pre_ping": True,
    }
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    return options


main_engine = create_engine(DATABASE_URL, **_engine_options(DATABASE_URL))
source_engine = create_engine(SOURCE_DATABASE_URL, **_engine_options(SOURCE_DATABASE_URL))
dataset_engine = source_engine

engine = main_engine
MainSessionLocal = sessionmaker(bind=main_engine, autoflush=False, autocommit=False, future=True)
SourceSessionLocal = sessionmaker(bind=source_engine, autoflush=False, autocommit=False, future=True)
SessionLocal = MainSessionLocal
Base = declarative_base()


def get_db():
    db = MainSessionLocal()
    try:
        yield db
    finally:
        db.close()
