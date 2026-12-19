from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import CandidateRecord, ResumeRecord, utcnow
from backend.repositories.common import datetime_value, integer_id, isoformat


class ResumesRepository:
    def __init__(self, session: Session):
        self.session = session

    def _resume(self, record: ResumeRecord | None) -> dict | None:
        if record is None:
            return None
        application = self.session.get(CandidateRecord, record.candidate_id)
        return {
            "resume_id": str(record.id),
            "application_id": str(record.candidate_id),
            "candidate_user_id": str(application.candidate_user_id) if application and application.candidate_user_id is not None else "",
            "uploaded_at": isoformat(record.uploaded_at),
            "filename": record.filename,
            "file_path": record.file_path,
            "extracted_text": record.extracted_text,
        }

    def create(
        self,
        application_id: str,
        filename: str,
        file_path: str,
        extracted_text: str,
        uploaded_at: str,
    ) -> dict:
        candidate_id = integer_id(application_id)
        if candidate_id is None:
            raise ValueError("Application ID is invalid.")
        record = ResumeRecord(
            candidate_id=candidate_id,
            filename=filename,
            file_path=file_path,
            extracted_text=extracted_text,
            uploaded_at=datetime_value(uploaded_at) or utcnow(),
        )
        self.session.add(record)
        self.session.flush()
        return self._resume(record)

    def get(self, resume_id: str) -> dict | None:
        record_id = integer_id(resume_id)
        return self._resume(self.session.get(ResumeRecord, record_id)) if record_id is not None else None

    def get_text(self, resume_id: str) -> str:
        record_id = integer_id(resume_id)
        record = self.session.get(ResumeRecord, record_id) if record_id is not None else None
        return record.extracted_text if record else ""

    def list_for_application(self, application_id: str) -> list[dict]:
        candidate_id = integer_id(application_id)
        if candidate_id is None:
            return []
        records = self.session.scalars(
            select(ResumeRecord)
            .where(ResumeRecord.candidate_id == candidate_id)
            .order_by(ResumeRecord.uploaded_at.desc(), ResumeRecord.id.desc())
        )
        return [self._resume(record) for record in records]

    def list_for_candidate(self, candidate_user_id: str) -> list[dict]:
        user_id = integer_id(candidate_user_id)
        if user_id is None:
            return []
        records = self.session.scalars(
            select(ResumeRecord)
            .join(CandidateRecord, CandidateRecord.id == ResumeRecord.candidate_id)
            .where(CandidateRecord.candidate_user_id == user_id)
            .order_by(ResumeRecord.uploaded_at.desc(), ResumeRecord.id.desc())
        )
        return [self._resume(record) for record in records]
