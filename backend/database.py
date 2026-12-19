from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import sessionmaker

from backend.config import DATABASE_PATH
from backend.models import Base
from backend.repositories.core import SQLiteRepositories


def create_database_engine(database_path=DATABASE_PATH) -> Engine:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite", database=str(database_path)),
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


engine = create_database_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def initialize_database(bind: Engine = engine) -> None:
    Base.metadata.create_all(bind=bind)
    with bind.begin() as connection:
        duplicates = connection.execute(text(
            "SELECT 1 FROM candidates "
            "WHERE candidate_user_id IS NOT NULL AND job_id IS NOT NULL "
            "GROUP BY candidate_user_id, job_id HAVING COUNT(*) > 1 LIMIT 1"
        )).first()
        if duplicates:
            raise RuntimeError(
                "SQLite contains duplicate candidate/job applications; "
                "the uniqueness migration stopped without changing application records."
            )
        duplicate_emails = connection.execute(text(
            "SELECT 1 FROM users GROUP BY lower(trim(email)) HAVING COUNT(*) > 1 LIMIT 1"
        )).first()
        if duplicate_emails:
            raise RuntimeError(
                "SQLite contains duplicate case-insensitive account emails; "
                "the uniqueness migration stopped without changing account records."
            )
        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_normalized "
            "ON users(lower(trim(email)))"
        ))
        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_candidates_account_job "
            "ON candidates(candidate_user_id, job_id) "
            "WHERE candidate_user_id IS NOT NULL AND job_id IS NOT NULL"
        ))


def get_db() -> Generator[SQLiteRepositories, None, None]:
    session = SessionLocal()
    try:
        yield SQLiteRepositories(session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
