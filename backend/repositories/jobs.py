from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import JobRecord, utcnow
from backend.repositories.common import datetime_value, integer_id, isoformat, json_list, json_text


class JobsRepository:
    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _job(record: JobRecord | None) -> dict | None:
        if record is None:
            return None
        return {
            "job_id": str(record.id),
            "recruiter_id": str(record.user_id),
            "title": record.title,
            "description": record.description,
            "required_skills": json_list(record.required_skills),
            "qualifications": record.qualifications,
            "experience": record.experience,
            "is_open": record.is_open,
            "created_at": isoformat(record.created_at),
        }

    def get(self, job_id: str) -> dict | None:
        record_id = integer_id(job_id)
        return self._job(self.session.get(JobRecord, record_id)) if record_id is not None else None

    def list_for_recruiter(self, recruiter_id: str) -> list[dict]:
        owner_id = integer_id(recruiter_id)
        if owner_id is None:
            return []
        records = self.session.scalars(
            select(JobRecord).where(JobRecord.user_id == owner_id).order_by(JobRecord.created_at.desc(), JobRecord.id.desc())
        )
        return [self._job(record) for record in records]

    def list_open(self) -> list[dict]:
        records = self.session.scalars(
            select(JobRecord).where(JobRecord.is_open.is_(True)).order_by(JobRecord.created_at.desc(), JobRecord.id.desc())
        )
        return [self._job(record) for record in records]

    def create(self, recruiter_id: str, payload: dict) -> dict:
        owner_id = integer_id(recruiter_id)
        if owner_id is None:
            raise ValueError("Recruiter account ID is invalid.")
        record = JobRecord(
            user_id=owner_id,
            title=payload["title"],
            description=payload["description"],
            required_skills=json_text(payload.get("required_skills", [])),
            qualifications=payload.get("qualifications", ""),
            experience=payload.get("experience", ""),
            is_open=True,
            created_at=utcnow(),
        )
        self.session.add(record)
        self.session.flush()
        return self._job(record)

    def update(self, job: dict, payload: dict) -> dict:
        record_id = integer_id(job["job_id"])
        record = self.session.get(JobRecord, record_id) if record_id is not None else None
        if record is None:
            raise ValueError("Job opening no longer exists.")
        record.title = payload["title"]
        record.description = payload["description"]
        record.required_skills = json_text(payload.get("required_skills", []))
        record.qualifications = payload.get("qualifications", "")
        record.experience = payload.get("experience", "")
        self.session.flush()
        return self._job(record)

    def set_open(self, job: dict, is_open: bool) -> dict:
        record_id = integer_id(job["job_id"])
        record = self.session.get(JobRecord, record_id) if record_id is not None else None
        if record is None:
            raise ValueError("Job opening no longer exists.")
        record.is_open = is_open
        self.session.flush()
        return self._job(record)
