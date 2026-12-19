from contextlib import contextmanager

from sqlalchemy.orm import Session

from backend.repositories.applications import ApplicationsRepository
from backend.repositories.jobs import JobsRepository
from backend.repositories.resumes import ResumesRepository
from backend.repositories.users import UsersRepository


class SQLiteRepositories:
    def __init__(self, session: Session):
        self.session = session
        self.users = UsersRepository(session)
        self.jobs = JobsRepository(session)
        self.resumes = ResumesRepository(session)
        self.applications = ApplicationsRepository(session)

    @contextmanager
    def atomic(self):
        try:
            with self.session.begin_nested():
                yield
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
