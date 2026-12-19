from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import User, UserRecord, utcnow
from backend.repositories.common import integer_id, isoformat


class UsersRepository:
    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _user(record: UserRecord | None) -> User | None:
        if record is None:
            return None
        return User(
            id=str(record.id),
            name=record.name,
            email=record.email,
            password_hash=record.password_hash,
            role=record.role,
            auth_version=record.auth_version,
            created_at=isoformat(record.created_at),
        )

    def get_by_email(self, email: str) -> User | None:
        statement = select(UserRecord).where(func.lower(func.trim(UserRecord.email)) == email.lower().strip())
        return self._user(self.session.scalar(statement))

    def get_by_id(self, user_id: str) -> User | None:
        record_id = integer_id(user_id)
        return self._user(self.session.get(UserRecord, record_id)) if record_id is not None else None

    def create(self, name: str, email: str, password_hash: str, role: str) -> User | None:
        if self.get_by_email(email) is not None:
            return None
        record = UserRecord(
            name=name,
            email=email,
            password_hash=password_hash,
            role=role,
            auth_version=0,
            created_at=utcnow(),
        )
        self.session.add(record)
        try:
            self.session.flush()
        except IntegrityError:
            self.session.rollback()
            return None
        return self._user(record)

    def increment_auth_version(self, user: User) -> None:
        record_id = integer_id(user.id)
        record = self.session.get(UserRecord, record_id) if record_id is not None else None
        if record is None:
            return
        record.auth_version += 1
        self.session.flush()
